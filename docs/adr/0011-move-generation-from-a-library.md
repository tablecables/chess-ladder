# The search takes its board and legal moves from a library

The Rust search does not generate chess moves itself. It uses `cozy-chess` for the board, the legal moves and the position hash, and writes everything above that: the search, the evaluators, the transposition table, the draw rules and the UCI front end. This was agreed on 2026-12-18, before any of the search was written.

Generating legal moves is the largest part of an engine that has nothing to do with search or machine learning. It is also the part where a mistake is hardest to see, because a wrong move in a rare position still plays plausible chess. The project exists to teach the methods of Stages 2 to 6, and decision 10 already keeps the learner's time for those.

## Considered Options

- **Write the move generator.** Rejected: days of work on bitboards and special cases, none of which the later stages build on.
- **`shakmaty`.** Rejected: it is under the GPL, and the search is linked into one binary with it. The repo is MIT licensed.
- **`cozy-chess`.** Chosen: MIT licensed, fast enough (the search looks at about 4 million positions a second on the laptop), and its board is copied to make a move, which suits a search that keeps one board per ply.

## Consequences

The blog post cannot say the engine is written from scratch. It can say the search is.

The search is built on the library's board type, so changing library later means touching every module. Three things the library does differently from what the rules or UCI need are handled in one place, `search/src/position.rs`: it writes castling as the king taking its own rook, it notes an en passant file after every two-square pawn move whether or not a capture is possible, and it knows nothing of repeated positions.

The library's moves are checked along with everything else: the Python tests compare the engine's legal moves with those of `python-chess` on a few hundred positions.
