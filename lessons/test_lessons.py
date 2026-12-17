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
STARTER = 'def double(x):\n    """Twice x."""\n    # Your plan:\n    pass\n'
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
        (self.lessons / "demo" / "starter.py").write_text(STARTER)
        self.now, self.tests, self.said = T0, FAILING, []
        monkeypatch.setattr(core, "run_tests", lambda content, root=None: self.tests)

    def run(self, *argv, answers=(), **watching):
        answers = iter(answers)
        self.said = []
        return main(list(argv), ask=lambda prompt: next(answers), say=self.said.append, clock=lambda: self.now,
                    learning=self.learning, lessons=self.lessons, root=self.root, **watching)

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
    lesson.run("start", "demo")
    lesson.now += timedelta(hours=3)
    assert lesson.run("learn", "demo") == 1 and "Do the hand case first" in lesson.text()
    lesson.run("hand", "demo", answers=["4", "low"])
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
    assert "Kernel gate:  tests pass; rewrite from the bare headers still to do" in lesson.text()
    assert "Rewrite opens: 2026-01-07 10:00 UTC" in lesson.text()

    assert lesson.run("rewrite", "demo") == 1
    assert "The rewrite opens on 2026-01-07 at 10:00 UTC" in lesson.text()
    kernel = lesson.root / "kernels" / "demo.py"
    assert kernel.read_text() != ""

    lesson.now += core.REWRITE_WAIT
    assert lesson.run("rewrite", "demo") == 0
    assert kernel.read_text() == STARTER                     # back to the bare headers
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
    counts = core.run_tests({"tests": "test_x.py", "hints": {}}, tmp_path)
    assert counts == {"passed": 1, "failed": 1, "skipped": 1, "errors": 0}
    assert not core.all_pass(counts) and core.all_pass(PASSING)
    assert not core.all_pass({"passed": 0, "failed": 0, "skipped": 3, "errors": 0})


# ---- the watch view ---------------------------------------------------------

def detail(name, group, outcome="passed", message=""):
    return {"name": name, "group": group, "outcome": outcome, "message": message}


WATCHED = {"kernel": "kernels/demo.py", "hints": {"first": [], "second_one": []}}


def test_tests_are_grouped_by_the_function_they_ask_for():
    groups = core.test_groups(core.load("stage0"))
    assert groups["test_equal_ratings_expect_half"] == "expected_score"
    assert groups["test_expected_totals_equal_actual_totals_for_every_player"] == "fit_ratings"   # asks for both
    assert groups["test_one_opponent_matches_the_two_player_fit"] == "performance_rating"
    assert set(groups.values()) == {"expected_score", "fit_ratings", "performance_rating"}


def test_the_view_says_when_the_hand_case_is_still_to_do():
    details = [detail("test_a", "first", "skipped", "do the hand case first: uv run ...")]
    assert core.view("demo", WATCHED, details, T0).splitlines()[-1] == \
        "The tests are closed until the hand case is done. The tutor asks its questions in the chat."


def test_the_view_says_when_the_kernel_file_is_missing():
    details = [detail("test_a", "first", "skipped", "kernels.demo does not exist yet")]
    assert "Create kernels/demo.py to begin." in core.view("demo", WATCHED, details, T0)


def test_the_view_shows_a_line_per_function_and_the_first_failure():
    details = [detail("test_a", "first"), detail("test_b[1-2]", "first"),
               detail("test_it_adds_up", "second_one", "failed", "x.py:3: in test_it_adds_up\n    assert f(1) == 2\nE   assert 3 == 2"),
               detail("test_later", "second_one", "failed", "another failure"),
               detail("test_c", "second_one")]
    lines = core.view("demo", WATCHED, details, T0).splitlines()
    assert lines[2:4] == ["  first        2 of 2   done", "  second_one   1 of 3"]
    assert lines[5] == "First failing check: it adds up"
    assert lines[6:] == ["  x.py:3: in test_it_adds_up", "      assert f(1) == 2", "  E   assert 3 == 2"]


def test_the_view_marks_a_function_that_is_not_written_yet():
    details = [detail("test_a", "first"), detail("test_b", "second_one", "skipped", "second_one is not written yet")]
    lines = core.view("demo", WATCHED, details, T0).splitlines()
    assert lines[3] == "  second_one   not started"
    assert lines[-1] == "Nothing fails so far. Write the next function."


