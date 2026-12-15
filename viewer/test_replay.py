from viewer import replay

PGN = '''[Event "tiny"]
[White "alpha"]
[Black "beta"]
[Result "0-1"]
[PlyCount "4"]
[Termination "normal"]
[Opening "Fool's Mate"]

1. f3 {book} e5 {book} 2. g4 {+0.10/5 0.250s, tl=9.750s, latency=0.001s, n=900, sd=7, nps=3600}
Qh4# {+M1/12 0.124s, tl=0.473s, latency=0.048s, n=375484, sd=0, nps=4940578, Black mates}
0-1

[Event "tiny"]
[White "beta"]
[Black "alpha"]
[Result "1/2-1/2"]
[PlyCount "2"]
[Termination "adjudication"]

1. e4 {/0 0.000s, tl=0.000s, latency=0.000s, n=0, sd=0, nps=0}
e5 {/0 0.000s, tl=0.000s, latency=0.000s, n=0, sd=0, nps=0, Draw by adjudication}
1/2-1/2
'''


def games(tmp_path):
    path = tmp_path / "g.pgn"
    path.write_text(PGN)
    return replay.read(path)


def test_listing_has_one_line_per_game(tmp_path):
    lines = replay.listing(games(tmp_path)).splitlines()
    assert lines[0].split() == ["1", "alpha", "v", "beta", "0-1", "4", "plies", "normal", "Fool's", "Mate"]
    assert lines[1].split() == ["2", "beta", "v", "alpha", "1/2-1/2", "2", "plies", "adjudication"]


def test_note_puts_a_move_comment_into_words():
    assert replay.note("book") == "book"
    assert replay.note("+0.10/5 0.250s, tl=9.750s, latency=0.001s, n=900, sd=7, nps=3600") == \
        "eval +0.10  depth 5  0.25s used  9.8s left"
    assert replay.note("+M1/12 0.124s, tl=0.473s, latency=0.048s, n=375484, sd=0, nps=4940578, Black mates") == \
        "eval +M1  depth 12  0.12s used  0.5s left  Black mates"
    assert replay.note("/0 0.000s, tl=0.000s, latency=0.000s, n=0, sd=0, nps=0, Draw by adjudication") == \
        "0.00s used  Draw by adjudication"
    assert replay.note("something else") == "something else"


def test_frames_show_the_start_and_then_every_move(tmp_path):
    shown = list(replay.frames(games(tmp_path)[0], number=1, ascii_only=True))
    assert len(shown) == 5
    assert shown[0].splitlines()[:2] == ["Game 1  alpha (White) v beta (Black)  0-1", "Start position"]
    assert shown[1].splitlines()[1] == "1. f3  White  book"
    assert shown[4].splitlines()[1] == "2... Qh4#  Black  eval +M1  depth 12  0.12s used  0.5s left  Black mates"
    assert "  1  R N B Q K B N R" in shown[0] and "  4  · · · · · · P q" in shown[4]
    assert shown[4].splitlines()[-1] == "     a b c d e f g h"


def test_board_uses_chess_symbols_unless_asked_for_letters():
    import chess
    assert "♔" in replay.board_text(chess.Board()) and "K" not in replay.board_text(chess.Board())
    assert "K" in replay.board_text(chess.Board(), ascii_only=True)


def test_main_lists_games_and_plays_one_back(tmp_path, capsys):
    path = tmp_path / "g.pgn"
    path.write_text(PGN)
    assert replay.main([str(path)]) == 0
    assert capsys.readouterr().out.count("\n") == 2
    assert replay.main([str(path), "2", "--delay", "0", "--ascii"]) == 0
    assert capsys.readouterr().out.count("Game 2  beta (White) v alpha (Black)") == 3
    assert replay.main([str(path), "9"]) == 2
