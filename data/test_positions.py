import io
import json
from collections import Counter

import chess
import chess.pgn
import pytest
import zstandard

from data import lichess, positions
from data.positions import Rules

HEADERS = """[Event "Rated Blitz game"]
[Site "https://lichess.org/{site}"]
[White "a"]
[Black "b"]
[Result "{result}"]
[WhiteElo "2000"]
[BlackElo "1900"]
[TimeControl "300+0"]
[Termination "Normal"]
"""
# An exchange Spanish: quiet moves, then three exchanges.
SPANISH = "1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Bxc6 dxc6 5. O-O f6 6. d4 exd4 7. Nxd4 c5 8. Nb3 Qxd1 9. Rxd1"
# The queen takes on f7 with check and is taken.
BLUNDER = "1. e4 e5 2. Qh5 Nc6 3. Qxf7+ Kxf7 4. Nf3 d6"


def pgn(moves: str = SPANISH, site: str = "abcd1234", result: str = "1-0", **changes) -> str:
    text = HEADERS.format(site=site, result=result)
    for key, value in changes.items():
        tag = key.replace("_", "")
        line = f'[{tag} "{value}"]\n'
        text = "".join(line if old.startswith(f"[{tag} ") else old for old in text.splitlines(keepends=True))
        if line not in text:
            text += line
    return f"{text}\n{moves} {result}\n\n"


def game(*args, **kwargs) -> chess.pgn.Game:
    return chess.pgn.read_game(io.StringIO(pgn(*args, **kwargs)))


SHORT = Rules(skip_plies=2, per_game=99)


def test_a_normal_game_between_strong_enough_players_is_kept():
    assert positions.why_not(game().headers, Rules()) is None
    assert positions.why_not(game(TimeControl="-").headers, Rules()) is None     # correspondence


@pytest.mark.parametrize("changes, reason", [
    ({"result": "*"}, "no result"),
    ({"Termination": "Time forfeit"}, "not ended by the play (time forfeit)"),
    ({"Termination": "Abandoned"}, "not ended by the play (abandoned)"),
    ({"WhiteTitle": "BOT"}, "a bot played"),
    ({"BlackElo": "1799"}, "a player rated under 1800"),
    ({"WhiteElo": "?"}, "a player has no rating"),
    ({"TimeControl": "60+0"}, "a clock under 180 seconds"),
    ({"TimeControl": "soon"}, "no time control"),
])
def test_why_a_game_is_left_out(changes, reason):
    assert positions.why_not(game(**changes).headers, Rules()) == reason


def test_quiet_positions_are_those_with_no_capture_or_check_on_either_side():
    counts = Counter()
    quiet = positions.quiet_positions(game(), SHORT, counts)
    # Worked by hand: plies 6 to 8, 11 to 13 and 15 to 16 are the three exchanges.
    assert [ply for ply, _ in quiet] == [2, 3, 4, 5, 9, 10, 14]
    assert counts == {"positions past the opening": 15, "quiet positions": 7,
                      "left out: a capture, promotion or check is played": 3,
                      "left out: follows a capture, promotion or check": 5}
    # The position before 2. Nf3, without its move counters.
    assert quiet[0][1] == "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq -"


def test_a_position_in_check_is_left_out():
    counts = Counter()
    quiet = positions.quiet_positions(game(BLUNDER), Rules(skip_plies=0), counts)
    assert counts["left out: in check"] == 1                  # Black, after the queen takes on f7
    assert [ply for ply, _ in quiet] == [0, 1, 2, 3, 7]       # ply 6 follows the king's capture


def test_the_opening_plies_are_skipped():
    assert [ply for ply, _ in positions.quiet_positions(game(), Rules(skip_plies=9))] == [9, 10, 14]
    assert positions.quiet_positions(game(), Rules()) == []   # the game is over before ply 16


