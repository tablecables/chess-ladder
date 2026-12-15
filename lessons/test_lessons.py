import json
from datetime import datetime, timedelta, timezone

import pytest

from lessons import core
from lessons.__main__ import main

T0 = datetime(2026, 1, 5, 9, 0, tzinfo=timezone.utc)
DEMO = {
    "kernel": "kernels/demo.py", "tests": "kernels/test_demo.py",
    "hand": [{"prompt": "What is 2 + 2?", "answer": "4", "tolerance": 0.01, "nudge": "Count on your fingers."},
             {"prompt": "Too low or too high?", "accept": ["low", "too low"], "answer": "low"}],
    "hints": {"double": ["Look at the sign.", "The idea is doubling.", "Two steps.", "A worked case: 3 becomes 6."]},
    "learn": "Doubling means adding a number to itself.",
}
PASSING = {"passed": 3, "failed": 0, "skipped": 0, "errors": 0}
FAILING = {"passed": 1, "failed": 1, "skipped": 1, "errors": 0}


class Lesson:
    """A small lesson in a temporary folder, driven with scripted answers and a clock we control."""

    def __init__(self, tmp_path, monkeypatch):
        self.root, self.learning, self.lessons = tmp_path, tmp_path / "learning", tmp_path / "lessons"
        (self.lessons / "demo").mkdir(parents=True)
        (self.lessons / "demo" / "sealed.json").write_text(json.dumps(core.seal(DEMO)))
        (tmp_path / "kernels").mkdir()
        (tmp_path / "kernels" / "demo.py").write_text("def double(x):\n    return x + x\n")
        self.now, self.tests, self.said = T0, FAILING, []
        monkeypatch.setattr(core, "run_tests", lambda content, root=None: self.tests)

    def run(self, *argv, answers=()):
        answers = iter(answers)
        self.said = []
        return main(list(argv), ask=lambda prompt: next(answers), say=self.said.append, clock=lambda: self.now,
                    learning=self.learning, lessons=self.lessons, root=self.root)

    def log(self):
        return core.events("demo", self.learning)

    def state(self):
        return core.progress(self.log())

    def text(self):
        return "\n".join(self.said)


@pytest.fixture
def lesson(tmp_path, monkeypatch):
    return Lesson(tmp_path, monkeypatch)


def test_sealing_hides_text_and_round_trips():
    sealed = core.seal(DEMO)
    assert core.unseal(sealed) == DEMO
    assert "doubling" not in json.dumps(sealed).lower()
    assert sealed["hand"][0]["tolerance"] == 0.01


def test_the_stage0_lesson_is_complete():
    content = core.load("stage0")
    assert (core.ROOT / content["tests"]).exists()
    assert len(content["hand"]) == 8 and content["learn"].strip()
    assert set(content["hints"]) == {"expected_score", "fit_ratings", "performance_rating"}
    for function, levels in content["hints"].items():
        assert len(levels) == 4, function
        for early in levels[:3]:
            assert not any(code in early for code in ("def ", "return ", "**", "import ", "lambda", " = ", "):")), (function, early)
    for question in content["hand"]:
        assert core.answer_is_right(question, question["answer"])
        assert not core.answer_is_right(question, "12345")


def test_an_unknown_lesson_names_the_ones_that_exist(lesson):
    assert lesson.run("status", "nope") == 2
    assert lesson.text() == "there is no lesson called 'nope'. Lessons: demo"


@pytest.mark.parametrize("typed, right", [("4", True), ("4.0", True), (" 4.005 ", True), ("4.02", False),
                                          ("four", False), ("", False)])
def test_number_answers_are_checked_within_a_tolerance(typed, right):
    assert core.answer_is_right(DEMO["hand"][0], typed) is right


@pytest.mark.parametrize("typed, right", [("low", True), ("Too Low", True), ("high", False)])
def test_word_answers_are_checked_against_a_list(typed, right):
    assert core.answer_is_right(DEMO["hand"][1], typed) is right


def test_the_hand_case_gives_a_nudge_after_three_wrong_answers_and_never_the_answer(lesson):
    assert lesson.run("hand", "demo", answers=["5", "3", "22", "4", "low"]) == 0
    said = lesson.text()
    assert said.count("Not right. Work it through again.") == 2
    assert "Not right. A nudge: Count on your fingers." in said
    assert "The hand case is done." in said
    state = lesson.state()
    assert state.hand_solved == {0, 1} and state.hand_wrong == 3 and state.started == T0
    assert [e["typed"] for e in lesson.log() if e["event"] == "hand"] == ["5", "3", "22", "4", "low"]


def test_the_hand_case_can_be_stopped_and_picked_up_again(lesson):
    lesson.run("hand", "demo", answers=["4", "q"])
    assert lesson.state().hand_solved == {0}
    lesson.run("hand", "demo", answers=["low"])
    assert "Question 2 of 2" in lesson.text() and "Question 1 of 2" not in lesson.text()
    assert core.hand_done(DEMO, lesson.state())


def test_hints_wait_for_the_hand_case(lesson):
    lesson.run("start", "demo")
    lesson.now += timedelta(hours=1)
    assert lesson.run("hint", "demo", "double") == 1
    assert "Do the hand case first" in lesson.text()