def test_the_view_says_when_everything_passes():
    details = [detail("test_a", "first"), detail("test_b", "second_one")]
    assert core.view("demo", WATCHED, details, T0).splitlines()[-1] == \
        "All 2 checks pass. Next:  uv run python -m lessons status demo"


def test_watch_reruns_only_when_a_file_was_saved_and_records_the_first_pass(lesson, monkeypatch):
    stamps = iter([(1, 1), (1, 1), (2, 1), (2, 1)])
    runs = iter([[detail("test_a", "double", "failed", "E   assert 1 == 2")], [detail("test_a", "double")]])
    monkeypatch.setattr(core, "stamp", lambda content, root=None, *others: next(stamps))
    monkeypatch.setattr(core, "run_details", lambda content, root=None: next(runs))
    assert lesson.run("watch", "demo", poll=0, rounds=4) == 0
    assert len(lesson.said) == 2
    assert "First failing check: a" in lesson.said[0] and "All 1 checks pass." in lesson.said[1]
    assert lesson.state().passed == lesson.now


def test_stamp_changes_when_the_kernel_is_saved(tmp_path):
    content = {"kernel": "k.py", "tests": "t.py"}
    assert core.stamp(content, tmp_path) == (0, 0)
    (tmp_path / "k.py").write_text("x = 1\n")
    first = core.stamp(content, tmp_path)
    assert first[0] > 0 and first[1] == 0


# ---- being ready to go ------------------------------------------------------

def test_start_creates_the_kernel_from_the_starter_but_never_overwrites_it(lesson):
    kernel = lesson.root / "kernels" / "demo.py"
    lesson.run("start", "demo")
    assert kernel.read_text().startswith("def double(x):\n    return")        # an existing kernel is left alone
    assert "Created" not in lesson.text()
    kernel.unlink()
    lesson.run("start", "demo")
    assert kernel.read_text() == STARTER
    assert "Created kernels/demo.py with the function headers." in lesson.text()


def test_the_hint_clock_starts_when_the_hand_case_is_finished_not_when_the_lesson_starts(lesson):
    lesson.run("start", "demo")
    lesson.now += timedelta(hours=2)                         # the prompt sat unanswered
    lesson.run("hand", "demo", answers=["4", "low"])
    assert lesson.state().attempt_began == lesson.now
    lesson.now += timedelta(minutes=10)
    assert lesson.run("hint", "demo", "double") == 1
    assert "The next hint opens in 15 minutes." in lesson.text()


def test_finishing_the_hand_case_is_recorded_once(lesson):
    lesson.run("hand", "demo", answers=["4", "low"])
    lesson.now += timedelta(minutes=3)
    lesson.run("hand", "demo")
    assert [e["event"] for e in lesson.log()].count("hand_done") == 1
    assert lesson.state().attempt_began == T0


def test_a_function_is_a_stub_until_its_body_is_written():
    def untouched(x):
        """Says what to do."""
        # a plan
        pass

    def written(x):
        """Says what to do."""
        return x

    def only_a_docstring(x):
        """Nothing else."""

    assert core.is_stub(untouched) and core.is_stub(only_a_docstring)
    assert not core.is_stub(written) and not core.is_stub(len)


