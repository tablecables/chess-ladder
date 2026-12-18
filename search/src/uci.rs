//! The UCI front end: the text protocol a match runner uses to give the search
//! a position and a clock and to get a move back.
//!
//! Beyond the standard commands it answers two of its own, which the tests
//! use: `eval` prints the evaluator's score for the current position, and
//! `moves` prints its legal moves.

use std::io::{BufRead, Write};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::thread::{self, JoinHandle};
use std::time::Duration;

use cozy_chess::{Board, Color, Move};

use crate::eval::{Evaluator, PieceSquare};
use crate::position::{from_fen, from_uci, key, legal_moves, to_uci, MATE, MATE_BOUND};
use crate::reference::Reference;
use crate::search::{Limits, Report, Search, Settings};
use crate::table::Table;

pub const NAME: &str = concat!("ladder-search ", env!("CARGO_PKG_VERSION"), " (", env!("LADDER_COMMIT"), ")");
const DEFAULT_HASH_MB: usize = 16;
const MAX_HASH_MB: usize = 4096;
/// Time kept back on every move for the trip to the match runner and back.
const OVERHEAD: Duration = Duration::from_millis(20);
/// The search recurses once per ply and each level holds a move list.
const SEARCH_STACK_BYTES: usize = 64 * 1024 * 1024;

type Output = Arc<Mutex<dyn Write + Send>>;

fn say(output: &Output, line: &str) {
    let mut out = output.lock().unwrap();
    // A closed pipe means the match runner has gone, and there is nobody to tell.
    let _ = writeln!(out, "{line}");
    let _ = out.flush();
}

/// How long to think, from the clock.
///
/// The aim is to spend about a twenty-fifth of the clock plus most of the
/// increment on each move. A pass of the search takes several times longer
/// than the one before it, so no new pass is started once a fraction of that
/// aim has gone (`soft`), and a pass that runs long is cut off (`hard`).
pub fn time_budget(clock: Duration, increment: Duration, moves_to_go: Option<u32>) -> (Duration, Duration) {
    let moves = moves_to_go.unwrap_or(25).clamp(1, 25);
    let aim = clock / moves + increment.mul_f64(0.6);
    let most = clock.saturating_sub(OVERHEAD).max(Duration::from_millis(1));
    let hard = aim.mul_f64(2.5).min(clock / 4).max(Duration::from_millis(1)).min(most);
    let soft = aim.mul_f64(0.4).min(hard);
    (soft, hard)
}

/// A score as UCI writes it: centipawns, or moves to mate.
pub fn score_text(score: i32) -> String {
    if score > MATE_BOUND {
        format!("mate {}", (MATE - score + 1) / 2)
    } else if score < -MATE_BOUND {
        format!("mate -{}", (MATE + score) / 2)
    } else {
        format!("cp {score}")
    }
}

fn line_text(board: &Board, line: &[Move]) -> String {
    let mut board = board.clone();
    let mut words = Vec::with_capacity(line.len());
    for &mv in line {
        words.push(to_uci(&board, mv));
        board.play_unchecked(mv);
    }
    words.join(" ")
}

fn info_text(board: &Board, report: &Report) -> String {
    let millis = report.elapsed.as_millis();
    let per_second = (report.nodes as f64 / report.elapsed.as_secs_f64().max(0.001)) as u64;
    let mut text = format!(
        "info depth {} score {} nodes {} nps {} time {}",
        report.depth,
        score_text(report.score),
        report.nodes,
        per_second,
        millis
    );
    if !report.line.is_empty() {
        text.push_str(" pv ");
        text.push_str(&line_text(board, &report.line));
    }
    text
}

/// The numbers of a `go` command, before the clock is turned into a budget.
/// Times are in milliseconds, and the pairs are White's then Black's.
#[derive(Debug, Default, PartialEq)]
struct Go {
    infinite: bool,
    depth: Option<u32>,
    nodes: Option<u64>,
    move_time: Option<u64>,
    clock: [Option<u64>; 2],
    increment: [u64; 2],
    moves_to_go: Option<u32>,
}