def test_a_hint_needs_a_function_that_exists(lesson):
    assert lesson.run("hint", "demo") == 2
    assert lesson.text() == "Name the function you want a hint for: double"


def test_a_hint_opens_only_after_the_wait_and_costs_two_lines(lesson):
    lesson.run("hand", "demo", answers=["4", "low"])
    lesson.now += timedelta(minutes=10)
    assert lesson.run("hint", "demo", "double") == 1
    assert "The next hint opens in 15 minutes." in lesson.text()
    assert lesson.state().hints == {}

    lesson.now += timedelta(minutes=15)
    assert lesson.run("hint", "demo", "double", answers=["", "I think the sign is wrong", "", "It is not the sign"]) == 0
    assert "Hint 1 of 4 for double\nLook at the sign." in lesson.text()
    entry = lesson.log()[-1]
    assert (entry["level"], entry["before"], entry["after"], entry["early"]) == \
        (1, "I think the sign is wrong", "It is not the sign", False)

    assert lesson.run("hint", "demo", "double") == 1         # the wait starts again after each hint
    assert "opens in 25 minutes" in lesson.text()


def test_an_early_hint_is_possible_but_logged_as_early(lesson):
    lesson.run("hand", "demo", answers=["4", "low"])
    assert lesson.run("hint", "demo", "double", "--now", answers=["stuck", "ok"]) == 0
    assert lesson.log()[-1]["early"] is True


def test_hints_come_one_level_at_a_time_and_then_run_out(lesson):
    lesson.run("hand", "demo", answers=["4", "low"])
    for level in range(1, 5):
        lesson.now += core.HINT_WAIT
        assert lesson.run("hint", "demo", "double", answers=["a", "b"]) == 0
        assert f"Hint {level} of 4" in lesson.text()
    lesson.now += core.HINT_WAIT
    assert lesson.run("hint", "demo", "double") == 1
    assert "You have opened every hint for double" in lesson.text()
    assert lesson.state().highest_hint == 4


def test_the_learn_note_waits_for_an_attempt(lesson):
    assert lesson.run("learn", "demo") == 1 and "Start the lesson first" in lesson.text()
    lesson.run("start", "demo")
    lesson.now += timedelta(minutes=5)
    assert lesson.run("learn", "demo") == 1
    assert "in 20 minutes, or once the tests pass" in lesson.text()
    lesson.now += timedelta(minutes=20)
    assert lesson.run("learn", "demo") == 0 and lesson.said == [DEMO["learn"]]
    lesson.run("learn", "demo")
    assert [e["event"] for e in lesson.log()].count("learn") == 1


def test_the_learn_note_opens_at_once_when_the_tests_pass(lesson):
    lesson.run("start", "demo")
    lesson.tests = PASSING
    assert lesson.run("learn", "demo") == 0


def test_status_records_a_pass_and_the_gate_needs_a_later_rewrite(lesson):
    lesson.run("hand", "demo", answers=["4", "low"])
    lesson.run("status", "demo")
    assert "Tests:        1 passed, 1 failed, 1 not yet reached" in lesson.text()
    assert "Kernel gate:  not yet" in lesson.text()

    lesson.tests = PASSING
    lesson.now += timedelta(hours=1)
    lesson.run("status", "demo")
    assert "Kernel gate:  tests pass; rewrite from a blank file still to do" in lesson.text()
    assert "Rewrite opens: 2026-01-07 10:00 UTC" in lesson.text()

    assert lesson.run("rewrite", "demo") == 1
    assert "The rewrite opens on 2026-01-07 at 10:00 UTC" in lesson.text()
    kernel = lesson.root / "kernels" / "demo.py"
    assert kernel.read_text() != ""

    lesson.now += core.REWRITE_WAIT
    assert lesson.run("rewrite", "demo") == 0
    assert kernel.read_text() == ""
    assert (lesson.learning / "demo-first-attempt.py").read_text().startswith("def double")
    assert lesson.run("rewrite", "demo") == 1 and "already started" in lesson.text()

    lesson.tests = FAILING                      # the empty file does not pass
    lesson.run("status", "demo")
    assert "Kernel gate:  rewrite in progress" in lesson.text()

    lesson.tests = PASSING                      # written again
    lesson.run("status", "demo")
    assert "Kernel gate:  passed" in lesson.text()
    assert lesson.state().rewritten == lesson.now


def test_the_rewrite_cannot_start_before_a_pass(lesson):
    assert lesson.run("rewrite", "demo") == 1
    assert "after the tests pass" in lesson.text()


def test_run_tests_counts_outcomes(tmp_path):
    (tmp_path / "test_x.py").write_text(
        "import pytest\n\ndef test_a():\n    pass\n\ndef test_b():\n    assert 0\n\ndef test_c():\n    pytest.skip('x')\n")
    counts = core.run_tests({"tests": "test_x.py"}, tmp_path)
    assert counts == {"passed": 1, "failed": 1, "skipped": 1, "errors": 0}
    assert not core.all_pass(counts) and core.all_pass(PASSING)
    assert not core.all_pass({"passed": 0, "failed": 0, "skipped": 3, "errors": 0})
