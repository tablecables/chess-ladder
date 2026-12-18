//! The search that plays: alpha-beta with iterative deepening, quiescence, a
//! transposition table and simple move ordering.
//!
//! It follows the rules set out at the top of `reference.rs` and must give the
//! same score as that plain search wherever the two can be compared. Every
//! difference between them is a way of not looking at positions that cannot
//! change the answer:
//!
//! - **Alpha-beta.** Each position is searched with a window of scores that
//!   still matter. Once a move shows the position is too good for the side to
//!   move, the opponent would never allow it, and the rest of its moves are
//!   skipped.
//! - **Move ordering.** A cutoff comes sooner when the best move is tried
//!   first, so captures of big pieces by small ones go ahead of quiet moves,
//!   and the move that was best last time goes ahead of everything.
//! - **Iterative deepening.** The position is searched one ply deep, then two,
//!   and so on. Each pass leaves its best moves behind for the next pass to
//!   try first, and there is always a finished pass to play from when the
//!   clock runs out.
//! - **Transposition table.** A position reached again by a different order of
//!   moves takes its result from the table.

use std::sync::atomic::{AtomicBool, Ordering};
use std::time::{Duration, Instant};

use cozy_chess::{Board, Move, Piece};

use crate::eval::Evaluator;
use crate::position::{
    has_legal_move, in_check, key, no_moves_score, pawn_special_targets, repeated, them, INFINITY, MAX_PLY,
};
use crate::table::{Bound, Table};

/// The deepest pass the search will start.
pub const MAX_DEPTH: u32 = 100;
/// How many positions pass between looks at the clock and the stop signal.
const POSITIONS_PER_CLOCK_CHECK: u64 = 1024;

/// When to stop. Every limit that is set applies, and the first pass is always
/// finished so that there is a move to play.
#[derive(Clone, Copy, Debug, Default)]
pub struct Limits {
    /// Stop after the pass of this depth.
    pub depth: Option<u32>,
    /// Stop once this many positions have been looked at.
    pub nodes: Option<u64>,
    /// Do not start another pass once this much time has gone.
    pub soft: Option<Duration>,
    /// Stop in the middle of a pass once this much time has gone.
    pub hard: Option<Duration>,
}

#[derive(Clone, Copy, Debug)]
pub struct Settings {
    /// Search captures at the leaves until the position is quiet.
    pub quiescence: bool,
    /// Score a repeated position, and fifty moves without progress, as a draw.
    /// Always on in play.
    pub draws: bool,
    /// Let the table answer with a result that was searched deeper than was
    /// asked for. Always on in play: a deeper result is a better one.
    pub deeper_results: bool,
}

impl Default for Settings {
    fn default() -> Self {
        Self { quiescence: true, draws: true, deeper_results: true }
    }
}

impl Settings {
    /// The settings under which the table cannot change a score at any depth,
    /// which is what lets the tests check it against a search without one.
    ///
    /// With both off, a position's score at a given depth depends on nothing
    /// but the position: not on the moves that led to it, which the draw
    /// rules look at, and not on how deep some other line happened to search
    /// it.
    pub fn table_is_exact(quiescence: bool) -> Self {
        Self { quiescence, draws: false, deeper_results: false }
    }
}

/// What the search knows after a pass.
#[derive(Clone, Debug)]
pub struct Report {
    pub depth: u32,
    pub score: i32,
    pub nodes: u64,
    pub elapsed: Duration,
    /// The line the search expects, starting with the move to play.
    pub line: Vec<Move>,
}

/// The result of a whole search.
#[derive(Clone, Debug)]
pub struct Outcome {
    /// The move to play. There is none when the game is already over.
    pub best: Option<Move>,
    /// The last finished pass.
    pub report: Report,
}

pub struct Search<'a> {
    evaluator: &'a dyn Evaluator,
    table: &'a mut Table,
    settings: Settings,
    stop: &'a AtomicBool,
    limits: Limits,
    started: Instant,
    nodes: u64,
    /// Set when a limit was hit in the middle of a pass. Scores coming back up
    /// the tree after that are meaningless and are thrown away.
    aborted: bool,
    /// False during the first pass, which is always finished.
    may_abort: bool,
    /// Keys of the positions before the one being looked at, oldest first.
    earlier: Vec<u64>,
    /// `lines[ply]` is the best line found from the position at that ply.
    lines: Vec<Vec<Move>>,
    /// The best root move of the pass in progress, once one has been fully searched.
    root_best: Option<Move>,
    /// The root move to try first: the best move of the pass before.
    root_first: Option<Move>,
}

/// A move waiting to be searched, with the number it is ordered by.
#[derive(Clone, Copy)]
struct Candidate {
    mv: Move,
    order: i32,
}