def test_a_sample_is_labelled_with_the_result_and_is_the_same_every_time():
    rules = Rules(skip_plies=2, per_game=3)
    for result, label in (("1-0", 1.0), ("0-1", 0.0), ("1/2-1/2", 0.5)):
        picked = positions.sample(game(result=result), rules)
        assert len(picked) == 3 and all(p.result == label for p in picked)
        assert {p.ply for p in picked} <= {2, 3, 4, 5, 9, 10, 14}
        assert [p.ply for p in picked] == sorted(p.ply for p in picked)
        assert picked == positions.sample(game(result=result), rules)
        assert picked[0].game == "https://lichess.org/abcd1234"
    other = positions.sample(game(site="zzzz9999"), rules)
    assert len(other) == 3                                    # another game draws its own sample


def test_a_position_that_two_games_share_is_kept_once():
    counts = Counter()
    games = [game(site="first"), game(site="second"), game(site="third", BlackElo="1500")]
    found = list(positions.once_each(positions.positions(games, SHORT, counts), counts))
    assert len(found) == 7 and {p.game for p in found} == {"https://lichess.org/first"}
    assert counts["games read"] == 3 and counts["games kept"] == 2
    assert counts["games left out: a player rated under 1800"] == 1
    assert counts["left out: the same position came from another game"] == 7
    assert counts["positions kept"] == 7
    text = positions.report(counts)
    assert "3  games read" in text and "7  positions kept" in text and "(67%)" in text


def test_positions_are_written_as_a_table(tmp_path):
    out = tmp_path / "deep" / "p.csv"
    positions.write(positions.positions([game()], SHORT), out)
    lines = out.read_text().splitlines()
    assert lines[0] == "fen,result,ply,game" and len(lines) == 8
    assert lines[1] == "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq -,1.0,2,https://lichess.org/abcd1234"


def test_base_seconds_reads_the_starting_clock():
    assert positions.base_seconds("600+5") == 600
    assert positions.base_seconds("-") == float("inf")
    assert positions.base_seconds("") is None


def compressed(text: str) -> bytes:
    return zstandard.ZstdCompressor().compress(text.encode())


def test_games_are_read_from_a_compressed_file_and_a_cut_off_last_game_is_dropped(tmp_path):
    whole = pgn(site="one") + pgn(BLUNDER, site="two", result="0-1")
    path = tmp_path / "games.pgn.zst"
    path.write_bytes(compressed(whole))
    assert [g.headers["Site"][-3:] for g in lichess.read_games(path)] == ["one", "two"]

    cut = whole + pgn(site="three")[:-40]                     # the text stops in the middle of the third game
    path.write_bytes(compressed(cut))
    assert [g.headers["Site"][-3:] for g in lichess.read_games(path)] == ["one", "two"]

    frames = b"".join(compressed(whole * 4) for _ in range(40))
    path.write_bytes(frames)                                  # several compressed frames, one after another
    assert len(list(lichess.read_games(path))) == 320
    path.write_bytes(frames[:-30])                            # the compressed stream itself is cut short
    assert 250 <= len(list(lichess.read_games(path))) < 320


def test_the_start_of_a_file_is_fetched_once_and_recorded(tmp_path):
    served = tmp_path / "served_2099-01.pgn.zst"
    served.write_bytes(bytes(range(256)) * 8192)              # 2 MiB of anything
    url = "file://" + str(tmp_path) + "/served_{month}.pgn.zst"
    path = lichess.fetch_head("2099-01", 1, raw=tmp_path / "raw", url=url)
    assert path.stat().st_size == 1024 * 1024
    record = json.loads(path.with_suffix(".json").read_text())
    assert record["bytes"] == 1024 * 1024 and len(record["sha256"]) == 64
    assert record["source"].endswith("served_2099-01.pgn.zst")
    served.unlink()                                           # a second call must not need the source
    assert lichess.fetch_head("2099-01", 1, raw=tmp_path / "raw", url=url) == path


