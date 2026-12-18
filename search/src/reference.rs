//! Reference mode: the search with nothing clever in it.
//!
//! It looks at every move of every position to a fixed depth, keeps no table,
//! puts the moves in no special order and never stops a line early. It is far
//! too slow to play with. It exists to be obviously right, so that the real
//! search in `search.rs` can be tested against it, and so that it can itself
//! be tested against a plain search written in another language.
//!
//! Both searches follow the same rules, which are the contract between them:
//!
//! 1. A position where the side to move has no legal move is checkmate or
//!    stalemate. Checkmate scores `-(MATE - ply)`, stalemate scores 0.
//! 2. Otherwise, a position that has occurred before, in the game or in the
//!    line, is a draw and scores 0. So is one where fifty moves have passed
//!    with no capture or pawn move. The root is never scored as a draw.
//! 3. Otherwise, with no depth left, the position is a leaf. With quiescence
//!    off, a leaf scores what the evaluator says.
//! 4. With quiescence on, a leaf is searched further, by rules 1 and 2 and
//!    this one: in check, every legal move is tried. Out of check, the side to
//!    move may stop and take the evaluator's score, or try any capture or
//!    promotion.

use cozy_chess::{Board, Move};

use crate::eval::Evaluator;
use crate::position::{in_check, is_capture_or_promotion, key, legal_moves, no_moves_score, repeated, INFINITY};

pub struct Reference<'a> {
    evaluator: &'a dyn Evaluator,
    quiescence: bool,
    draws: bool,
    /// Keys of the positions before the one being looked at, oldest first.
    earlier: Vec<u64>,
    pub nodes: u64,
    /// Give up once this many positions have been looked at.
    budget: u64,
}

/// The search grew past its budget of positions.
#[derive(Debug, PartialEq, Eq)]
pub struct TooBig;

impl<'a> Reference<'a> {
    /// `history` holds the keys of the game's earlier positions, oldest first.
    pub fn new(evaluator: &'a dyn Evaluator, quiescence: bool, history: &[u64]) -> Self {
        Self { evaluator, quiescence, draws: true, earlier: history.to_vec(), nodes: 0, budget: u64::MAX }
    }

    /// Leave out rule 2, so that a position's score does not depend on the
    /// moves that led to it. The tests of the transposition table need this.
    pub fn without_draws(mut self) -> Self {
        self.draws = false;
        self
    }

    pub fn with_budget(mut self, positions: u64) -> Self {
        self.budget = positions;
        self
    }

    /// The score of the position searched `depth` plies deep, from the side to
    /// move, and a move that reaches it. There is no move when the game is
    /// already over.
    pub fn search(&mut self, board: &Board, depth: u32) -> Result<(i32, Option<Move>), TooBig> {
        self.nodes = 1;
        let moves = legal_moves(board);
        if moves.is_empty() {
            return Ok((no_moves_score(board, 0), None));
        }
        let mut best = (-INFINITY, None);
        self.earlier.push(key(board));
        for mv in moves {
            let mut child = board.clone();
            child.play_unchecked(mv);
            let score = -self.value(&child, depth.saturating_sub(1), 1)?;
            if score > best.0 {
                best = (score, Some(mv));
            }
        }
        self.earlier.pop();
        Ok(best)
    }