fn parse_go(words: &[&str]) -> Go {
    let mut go = Go::default();
    let mut i = 0;
    let number = |i: usize| words.get(i + 1).and_then(|word| word.parse::<i64>().ok()).map(|n| n.max(0) as u64);
    while i < words.len() {
        match words[i] {
            "infinite" => go.infinite = true,
            "depth" => go.depth = number(i).map(|n| n as u32),
            "nodes" => go.nodes = number(i),
            "movetime" => go.move_time = number(i),
            "wtime" => go.clock[0] = number(i),
            "btime" => go.clock[1] = number(i),
            "winc" => go.increment[0] = number(i).unwrap_or(0),
            "binc" => go.increment[1] = number(i).unwrap_or(0),
            "movestogo" => go.moves_to_go = number(i).map(|n| n as u32),
            _ => {}
        }
        i += 1;
    }
    go
}

fn limits_for(go: &Go, side: Color) -> Limits {
    let mut limits = Limits { depth: go.depth, nodes: go.nodes, soft: None, hard: None };
    if go.infinite {
        return limits;
    }
    if let Some(millis) = go.move_time {
        let time = Duration::from_millis(millis).saturating_sub(OVERHEAD).max(Duration::from_millis(1));
        limits.soft = Some(time);
        limits.hard = Some(time);
    } else if let Some(millis) = go.clock[side as usize] {
        let increment = Duration::from_millis(go.increment[side as usize]);
        let (soft, hard) = time_budget(Duration::from_millis(millis), increment, go.moves_to_go);
        limits.soft = Some(soft);
        limits.hard = Some(hard);
    }
    limits
}

pub struct Engine {
    output: Output,
    evaluator: Arc<dyn Evaluator>,
    table: Arc<Mutex<Table>>,
    stop: Arc<AtomicBool>,
    worker: Option<JoinHandle<()>>,
    board: Board,
    /// Keys of the game's earlier positions, oldest first.
    history: Vec<u64>,
    settings: Settings,
    reference: bool,
}

impl Engine {
    pub fn new(output: Output) -> Self {
        Self {
            output,
            evaluator: Arc::new(PieceSquare::hand_made()),
            table: Arc::new(Mutex::new(Table::new(DEFAULT_HASH_MB))),
            stop: Arc::new(AtomicBool::new(false)),
            worker: None,
            board: Board::default(),
            history: Vec::new(),
            settings: Settings::default(),
            reference: false,
        }
    }

    fn say(&self, line: &str) {
        say(&self.output, line);
    }

    /// Wait for a search that is running to finish by itself.
    pub fn wait(&mut self) {
        if let Some(worker) = self.worker.take() {
            let _ = worker.join();
        }
    }

    /// Tell a search that is running to stop, and wait until it has.
    fn halt(&mut self) {
        self.stop.store(true, Ordering::Relaxed);
        self.wait();
    }

    /// Act on one line of input. Returns false when the line was `quit`.
    pub fn handle(&mut self, line: &str) -> bool {
        let words: Vec<&str> = line.split_whitespace().collect();
        let Some(&command) = words.first() else { return true };
        match command {
            "uci" => {
                self.say(&format!("id name {NAME}"));
                self.say("id author chess-ladder");
                self.say(&format!("option name Hash type spin default {DEFAULT_HASH_MB} min 0 max {MAX_HASH_MB}"));
                self.say("option name Quiescence type check default true");
                self.say("option name Reference type check default false");
                self.say("uciok");
            }
            "isready" => self.say("readyok"),
            "ucinewgame" => {
                self.halt();
                self.table.lock().unwrap().clear();
            }
            "setoption" => {
                self.halt();
                self.set_option(&words);
            }
            "position" => {
                self.halt();
                self.set_position(&words[1..]);
            }
            "go" => {
                self.halt();
                self.go(&parse_go(&words[1..]));
            }
            "stop" => self.halt(),
            "quit" => {
                self.halt();
                return false;
            }
            "eval" => {
                self.halt();
                self.say(&format!("eval {}", self.evaluator.evaluate(&self.board)));
            }
            "moves" => {
                self.halt();
                let moves: Vec<String> = legal_moves(&self.board).into_iter().map(|mv| to_uci(&self.board, mv)).collect();
                self.say(format!("moves {}", moves.join(" ")).trim_end());
            }
            _ => self.say(&format!("info string unknown command: {line}")),
        }
        true
    }