/// The legal moves of one position, held on the stack. No position has more
/// than 218.
struct Candidates {
    list: [Candidate; 256],
    len: usize,
}

const ORDER_FIRST: i32 = 1_000_000;
const ORDER_QUEEN_PROMOTION: i32 = 20_000;
const ORDER_CAPTURE: i32 = 10_000;

impl Candidates {
    fn new() -> Self {
        let blank = Candidate { mv: Move { from: cozy_chess::Square::A1, to: cozy_chess::Square::A1, promotion: None }, order: 0 };
        Self { list: [blank; 256], len: 0 }
    }

    /// Collect the legal moves of `board`, or only its captures and promotions.
    /// Returns whether the position has any legal move at all.
    fn generate(&mut self, board: &Board, captures_only: bool, first: Option<Move>) -> bool {
        let their_pieces = board.colors(them(board));
        let special = pawn_special_targets(board);
        let mut any = false;
        board.generate_moves(|mut piece_moves| {
            any = true;
            let piece = piece_moves.piece;
            if captures_only {
                piece_moves.to &= if piece == Piece::Pawn { their_pieces | special } else { their_pieces };
            }
            for mv in piece_moves {
                let mut order = 0;
                if their_pieces.has(mv.to) {
                    // The most valuable victim first, and among those the least valuable attacker.
                    let victim = board.piece_on(mv.to).map_or(0, |taken| taken as i32);
                    order += ORDER_CAPTURE + 100 * (victim + 1) - piece as i32;
                } else if piece == Piece::Pawn && special.has(mv.to) && mv.promotion.is_none() {
                    order += ORDER_CAPTURE + 100; // en passant takes a pawn
                }
                if mv.promotion == Some(Piece::Queen) {
                    order += ORDER_QUEEN_PROMOTION;
                }
                if Some(mv) == first {
                    order = ORDER_FIRST;
                }
                self.list[self.len] = Candidate { mv, order };
                self.len += 1;
            }
            false
        });
        self.sort();
        any
    }

    /// Highest order first. Moves with equal order keep the order they were
    /// generated in, so the search does the same thing every time.
    fn sort(&mut self) {
        for i in 1..self.len {
            let candidate = self.list[i];
            let mut j = i;
            while j > 0 && self.list[j - 1].order < candidate.order {
                self.list[j] = self.list[j - 1];
                j -= 1;
            }
            self.list[j] = candidate;
        }
    }
}

impl<'a> Search<'a> {
    pub fn new(evaluator: &'a dyn Evaluator, table: &'a mut Table, settings: Settings, stop: &'a AtomicBool) -> Self {
        Self {
            evaluator,
            table,
            settings,
            stop,
            limits: Limits::default(),
            started: Instant::now(),
            nodes: 0,
            aborted: false,
            may_abort: false,
            earlier: Vec::new(),
            lines: vec![Vec::new(); MAX_PLY + 2],
            root_best: None,
            root_first: None,
        }
    }

    /// Search `board` until a limit is reached. `history` holds the keys of
    /// the game's earlier positions, oldest first. `on_pass` is called after
    /// every finished pass.
    pub fn run(&mut self, board: &Board, history: &[u64], limits: Limits, mut on_pass: impl FnMut(&Report)) -> Outcome {
        self.limits = limits;
        self.started = Instant::now();
        self.nodes = 0;
        self.aborted = false;
        self.earlier = history.to_vec();
        self.root_first = None;

        let mut outcome = Outcome {
            best: None,
            report: Report { depth: 0, score: no_moves_score(board, 0), nodes: 0, elapsed: Duration::ZERO, line: Vec::new() },
        };
        if !has_legal_move(board) {
            return outcome;
        }

        let last_depth = limits.depth.unwrap_or(MAX_DEPTH).clamp(1, MAX_DEPTH);
        for depth in 1..=last_depth {
            self.may_abort = depth > 1;
            self.root_best = None;
            let score = self.node(board, depth as i32, -INFINITY, INFINITY, 0);
            // A pass that was cut short still tried last pass's best move
            // first. Any move it finished after that and preferred really is
            // better at this depth, so the move is kept and the score is not.
            if let Some(best) = self.root_best {
                outcome.best = Some(best);
                self.root_first = Some(best);
            }
            if self.aborted {
                break;
            }
            outcome.report = Report {
                depth,
                score,
                nodes: self.nodes,
                elapsed: self.started.elapsed(),
                line: self.lines[0].clone(),
            };
            on_pass(&outcome.report);
            if limits.soft.is_some_and(|soft| self.started.elapsed() >= soft) {
                break;
            }
        }
        outcome.report.nodes = self.nodes;
        outcome.report.elapsed = self.started.elapsed();
        outcome
    }

