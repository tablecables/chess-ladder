# Data sources

Where the project's data comes from, under what licence, how big it is and how a copy is checked. No data is in git. Downloads go to `data/raw/` and anything built from them to `data/derived/`, both ignored.

Every fact below was read from the source's own page or files on 2026-12-18. "Measured" means it was read from the file or the server's reply, not from the page's text.

| Source | Used by | Size to download | Licence | On disk now |
|---|---|---|---|---|
| Lichess rated games | Stage 2 (Texel tuning), Stage 4 (move prediction) | 30.9 GB for a recent month | CC0 | The first 25 MB of 16 months |
| Lichess evaluations | Stage 3 (NNUE), Stage 4 (move and value targets) | 22.6 GB, or 44.1 GB in 20 parts | CC0 | Part 0 of 20 |
| Lichess puzzles | Background to the puzzle test set | 311 MB | CC0 | Nothing |
| DeepMind puzzle test set | Stage 4 (the puzzle benchmark) | 4.7 MB | See below | All of it |

## Lichess rated games

Every rated standard game played on lichess.org, one file a month.

- **Address:** `https://database.lichess.org/standard/lichess_db_standard_rated_YYYY-MM.pgn.zst`. All file addresses are listed at `https://database.lichess.org/standard/list.txt`.
- **Licence:** CC0. The page says: "Database exports are released under the Creative Commons CC0 license. Use them for research, commercial purpose, publication, anything you like. You can download, modify and redistribute them, without asking for permission." It asks for no attribution and states no download limit.
- **Format:** PGN, compressed with zstd. A file can be read from the start without the rest, which is how the sample below was taken.
- **Size:** 167 monthly files, 2.67 TB, 8,410,854,903 games in all. November 2026 is 30.9 GB and 95,146,393 games. The page says to expect files about 7.1 times larger once decompressed.
- **Checksums:** `https://database.lichess.org/standard/sha256sums.txt`, one line per file in `sha256sum` form.
- **Updated:** a new month appears on the 2nd or 3rd of the next month (measured from the last three files; the page states no schedule).

What each game carries, as far as it matters here:

| Field | What it holds |
|---|---|
| `Result` | `1-0`, `0-1`, `1/2-1/2`, or `*` for a game that never finished |
| `WhiteElo`, `BlackElo` | Each player's Lichess rating, which is a Glicko-2 rating and not a FIDE one |
| `TimeControl` | Starting seconds and seconds added per move, as in `600+5`. Correspondence games have `-` |
| `Termination` | `Normal`, `Time forfeit`, `Abandoned`, `Rules infraction`, `Insufficient material` or `Unterminated` |
| `WhiteTitle`, `BlackTitle` | Present only for titled players. `BOT` marks a program |
| `Site` | The game's address. From October 2026 it is written `https://lichess.org/game/<id>`, and before that `https://lichess.org/<id>` |
| Move comments | The clock after every move, as `[%clk 0:10:00]`, since April 2017. About 6% of games also carry a Stockfish evaluation per move, as `[%eval 2.35]`, always from White's side |

Things to know before trusting a label, all from the page's list of known problems: some games on 12 March 2021 have wrong results after a database outage, some games on 9 February 2021 were resigned after they had ended, and before March 2016 some players could play themselves in rated games. A handful of games have no moves at all.

**What is on disk.** `data/raw/lichess_2024-01_first_25mb.pgn.zst` is the first 26,214,400 bytes of the January 2024 file, fetched by `uv run python -m data.lichess 2024-01 --megabytes 25`. Its own SHA-256 is recorded beside it in a `.json` file. The published checksum covers the whole month's file, so it cannot check a part. The sample holds 81,060 whole games, all begun in the first 54 minutes of that month. That is one hour of one night, so its mix of players is probably not the month's.

**How it becomes training data.** `uv run python -m data.positions <file>` applies the position filter in `data/positions.py` and writes a table of positions, each labelled with its game's result. On the sample it keeps 11,394 games and 65,566 positions. Those counts are from the first draft of the rules. Since 2026-12-22 the filter also passes over a pick where the engine finds a capture that gains something. The Stage 2 list is made from the first 25 MB of each month from September 2023 to December 2024, under the name `stage2`: 1,293,926 games read, 173,113 kept, 981,620 positions.

## Lichess evaluations

Positions that Lichess users analysed in their browsers, with Stockfish's verdicts.

- **Address:** `https://database.lichess.org/lichess_db_eval.jsonl.zst`
- **Licence:** CC0, by the same sentence as above.
- **Format:** one JSON object per line, compressed with zstd.
- **Size:** 418,731,891 positions. The file is 22,553,228,074 bytes (measured; the page gives no size).
- **Checksum:** `https://database.lichess.org/sha256sums.txt`, which the page does not link.
- **Updated:** last on 2026-12-02, by the page.

