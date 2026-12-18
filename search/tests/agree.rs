//! The search that plays, held to the plain reference search.
//!
//! The reference looks at every move of every position, so it can only go a
//! few plies deep. Wherever it can finish, the real search must return the
//! same score. That is one test of alpha-beta, the move ordering, iterative
//! deepening, quiescence and the transposition table at once: a mistake in
//! any of them shows up as a different score somewhere on these positions.

use std::sync::atomic::AtomicBool;
use std::time::{Duration, Instant};

use cozy_chess::Board;
use ladder_search::eval::PieceSquare;
use ladder_search::position::{from_fen, from_uci, key, legal_moves, MATE};
use ladder_search::reference::Reference;
use ladder_search::search::{Limits, Outcome, Search, Settings};
use ladder_search::table::Table;

/// The reference gives up on a search of more positions than this.
const REFERENCE_BUDGET: u64 = 400_000;

struct Case {
    label: String,
    board: Board,
    /// Keys of the positions played before `board`, oldest first.
    history: Vec<u64>,
}

fn case(label: &str, fen: &str, moves: &str) -> Case {
    let mut board = from_fen(fen).unwrap_or_else(|problem| panic!("{label}: {problem}"));
    let mut history = Vec::new();
    for text in moves.split_whitespace() {
        history.push(key(&board));
        let mv = from_uci(&board, text).unwrap_or_else(|| panic!("{label}: {text} is not legal"));
        board.play(mv);
    }
    Case { label: label.trim().to_string(), board, history }
}

/// The positions in `tests/positions.txt`, which the Python tests share.
fn suite() -> Vec<Case> {
    include_str!("positions.txt")
        .lines()
        .map(|line| line.split('#').next().unwrap().trim())
        .filter(|line| !line.is_empty())
        .map(|line| {
            let parts: Vec<&str> = line.split('|').collect();
            case(parts[0], parts[1].trim(), parts.get(2).copied().unwrap_or(""))
        })
        .collect()
}

/// Positions reached by playing moves picked by a fixed sequence of numbers,
/// so the same ones come out every time.
fn scattered(count: usize) -> Vec<Case> {
    let mut state: u64 = 0x9E37_79B9_7F4A_7C15;
    let mut next = move |below: usize| {
        state = state.wrapping_mul(6_364_136_223_846_793_005).wrapping_add(1_442_695_040_888_963_407);
        ((state >> 33) as usize) % below
    };
    let mut cases = Vec::new();
    while cases.len() < count {
        let mut board = Board::default();
        let mut history = Vec::new();
        let plies = 4 + next(70);
        for _ in 0..plies {
            let moves = legal_moves(&board);
            if moves.is_empty() || board.halfmove_clock() >= 100 {
                break;
            }
            history.push(key(&board));
            board.play(moves[next(moves.len())]);
        }
        if !legal_moves(&board).is_empty() {
            cases.push(Case { label: format!("scattered {}", cases.len()), board, history });
        }
    }
    cases
}

fn reference_score(case: &Case, depth: u32, quiescence: bool) -> Option<i32> {
    let evaluator = PieceSquare::hand_made();
    let mut reference = Reference::new(&evaluator, quiescence, &case.history).with_budget(REFERENCE_BUDGET);
    reference.search(&case.board, depth).ok().map(|(score, _)| score)
}

fn search_with(case: &Case, table: &mut Table, limits: Limits, settings: Settings) -> Outcome {
    let evaluator = PieceSquare::hand_made();
    let stop = AtomicBool::new(false);
    Search::new(&evaluator, table, settings, &stop).run(&case.board, &case.history, limits, |_| {})
}

/// A search with the settings a match is played with.
fn search(case: &Case, table: &mut Table, limits: Limits, quiescence: bool) -> Outcome {
    search_with(case, table, limits, Settings { quiescence, ..Settings::default() })
}

fn to_depth(depth: u32) -> Limits {
    Limits { depth: Some(depth), ..Limits::default() }
}