def test_one_game_can_be_shown_with_what_the_filter_makes_of_each_position():
    from data import show
    text = show.kept_game(game(), Rules(skip_plies=2, per_game=2))
    lines = text.splitlines()
    assert "2000 v 1900" in lines[0] and "result 1-0" in lines[0]
    assert "Label for every position of this game: 1.0" in lines[1]
    table = [line for line in lines if line[:4].strip().isdigit()]
    assert len(table) == 15
    assert table[0].split()[:2] == ["2", "Nf3"] and table[0].endswith("quiet")
    assert table[4].split()[1] == "Bxc6" and table[4].endswith("left out: a capture, promotion or check is played")
    assert table[5].split()[1] == "...dxc6" and table[5].endswith("left out: follows a capture, promotion or check")
    assert sum(" yes " in line for line in table) == 2
    assert "The first position picked" in text and text.splitlines()[-1].count("/") == 7


def test_a_position_is_settled_when_no_capture_gains_anything():
    from data.quiet import is_settled
    assert is_settled(chess.STARTING_FEN)
    assert not is_settled("4k3/8/8/4p3/8/8/8/4Q1K1 w - -")          # a free pawn
    assert is_settled("4k3/8/3p4/4p3/8/8/8/4Q1K1 w - -")            # the same pawn, defended
    assert is_settled("4k3/8/8/4p3/8/8/8/4Q1K1 b - -")              # the side to move has nothing to take
    assert not is_settled("8/P6k/8/8/8/8/6K1/8 w - - 0 1")          # a pawn about to promote
    assert not is_settled("4k3/8/8/8/8/8/4r3/4K3 w - -")            # in check


def test_the_quick_quiescence_agrees_with_the_plain_search():
    from data import quiet
    from search import plain
    weights, rng, compared = plain.read_weights(), __import__("random").Random(5), 0
    while compared < 60:
        board = chess.Board()
        for _ in range(rng.randrange(4, 80)):
            moves = list(board.legal_moves)
            if not moves:
                break
            board.push(rng.choice(moves))
        board = chess.Board(board.fen())
        try:
            slow = plain.Plain(weights, quiescence=True, budget=600).search(board, 0)
        except plain.TooBig:
            continue
        assert quiet.settle(board, weights) == slow, board.fen()
        if not board.is_check():
            assert quiet.is_settled(board.fen()) == (slow == plain.evaluate(board, weights)), board.fen()
        compared += 1


def test_an_unsettled_pick_is_passed_over_for_another():
    # Black leaves a pawn hanging on e5 for the whole game and nobody takes it.
    loose = game("1. Nf3 e5 2. a3 a6 3. h3 h6 4. b3 b6 5. g3 g6")
    counts = Counter()
    picked = positions.sample(loose, Rules(skip_plies=2, per_game=99), counts)
    without = positions.sample(loose, Rules(skip_plies=2, per_game=99, settled=False))
    assert len(without) == 8 and len(picked) == 4                    # White to move: the pawn is there to take
    assert all(" b " in p.fen for p in picked) and counts["left out: a capture gains something"] == 4
    assert len(positions.sample(loose, Rules(skip_plies=2, per_game=3))) == 3


def test_several_files_make_one_list_with_no_repeats(tmp_path):
    paths = [tmp_path / f"{name}.pgn.zst" for name in "ab"]
    paths[0].write_bytes(compressed(pgn(site="one") + pgn(site="two")))
    paths[1].write_bytes(compressed(pgn(site="three") + pgn(BLUNDER, site="four")))
    rules, results = Rules(skip_plies=2, per_game=99), []
    for workers in (1, 2):
        counts = Counter()
        results.append(list(positions.once_each(positions.from_files(paths, rules, counts, workers), counts)))
        assert counts["games read"] == 4
    assert results[0] == results[1] and len({p.fen for p in results[0]}) == len(results[0])
    assert {p.game[-3:] for p in results[0]} == {"one", "our"}