    fn set_option(&mut self, words: &[&str]) {
        let name_at = words.iter().position(|word| *word == "name");
        let value_at = words.iter().position(|word| *word == "value");
        let (Some(name_at), Some(value_at)) = (name_at, value_at) else {
            return self.say("info string setoption needs a name and a value");
        };
        let name = words[name_at + 1..value_at].join(" ").to_lowercase();
        let value = words[value_at + 1..].join(" ");
        let on = value.eq_ignore_ascii_case("true");
        match name.as_str() {
            "hash" => match value.parse::<usize>() {
                Ok(megabytes) if megabytes <= MAX_HASH_MB => *self.table.lock().unwrap() = Table::new(megabytes),
                _ => self.say(&format!("info string Hash must be a whole number from 0 to {MAX_HASH_MB}")),
            },
            "quiescence" => self.settings.quiescence = on,
            "reference" => self.reference = on,
            _ => self.say(&format!("info string no option named {name}")),
        }
    }

    fn set_position(&mut self, words: &[&str]) {
        let moves_at = words.iter().position(|word| *word == "moves").unwrap_or(words.len());
        let start = match words.first() {
            Some(&"startpos") => Ok(Board::default()),
            Some(&"fen") => from_fen(&words[1..moves_at].join(" ")),
            _ => Err("position needs startpos or fen".to_string()),
        };
        let mut board = match start {
            Ok(board) => board,
            Err(problem) => return self.say(&format!("info string {problem}")),
        };
        let mut history = Vec::new();
        for text in words.iter().skip(moves_at + 1) {
            let Some(mv) = from_uci(&board, text) else {
                self.say(&format!("info string {text} is not a legal move here, and the moves after it were dropped"));
                break;
            };
            history.push(key(&board));
            board.play_unchecked(mv);
        }
        self.board = board;
        self.history = history;
    }

    fn go(&mut self, go: &Go) {
        self.stop.store(false, Ordering::Relaxed);
        let limits = limits_for(go, self.board.side_to_move());
        let (board, history, settings) = (self.board.clone(), self.history.clone(), self.settings);
        let (output, evaluator, table, stop) =
            (Arc::clone(&self.output), Arc::clone(&self.evaluator), Arc::clone(&self.table), Arc::clone(&self.stop));
        let (reference, infinite) = (self.reference, go.infinite);

        let think = move || {
            let best = if reference {
                let depth = limits.depth.unwrap_or(1).max(1);
                let mut plain = Reference::new(&*evaluator, settings.quiescence, &history);
                let (score, best) = plain.search(&board, depth).expect("no budget was set");
                say(&output, &format!("info depth {depth} score {} nodes {}", score_text(score), plain.nodes));
                best
            } else {
                let mut table = table.lock().unwrap();
                let mut search = Search::new(&*evaluator, &mut table, settings, &stop);
                let outcome = search.run(&board, &history, limits, |report| say(&output, &info_text(&board, report)));
                // `go infinite` must not answer before it is told to stop.
                while infinite && !stop.load(Ordering::Relaxed) {
                    thread::sleep(Duration::from_millis(1));
                }
                // The passes above reported as they finished. This last line
                // carries the full count of positions, including a pass that
                // was cut short.
                say(&output, &info_text(&board, &outcome.report));
                outcome.best
            };
            let text = best.map_or("0000".to_string(), |mv| to_uci(&board, mv));
            say(&output, &format!("bestmove {text}"));
        };
        self.worker = Some(
            thread::Builder::new()
                .name("search".into())
                .stack_size(SEARCH_STACK_BYTES)
                .spawn(think)
                .expect("the search thread starts"),
        );
    }
}