/// Compare the two searches on every case at every depth the reference can
/// finish, up to `deepest`. Returns how many comparisons were made.
fn compare(cases: &[Case], megabytes: usize, deepest: u32) -> usize {
    let mut compared = 0;
    for quiescence in [false, true] {
        for case in cases {
            for depth in 1..=deepest {
                let Some(expected) = reference_score(case, depth, quiescence) else { break };
                let mut table = Table::new(megabytes);
                let outcome = search(case, &mut table, to_depth(depth), quiescence);
                assert_eq!(
                    outcome.report.score, expected,
                    "{} at depth {depth}, quiescence {quiescence}, table of {megabytes} MB", case.label
                );
                let best = outcome.best.expect("an unfinished game has a move");
                assert!(legal_moves(&case.board).contains(&best), "{}: {best} is not legal", case.label);
                assert_eq!(outcome.report.line.first(), Some(&best), "{}: the line starts with the move played", case.label);
                assert_eq!(outcome.report.depth, depth);
                compared += 1;
            }
        }
    }
    eprintln!("{compared} comparisons on {} positions, table of {megabytes} MB, to depth {deepest}", cases.len());
    compared
}

#[test]
fn without_the_table_the_search_scores_as_the_reference_does() {
    // Alpha-beta, move ordering, iterative deepening and quiescence only skip
    // positions that cannot change the answer, so the score is the same at
    // every depth.
    let compared = compare(&suite(), 0, 5);
    assert!(compared >= 135, "only {compared} comparisons were made");
}

#[test]
fn with_the_table_the_search_scores_as_the_reference_does_to_four_plies() {
    // The table can change a score in ways that are not mistakes: it may hold
    // a result from a deeper search than was asked for, and a stored result
    // does not know which positions came before it. Neither can happen within
    // four plies of a position, because the same position cannot be reached
    // at two different distances from the root that soon. So up to four plies
    // the scores must still be equal, and a difference is a fault in the table.
    let compared = compare(&suite(), 16, 4);
    assert!(compared >= 120, "only {compared} comparisons were made");
}

#[test]
fn the_table_never_changes_a_score_when_scores_depend_on_the_position_alone() {
    // The test above cannot go deep, and within four plies the table is
    // seldom the thing that decides a score. This one goes as deep as time
    // allows, under the settings that make the table exact at any depth (see
    // `Settings::table_is_exact`). A search with a table must then give the
    // same score as a search without one, however many results it reads back.
    //
    // The search without a table is itself tied to the reference here, with
    // the draw rules off in both, so the chain reaches back to the plain search.
    let mut cases = suite();
    cases.extend(scattered(30));
    let settings = Settings::table_is_exact(true);
    let (mut compared, mut deepest) = (0, 0);
    for case in &cases {
        let mut table = Table::new(16); // kept from depth to depth, so old results pile up
        for depth in 1..=9 {
            let without = search_with(case, &mut Table::new(0), to_depth(depth), settings);
            let with = search_with(case, &mut table, to_depth(depth), settings);
            assert_eq!(with.report.score, without.report.score, "{} at depth {depth}", case.label);
            if depth <= 3 {
                let evaluator = PieceSquare::hand_made();
                let mut reference = Reference::new(&evaluator, true, &case.history).without_draws().with_budget(REFERENCE_BUDGET);
                if let Ok((expected, _)) = reference.search(&case.board, depth) {
                    assert_eq!(without.report.score, expected, "{} at depth {depth}, against the reference", case.label);
                }
            }
            compared += 1;
            deepest = deepest.max(depth);
            if without.report.nodes > 40_000 {
                break; // the next depth would take too long
            }
        }
    }
    eprintln!("{compared} comparisons with and without the table, the deepest at depth {deepest}");
    assert!(compared >= 270 && deepest >= 8, "{compared} comparisons, the deepest at depth {deepest}");
}