def test_the_stage0_starter_has_every_function_as_a_stub():
    import importlib.util
    path = core.LESSONS / "stage0" / "starter.py"
    spec = importlib.util.spec_from_file_location("stage0_starter", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name in core.load("stage0")["hints"]:
        assert core.is_stub(getattr(module, name)), name
    assert not any(word in path.read_text() for word in ("**", "return ", "while ", "import "))   # says what, never how


def test_the_stamp_also_follows_other_files(tmp_path):
    content = {"kernel": "k.py", "tests": "t.py"}
    log = tmp_path / "log.jsonl"
    before = core.stamp(content, tmp_path, log)
    log.write_text("{}\n")
    assert core.stamp(content, tmp_path, log) != before


def test_a_test_run_that_never_ends_is_stopped_and_explained(tmp_path):
    (tmp_path / "test_x.py").write_text("def test_a():\n    while True:\n        pass\n")
    content = {"tests": "test_x.py", "kernel": "k.py", "hints": {"first": []}}
    details = core.run_details(content, tmp_path, seconds=2)
    assert [d["outcome"] for d in details] == ["timeout"]
    assert not core.all_pass(core.count(details)) and core.count(details)["failed"] == 1
    text = core.view("demo", content, details, T0)
    assert "The tests did not finish, so they were stopped after 2 seconds." in text
    assert "A loop in your code is probably not ending." in text


# ---- running the lesson from chat -------------------------------------------

def test_the_hand_case_can_be_asked_and_answered_one_command_at_a_time(lesson):
    lesson.run("next", "demo")
    assert lesson.text() == "Question 1 of 2\nWhat is 2 + 2?"
    lesson.run("answer", "demo", "5")
    assert lesson.text() == "Question 1: not right."
    lesson.run("answer", "demo", "6")
    lesson.run("answer", "demo", "7")
    assert lesson.text() == "Question 1: not right. A nudge: Count on your fingers."
    lesson.run("answer", "demo", "4")
    assert lesson.text() == "Question 1: right."
    lesson.run("next", "demo")
    assert lesson.text().startswith("Question 2 of 2")
    lesson.run("answer", "demo", "low")
    assert lesson.said == ["Question 2: right.", "The hand case is done. The kernel tests are open."]
    state = lesson.state()
    assert state.hand_solved == {0, 1} and state.hand_wrong == 3 and state.attempt_began == T0
    lesson.run("next", "demo")
    assert lesson.text() == "The hand case is done."
    lesson.run("answer", "demo", "4")
    assert lesson.text() == "The hand case is already done."


def test_an_answer_needs_some_text(lesson):
    assert lesson.run("answer", "demo") == 2


def test_help_given_in_chat_is_recorded_and_shows_in_the_status(lesson):
    assert lesson.run("help", "demo", "double", "--level", "3", "--note", "talked through the steps") == 0
    entry = lesson.log()[-1]
    assert (entry["event"], entry["function"], entry["level"], entry["channel"]) == ("help", "double", 3, "chat")
    assert lesson.state().hints == {"double": 3} and lesson.state().last_hint is None
    lesson.run("status", "demo")
    assert "Help given:   double up to level 3" in lesson.text()
    assert lesson.run("help", "demo", "double", "--level", "9") == 2
    assert lesson.run("help", "demo", "nothing", "--level", "1") == 2


def test_a_rewrite_can_be_waived_with_a_reason_and_the_gate_then_counts_as_passed(lesson):
    lesson.run("hand", "demo", answers=["4", "low"])
    lesson.tests = PASSING
    lesson.run("status", "demo")
    assert lesson.run("waive", "demo") == 2 and "Say why" in lesson.text()
    assert lesson.state().rewrite_waived is None

    assert lesson.run("waive", "demo", "--note", "not an ML kernel") == 0
    assert lesson.state().rewrite_waived == lesson.now
    lesson.run("status", "demo")
    assert "Kernel gate:  passed, with the rewrite waived" in lesson.text()
    assert "Rewrite opens" not in lesson.text().split("Recorded: this kernel will not be rewritten.")[-1]

    lesson.now += core.REWRITE_WAIT
    kernel = lesson.root / "kernels" / "demo.py"
    before = kernel.read_text()
    assert lesson.run("rewrite", "demo") == 1 and "was waived" in lesson.text()
    assert kernel.read_text() == before


def test_the_stage2_lesson_is_complete():
    content = core.load("stage2")
    assert (core.ROOT / content["tests"]).exists()
    assert (core.LESSONS / "stage2" / "toolbox.md").exists()
    assert len(content["hand"]) == 6 and content["learn"].strip()
    assert list(content["hints"]) == ["win_chance", "loss", "numeric_gradient", "gradient_step", "gradient"]
    for function, levels in content["hints"].items():
        assert len(levels) == 4, function
        for early in levels[:3]:
            assert not any(code in early for code in ("def ", "return ", "**", "import ", "lambda", " = ", "):")), (function, early)
    for question in content["hand"]:
        assert core.answer_is_right(question, question["answer"])
        assert not core.answer_is_right(question, "12345")
    groups = core.test_groups(content)
    assert set(groups.values()) == set(content["hints"])


def test_the_stage2_starter_gives_the_plumbing_and_leaves_the_idea_to_write():
    import importlib.util
    path = core.LESSONS / "stage2" / "starter.py"
    spec = importlib.util.spec_from_file_location("stage2_starter", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name in core.load("stage2")["hints"]:
        assert core.is_stub(getattr(module, name)), name
    assert not core.is_stub(module.evaluate)                    # the helper is given, complete
    assert module.evaluate([1.0, 3.0], [2, -1]) == -1.0 and module.SCALE == 4.0
    assert path.read_text().count("return ") == 1               # only the helper says how