    /// Has a limit been reached in the middle of a pass?
    fn out_of_budget(&mut self) -> bool {
        if self.aborted {
            return true;
        }
        if !self.may_abort {
            return false;
        }
        if self.limits.nodes.is_some_and(|limit| self.nodes >= limit) {
            self.aborted = true;
        } else if self.nodes % POSITIONS_PER_CLOCK_CHECK == 0 {
            let out_of_time = self.limits.hard.is_some_and(|hard| self.started.elapsed() >= hard);
            self.aborted = out_of_time || self.stop.load(Ordering::Relaxed);
        }
        self.aborted
    }

    /// The score of `board` searched `depth` plies deep, from the side to
    /// move, as far as the window from `alpha` to `beta` needs it. A score
    /// inside the window is exact. A score at or below `alpha` means "no
    /// better than this", and one at or above `beta` means "at least this".
    fn node(&mut self, board: &Board, depth: i32, mut alpha: i32, beta: i32, ply: usize) -> i32 {
        if self.out_of_budget() {
            return 0;
        }
        self.nodes += 1;
        self.lines[ply].clear();

        let key = key(board);
        if ply > 0 && self.settings.draws {
            if repeated(key, &self.earlier, board.halfmove_clock()) {
                return 0; // it had a legal move last time, so it is not mate
            }
            if board.halfmove_clock() >= 100 {
                return if has_legal_move(board) { 0 } else { no_moves_score(board, ply) };
            }
        }
        if ply >= MAX_PLY {
            return self.evaluator.evaluate(board);
        }
        if depth <= 0 {
            return self.leaf(board, key, alpha, beta, ply);
        }

        let mut first = if ply == 0 { self.root_first } else { None };
        if let Some(stored) = self.table.probe(key, ply) {
            let deep_enough = match self.settings.deeper_results {
                true => stored.depth >= depth as u32,
                false => stored.depth == depth as u32,
            };
            if ply > 0 && deep_enough {
                if let Some(score) = stored.answers(alpha, beta) {
                    return score;
                }
            }
            first = first.or(stored.best);
        }

        let mut candidates = Candidates::new();
        if !candidates.generate(board, false, first) {
            return no_moves_score(board, ply);
        }

        let alpha_at_entry = alpha;
        let mut best = -INFINITY;
        let mut best_move = None;
        self.earlier.push(key);
        for i in 0..candidates.len {
            let mv = candidates.list[i].mv;
            let mut child = board.clone();
            child.play_unchecked(mv);
            let score = -self.node(&child, depth - 1, -beta, -alpha, ply + 1);
            if self.aborted {
                break;
            }
            if score > best {
                best = score;
                best_move = Some(mv);
                if score > alpha {
                    alpha = score;
                    self.extend_line(ply, mv);
                    if ply == 0 {
                        self.root_best = Some(mv);
                    }
                    if alpha >= beta {
                        break; // too good: the opponent will not allow this position
                    }
                }
            }
        }
        self.earlier.pop();
        if self.aborted {
            return 0;
        }

        let bound = Bound::of(best, alpha_at_entry, beta);
        self.table.store(key, ply, depth as u32, best, bound, best_move);
        best
    }

    /// A position with no depth left. The checks for a repeated position and
    /// for fifty moves have already been made.
    fn leaf(&mut self, board: &Board, key: u64, mut alpha: i32, beta: i32, ply: usize) -> i32 {
        let checked = in_check(board);
        if !self.settings.quiescence {
            return if has_legal_move(board) { self.evaluator.evaluate(board) } else { no_moves_score(board, ply) };
        }

        // In check, every move is tried and there is no standing still.
        let mut candidates = Candidates::new();
        if !candidates.generate(board, !checked, None) {
            return no_moves_score(board, ply);
        }
        let mut best = -INFINITY;
        if !checked {
            best = self.evaluator.evaluate(board);
            if best >= beta {
                return best;
            }
            alpha = alpha.max(best);
        }

        self.earlier.push(key);
        for i in 0..candidates.len {
            let mut child = board.clone();
            child.play_unchecked(candidates.list[i].mv);
            let score = -self.node(&child, 0, -beta, -alpha, ply + 1);
            if self.aborted {
                break;
            }
            if score > best {
                best = score;
                if score > alpha {
                    alpha = score;
                    if alpha >= beta {
                        break;
                    }
                }
            }
        }
        self.earlier.pop();
        if self.aborted { 0 } else { best }
    }

    /// The best line from `ply` is `mv` followed by the best line from the ply below.
    fn extend_line(&mut self, ply: usize, mv: Move) {
        let (upper, lower) = self.lines.split_at_mut(ply + 1);
        let line = &mut upper[ply];
        line.clear();
        line.push(mv);
        line.extend_from_slice(&lower[0]);
    }
}