#[test]
fn the_searches_agree_on_scattered_positions() {
    let cases = scattered(120);
    assert!(compare(&cases, 0, 3) >= 350);
    assert!(compare(&cases, 16, 3) >= 350);
}

#[test]
fn a_mate_keeps_its_distance_however_deep_the_search_goes() {
    // The table holds a mate as a distance from the position it was found in.
    // If that were converted wrongly, the distance would drift as the same
    // mate is found again from other depths.
    let suite = suite();
    let find = |label: &str| suite.iter().find(|case| case.label == label).unwrap();
    for (label, plies) in [("mate in two", 3), ("mate in three", 5)] {
        let mut table = Table::new(16);
        for depth in plies..=plies + 4 {
            let outcome = search(find(label), &mut table, to_depth(depth), true);
            assert_eq!(outcome.report.score, MATE - plies as i32, "{label} at depth {depth}");
        }
    }
    let mut table = Table::new(16);
    for depth in 2..=7 {
        let outcome = search(find("one legal move"), &mut table, to_depth(depth), true);
        assert_eq!(outcome.report.score, -(MATE - 2), "one legal move at depth {depth}");
    }
}

#[test]
fn the_same_search_twice_does_exactly_the_same() {
    for case in suite().iter().take(8) {
        let run = || {
            let outcome = search(case, &mut Table::new(16), to_depth(6), true);
            (outcome.best, outcome.report.score, outcome.report.nodes, outcome.report.line)
        };
        assert_eq!(run(), run(), "{}", case.label);
    }
}

#[test]
fn a_search_cut_short_still_returns_a_legal_move() {
    for case in suite() {
        for nodes in [1, 50, 5_000] {
            let limits = Limits { nodes: Some(nodes), ..Limits::default() };
            let outcome = search(&case, &mut Table::new(1), limits, true);
            let best = outcome.best.expect("an unfinished game has a move");
            assert!(legal_moves(&case.board).contains(&best), "{}: {best} after {nodes} positions", case.label);
            assert!(outcome.report.depth >= 1, "the first pass is always finished");
        }
    }
}

#[test]
fn a_search_stops_at_its_time_limit() {
    let suite = suite();
    let case = suite.iter().find(|case| case.label == "kiwipete").unwrap();
    let limits = Limits { hard: Some(Duration::from_millis(40)), ..Limits::default() };
    let started = Instant::now();
    let outcome = search(case, &mut Table::new(16), limits, true);
    let took = started.elapsed();
    // Left alone, a search of this position would run for hours. The upper
    // limit is loose so that a busy machine does not fail the test.
    assert!(took >= Duration::from_millis(40) && took < Duration::from_millis(400), "took {took:?}");
    assert!(outcome.best.is_some());
}

#[test]
fn no_new_pass_starts_after_the_soft_limit() {
    let suite = suite();
    let case = suite.iter().find(|case| case.label == "kiwipete").unwrap();
    let limits = Limits { soft: Some(Duration::ZERO), ..Limits::default() };
    assert_eq!(search(case, &mut Table::new(16), limits, true).report.depth, 1);
}

#[test]
fn a_whole_game_against_itself_stays_legal() {
    // One table for the whole game, as in a real match, so results left from
    // earlier moves are read back in later positions.
    let mut board = Board::default();
    let mut history = Vec::new();
    let mut table = Table::new(4);
    for ply in 0..160 {
        if legal_moves(&board).is_empty() || board.halfmove_clock() >= 100 {
            break;
        }
        let case = Case { label: format!("ply {ply}"), board: board.clone(), history: history.clone() };
        let limits = Limits { nodes: Some(3_000), ..Limits::default() };
        let best = search(&case, &mut table, limits, true).best.unwrap();
        assert!(legal_moves(&board).contains(&best), "ply {ply}: {best} is not legal");
        history.push(key(&board));
        board.play(best);
    }
    assert!(history.len() > 20, "the game ended after {} plies", history.len());
}