Each line has a `fen` with no move counters and a list of `evals`. Each evaluation has the `depth` reached, the `knodes` searched, and one or more lines of play (`pvs`), each with a score in centipawns (`cp`) or a forced mate (`mate`). A position can carry several evaluations of different depth. The page recommends taking the deepest one and its first line.

What the page does not say: which Stockfish versions made the evaluations, any minimum depth, or whose side `cp` is counted from. Measured on 2026-12-22 on 56,000 rows of part 0: `cp` is counted from White's side. With Black to move and one side well ahead in material, its sign matched White's view in 87% of 596 rows and the side to move's in 13%.

**The copy we use.** Lichess also publishes the evaluations on Hugging Face, as `Lichess/chess-position-evaluations`, under CC0. It is a table with one row for each line of play, in 20 Parquet files of about 2.2 GB. The version of 7 October 2026 holds 416,442,401 positions in 1,003,347,246 rows. On 2026-12-22 it downloaded at 10 to 15 MB a second, against 0.27 for the file above. `uv run python -m data.fetch evals-0000` fetches part 0 at that version and checks it against the published SHA-256.

**The parts are not alike, so part 0 is not a fair sample.** The positions that people analysed most come first. Part 0 has about 15.0 million positions in 57,030,424 rows, which is 3.8 rows a position, while blocks of parts 10 and 19 have about 2.2 and 2.0. Part 0 also has more opening positions: 9% to 13% of them have 31 or 32 pieces on the board, against about 5% in the later parts. Part 0 is for building and testing the pipeline. A training set must draw blocks from all 20 parts.

The file has no game ids. A split into training and test sets is therefore made by position, not by game.

## Lichess puzzles

- **Address:** `https://database.lichess.org/lichess_db_puzzle.csv.zst`
- **Licence:** CC0, by the same sentence. Lichess's API documentation also calls the puzzle collection public domain.
- **Format:** CSV with a header row, compressed with zstd.
- **Size:** 6,217,718 puzzles in 311,006,374 bytes, which decompress to 1,182,147,689 bytes (measured).
- **Checksum:** in the same `sha256sums.txt` as the evaluations.
- **Columns:** `PuzzleId, FEN, Moves, Rating, RatingDeviation, Popularity, NbPlays, Themes, GameUrl, OpeningTags, DailyDate`

`FEN` is the position before the opponent's move. The position shown to the solver comes after the first move in `Moves`, and the solution starts with the second. Every solver move is the only good one, except that any mate in one counts.

The project does not train on this file. It is here because the puzzle test set below was drawn from it.

## DeepMind puzzle test set

The 10,000 puzzles used to test the players in "Grandmaster-Level Chess Without Search" (Ruoss et al., 2024), from the `google-deepmind/searchless_chess` repository.

- **Address:** `https://storage.googleapis.com/searchless_chess/data/puzzles.csv`
- **Licence:** the repository's code is Apache 2.0. Of the data, its readme says: "Some portions of the dataset are in the public domain by a Creative Commons CC0 license from lichess.org. The remainder of the dataset is licensed under Creative Commons Attribution 4.0 (CC-BY)." It does not say which files are which. The puzzles are Lichess puzzles, so they are probably the CC0 part, but that is our reading and not the readme's statement. Crediting the paper costs nothing and covers both cases.
- **Format:** plain CSV, not compressed.
- **Size:** 4,705,735 bytes and 10,000 puzzles, rated from 399 to 2867 (measured).
- **Checksum:** none is published in the repository. The storage server reports an MD5 of `25c0ed4842bd5ff5e507f00ca29b4d53`. The SHA-256 of the copy read on 2026-12-18 is `099d54e681a07b9e82b4462aaf5436a6e833edc6f56b92ea7c2d2413f7efbe48`, which `data/fetch.py` pins. `uv run python -m data.fetch puzzles` fetches the file and checks it.
- **Columns:** `PuzzleId, Rating, PGN, Solution, FEN, Moves`. `PGN` is the game up to the puzzle and `Solution` is the answer in ordinary notation. `FEN` and `Moves` follow the Lichess convention above.

Of the 10,000 puzzles, 9,995 are in today's Lichess puzzle file with the same position and moves (measured). The paper says the set was chosen following Nicholas Carlini's 2023 write-up on chess and language models, and that 1.33% of its positions also appear in the paper's training set. Our own training data must have every position on a puzzle's solution line removed, as the spec says.

The same repository offers training data: 10 million Lichess games from February 2023 with Stockfish's verdicts, about 1.3 TB in all. The project does not plan to use it.