    fn value(&mut self, board: &Board, depth: u32, ply: usize) -> Result<i32, TooBig> {
        self.nodes += 1;
        if self.nodes > self.budget {
            return Err(TooBig);
        }
        let moves = legal_moves(board);
        if moves.is_empty() {
            return Ok(no_moves_score(board, ply));
        }
        let key = key(board);
        if self.draws && (repeated(key, &self.earlier, board.halfmove_clock()) || board.halfmove_clock() >= 100) {
            return Ok(0);
        }

        let at_leaf = depth == 0;
        let mut best = -INFINITY;
        if at_leaf {
            if !self.quiescence {
                return Ok(self.evaluator.evaluate(board));
            }
            if !in_check(board) {
                best = self.evaluator.evaluate(board);
            }
        }
        let follow_all = !at_leaf || in_check(board);

        self.earlier.push(key);
        for mv in moves {
            if follow_all || is_capture_or_promotion(board, mv) {
                let mut child = board.clone();
                child.play_unchecked(mv);
                best = best.max(-self.value(&child, depth.saturating_sub(1), ply + 1)?);
            }
        }
        self.earlier.pop();
        Ok(best)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::eval::PieceSquare;
    use crate::position::{from_fen, from_uci, to_uci, MATE};

    fn search(fen: &str, depth: u32, quiescence: bool) -> (i32, String) {
        let board = from_fen(fen).unwrap();
        let evaluator = PieceSquare::hand_made();
        let (score, best) = Reference::new(&evaluator, quiescence, &[]).search(&board, depth).unwrap();
        (score, best.map_or(String::new(), |mv| to_uci(&board, mv)))
    }

    #[test]
    fn it_finds_a_mate_in_one() {
        // The rook goes to the back rank.
        assert_eq!(search("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1", 1, false), (MATE - 1, "a1a8".into()));
        // Searching deeper does not change a mate that is already there.
        assert_eq!(search("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1", 3, false).0, MATE - 1);
    }

    #[test]
    fn it_finds_a_mate_in_two_and_counts_the_plies() {
        // 1. Kb6 Kb8 2. Rh8 mate. Two plies deep the mate is out of sight.
        let fen = "k7/8/2K5/8/8/8/8/7R w - - 0 1";
        assert!(search(fen, 2, false).0 < MATE - 100);
        assert_eq!(search(fen, 3, false), (MATE - 3, "c6b6".into()));
        assert_eq!(search(fen, 4, false).0, MATE - 3);
    }

    #[test]
    fn the_side_being_mated_sees_it_as_a_loss() {
        // Black has one legal move, and is mated after it.
        assert_eq!(search("k7/8/1K6/8/8/8/8/7R b - - 0 1", 2, false), (-(MATE - 2), "a8b8".into()));
    }

    #[test]
    fn stalemate_and_checkmate_at_the_root_have_no_move() {
        assert_eq!(search("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1", 2, false), (0, String::new()));
        assert_eq!(search("7k/6Q1/6K1/8/8/8/8/8 b - - 0 1", 2, false), (-MATE, String::new()));
    }

    #[test]
    fn a_leaf_without_quiescence_stops_in_the_middle_of_an_exchange() {
        // The queen can take a pawn that another pawn defends. One ply deep
        // that looks like winning a pawn. Quiescence sees the recapture.
        let fen = "4k3/8/3p4/4p3/8/8/8/4Q1K1 w - - 0 1";
        let (plain, best) = search(fen, 1, false);
        assert_eq!(best, "e1e5");
        let (quiet, quiet_best) = search(fen, 1, true);
        assert_ne!(quiet_best, "e1e5");
        assert!(plain > quiet);
    }

    #[test]
    fn quiescence_tries_every_move_when_in_check() {
        // White takes the pawn with check. Black's only good answer is the
        // quiet king move that also attacks the rook, which a search of
        // captures alone would never try.
        let fen = "6k1/5pR1/8/8/8/8/8/6K1 b - - 0 1";
        let (score, best) = search(fen, 1, true);
        assert_eq!(best, "g8g7");
        assert!(score > -200, "the rook is lost, so Black is not a rook down: {score}");
    }

    #[test]
    fn a_position_from_the_game_is_a_draw_when_it_comes_round_again() {
        // White is a rook up and would win, but the only line searched here
        // goes back to a position the game has already had.
        let mut board = from_fen("7k/8/8/8/8/8/8/R6K w - - 0 1").unwrap();
        let mut history = Vec::new();
        for text in ["a1a2", "h8g8", "a2a1"] {
            history.push(key(&board));
            let mv = from_uci(&board, text).unwrap();
            board.play(mv);
        }
        // Black to move. Kh8 brings the first position back.
        let evaluator = PieceSquare::hand_made();
        let mut reference = Reference::new(&evaluator, false, &history);
        let back = from_uci(&board, "g8h8").unwrap();
        let mut after = board.clone();
        after.play(back);
        reference.earlier.push(key(&board));
        assert_eq!(reference.value(&after, 3, 1), Ok(0));
    }

    #[test]
    fn fifty_moves_without_progress_is_a_draw_but_not_at_the_root() {
        let evaluator = PieceSquare::hand_made();
        let board = from_fen("7k/8/8/8/8/8/8/R6K w - - 99 80").unwrap();
        let (score, _) = Reference::new(&evaluator, false, &[]).search(&board, 1).unwrap();
        // Every rook or king move makes it 100. The pawnless position has no other kind.
        assert_eq!(score, 0);
        // At the root the counter is not looked at, and a capture or a mate still counts.
        let mating = from_fen("6k1/5ppp/8/8/8/8/8/R5K1 w - - 99 80").unwrap();
        let (score, _) = Reference::new(&evaluator, false, &[]).search(&mating, 1).unwrap();
        assert_eq!(score, MATE - 1, "checkmate on the hundredth half-move is still checkmate");
    }

    #[test]
    fn it_gives_up_past_its_budget() {
        let evaluator = PieceSquare::hand_made();
        let board = Board::default();
        assert_eq!(Reference::new(&evaluator, false, &[]).with_budget(100).search(&board, 3), Err(TooBig));
        let mut small = Reference::new(&evaluator, false, &[]).with_budget(100);
        assert!(small.search(&board, 1).is_ok());
        assert_eq!(small.nodes, 21);
    }
}