/// Read commands until `quit` or the end of the input. At the end of the
/// input a search that is running is left to finish, so that commands can be
/// piped in.
pub fn run(input: impl BufRead, output: Output) {
    let mut engine = Engine::new(output);
    for line in input.lines() {
        let Ok(line) = line else { break };
        if !engine.handle(&line) {
            return;
        }
    }
    engine.wait();
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Feed lines to a fresh engine, letting each search finish, and return what it printed.
    fn session(lines: &[&str]) -> Vec<String> {
        let buffer: Arc<Mutex<Vec<u8>>> = Arc::new(Mutex::new(Vec::new()));
        let mut engine = Engine::new(buffer.clone());
        for line in lines {
            engine.handle(line);
            engine.wait();
        }
        let text = String::from_utf8(buffer.lock().unwrap().clone()).unwrap();
        text.lines().map(str::to_string).collect()
    }

    fn last_with<'a>(lines: &'a [String], start: &str) -> &'a str {
        lines.iter().rev().find(|line| line.starts_with(start)).unwrap_or_else(|| panic!("no line starts with {start:?}"))
    }

    #[test]
    fn it_introduces_itself_and_lists_its_options() {
        let lines = session(&["uci", "isready"]);
        assert!(lines[0].starts_with("id name ladder-search "));
        for option in ["Hash", "Quiescence", "Reference"] {
            assert!(lines.iter().any(|line| line.starts_with(&format!("option name {option} "))));
        }
        assert_eq!(lines[lines.len() - 2], "uciok");
        assert_eq!(lines[lines.len() - 1], "readyok");
    }

    #[test]
    fn it_plays_a_legal_move_from_a_move_list_with_castling_and_en_passant() {
        let moves = "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 e1g1 g8f6 d2d4 e5d4 e4e5 d7d5 e5d6";
        let lines = session(&[&format!("position startpos moves {moves}"), "moves", "go depth 3"]);
        let legal: Vec<&str> = last_with(&lines, "moves ").split_whitespace().skip(1).collect();
        let best = last_with(&lines, "bestmove ").split_whitespace().nth(1).unwrap();
        assert!(legal.contains(&best), "{best} is not among {legal:?}");
        assert!(!lines.iter().any(|line| line.contains("not a legal move")));
    }

    #[test]
    fn it_reports_a_mate_in_moves_not_plies() {
        let lines = session(&["position fen k7/8/2K5/8/8/8/8/7R w - - 0 1", "go depth 4"]);
        assert!(last_with(&lines, "info depth 4").contains("score mate 2"));
        let lines = session(&["position fen k7/8/1K6/8/8/8/8/7R b - - 0 1", "go depth 3"]);
        assert!(last_with(&lines, "info depth 3").contains("score mate -1"));
        assert_eq!(last_with(&lines, "bestmove"), "bestmove a8b8");
    }

    #[test]
    fn mate_scores_are_written_from_both_sides() {
        assert_eq!(score_text(MATE - 1), "mate 1");
        assert_eq!(score_text(MATE - 3), "mate 2");
        assert_eq!(score_text(-(MATE - 2)), "mate -1");
        assert_eq!(score_text(-(MATE - 4)), "mate -2");
        assert_eq!(score_text(-MATE), "mate -0");
        assert_eq!(score_text(-250), "cp -250");
    }

    #[test]
    fn a_finished_game_has_no_move() {
        let lines = session(&["position fen 7k/6Q1/6K1/8/8/8/8/8 b - - 0 1", "go depth 2"]);
        assert_eq!(last_with(&lines, "bestmove"), "bestmove 0000");
    }

    #[test]
    fn a_node_limit_is_kept_exactly_and_the_search_repeats() {
        let run = || {
            let lines = session(&["position startpos moves e2e4 e7e5", "go nodes 20000"]);
            (last_with(&lines, "info ").to_string(), last_with(&lines, "bestmove").to_string())
        };
        let (info, best) = run();
        assert!(info.contains(" nodes 20000 "), "{info}");
        let (again, best_again) = run();
        let without_time = |line: &str| line.split(" nps ").next().unwrap().to_string();
        assert_eq!(without_time(&info), without_time(&again));
        assert_eq!(best, best_again);
    }

    #[test]
    fn reference_mode_and_the_evaluator_can_be_reached() {
        let lines = session(&[
            "setoption name Reference value true",
            "setoption name Quiescence value false",
            "position startpos moves e2e4",
            "eval",
            "go depth 1",
        ]);
        assert_eq!(last_with(&lines, "eval"), "eval -40");
        // One ply deep and by the tables alone, Black's best reply is a knight
        // to f6 or c6, worth 50 against White's 40. The count is the root and
        // Black's 20 replies.
        assert_eq!(last_with(&lines, "info depth 1"), "info depth 1 score cp 10 nodes 21");
    }

    #[test]
    fn a_bad_move_or_option_is_reported_and_does_not_stop_it() {
        let lines = session(&["position startpos moves e2e5", "setoption name Nope value 1", "bogus", "go depth 1"]);
        assert!(lines[0].contains("e2e5 is not a legal move"));
        assert!(lines[1].contains("no option named nope"));
        assert!(lines[2].contains("unknown command"));
        assert!(last_with(&lines, "bestmove").len() > "bestmove ".len());
    }

    #[test]
    fn the_time_budget_follows_the_clock() {
        let ms = Duration::from_millis;
        // 10 seconds with 0.1 a move: aim 460 ms, so stop starting passes at 184 and cut off at 1150.
        assert_eq!(time_budget(ms(10_000), ms(100), None), (ms(184), ms(1150)));
        // Almost out of time: the cut-off is a quarter of the clock.
        let (soft, hard) = time_budget(ms(250), ms(100), None);
        assert_eq!((soft, hard), (ms(28), ms(62) + Duration::from_micros(500)));
        // Never more than the clock allows, and never nothing.
        let (soft, hard) = time_budget(ms(3), ms(0), None);
        assert!(soft <= hard && hard <= ms(1));
        // A fixed number of moves to the next time control divides the clock.
        let (_, to_go) = time_budget(ms(10_000), ms(0), Some(5));
        assert_eq!(to_go, ms(2500));
    }

    #[test]
    fn go_reads_the_clock_of_the_side_to_move() {
        let go = parse_go(&"wtime 10000 btime 250 winc 100 binc 100".split(' ').collect::<Vec<_>>());
        assert_eq!(limits_for(&go, Color::White).hard, Some(Duration::from_millis(1150)));
        assert!(limits_for(&go, Color::Black).hard.unwrap() < Duration::from_millis(100));
        let fixed = parse_go(&["movetime", "100", "depth", "9"]);
        let limits = limits_for(&fixed, Color::White);
        assert_eq!((limits.depth, limits.soft, limits.hard), (Some(9), Some(Duration::from_millis(80)), Some(Duration::from_millis(80))));
        let forever = parse_go(&["infinite"]);
        assert!(limits_for(&forever, Color::White).hard.is_none());
    }

    #[test]
    fn a_move_on_the_clock_comes_back_inside_its_budget() {
        let started = std::time::Instant::now();
        let lines = session(&["position startpos", "go wtime 250 btime 250 winc 100 binc 100"]);
        assert!(started.elapsed() < Duration::from_millis(250), "took {:?}, which loses on time", started.elapsed());
        assert!(last_with(&lines, "bestmove").len() > "bestmove ".len());
    }

    #[test]
    fn stop_ends_an_endless_search_with_a_move() {
        let buffer: Arc<Mutex<Vec<u8>>> = Arc::new(Mutex::new(Vec::new()));
        let mut engine = Engine::new(buffer.clone());
        engine.handle("position startpos");
        engine.handle("go infinite");
        thread::sleep(Duration::from_millis(50));
        assert!(!String::from_utf8(buffer.lock().unwrap().clone()).unwrap().contains("bestmove"));
        engine.handle("isready");
        engine.handle("stop");
        let text = String::from_utf8(buffer.lock().unwrap().clone()).unwrap();
        assert!(text.contains("readyok"));
        assert!(text.trim_end().lines().last().unwrap().starts_with("bestmove "));
    }
}
