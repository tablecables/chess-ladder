//! Evaluators: the part of the search that scores a position.
//!
//! The search stays the same while the evaluator changes, so each stage of the
//! ladder can be measured as one swap at this seam.

use cozy_chess::{Board, Color, Piece};

/// Scores a position with no search.
pub trait Evaluator: Send + Sync {
    /// The score in centipawns from the side to move: positive means the side
    /// to move stands better.
    fn evaluate(&self, board: &Board) -> i32;
}

/// How much each piece counts towards the phase of the game. A full board
/// adds up to `FULL_PHASE`, and bare kings and pawns to zero.
const PHASE_WEIGHT: [i32; Piece::NUM] = [0, 1, 1, 2, 4, 0];
pub const FULL_PHASE: i32 = 24;

const MIDDLEGAME: usize = 0;
const ENDGAME: usize = 1;
const PIECE_NAMES: [&str; Piece::NUM] = ["pawn", "knight", "bishop", "rook", "queen", "king"];

/// Material and piece-square tables.
///
/// Each piece on each square has a weight for the middlegame and a weight for
/// the endgame. A position's score is the sum of the weights of White's pieces
/// minus the sum of Black's, blended between the two sets by how much material
/// is left on the board.
#[derive(Clone, Debug)]
pub struct PieceSquare {
    /// `weights[phase][piece][square]`, seen from White's side with a1 first.
    weights: [[[i32; 64]; Piece::NUM]; 2],
}

impl PieceSquare {
    /// The hand-made weights that Stage 1 plays with.
    pub fn hand_made() -> Self {
        Self::parse(include_str!("../weights/hand-made.txt")).expect("the built-in weights are valid")
    }

    /// Read a weights file. Its format is described at the top of
    /// `weights/hand-made.txt`.
    pub fn parse(text: &str) -> Result<Self, String> {
        let mut tokens = text
            .lines()
            .map(|line| line.split('#').next().unwrap_or(""))
            .flat_map(str::split_whitespace);
        let mut weights = [[[0; 64]; Piece::NUM]; 2];
        let mut filled = [[false; Piece::NUM]; 2];

        while let Some(name) = tokens.next() {
            let piece = PIECE_NAMES
                .iter()
                .position(|known| *known == name)
                .ok_or_else(|| format!("expected a piece name, found {name:?}"))?;
            let phases: &[usize] = match tokens.next() {
                Some("middlegame") => &[MIDDLEGAME],
                Some("endgame") => &[ENDGAME],
                Some("both") => &[MIDDLEGAME, ENDGAME],
                other => return Err(format!("{name}: expected middlegame, endgame or both, found {other:?}")),
            };
            let mut number = |what: &str| -> Result<i32, String> {
                let token = tokens.next().ok_or_else(|| format!("{name}: the file ends before {what}"))?;
                token.parse().map_err(|_| format!("{name}: expected a whole number for {what}, found {token:?}"))
            };
            let value = number("the value")?;
            let mut table = [0; 64];
            for row in 0..8 {
                for file in 0..8 {
                    // The file lists rank 8 first, and square 0 is a1.
                    table[(7 - row) * 8 + file] = value + number("the table")?;
                }
            }
            for &phase in phases {
                if filled[phase][piece] {
                    return Err(format!("{name}: given twice for the same phase"));
                }
                filled[phase][piece] = true;
                weights[phase][piece] = table;
            }
        }
        for (phase, label) in [(MIDDLEGAME, "middlegame"), (ENDGAME, "endgame")] {
            if let Some(piece) = filled[phase].iter().position(|done| !done) {
                return Err(format!("no {label} weights for the {}", PIECE_NAMES[piece]));
            }
        }
        Ok(Self { weights })
    }
}

impl Evaluator for PieceSquare {
    fn evaluate(&self, board: &Board) -> i32 {
        let mut middlegame = 0;
        let mut endgame = 0;
        let mut phase = 0;
        for color in Color::ALL {
            let sign = if color == Color::White { 1 } else { -1 };
            for piece in Piece::ALL {
                let squares = board.colored_pieces(color, piece);
                phase += PHASE_WEIGHT[piece as usize] * squares.len() as i32;
                for square in squares {
                    // Black reads the table mirrored top to bottom.
                    let seen_from_own_side = square.relative_to(color) as usize;
                    middlegame += sign * self.weights[MIDDLEGAME][piece as usize][seen_from_own_side];
                    endgame += sign * self.weights[ENDGAME][piece as usize][seen_from_own_side];
                }
            }
        }
        // Promotions can put more material on the board than the game starts with.
        let phase = phase.min(FULL_PHASE);
        // The division rounds towards zero, so a position and its mirror image
        // get exactly opposite scores.
        let for_white = (middlegame * phase + endgame * (FULL_PHASE - phase)) / FULL_PHASE;
        if board.side_to_move() == Color::White { for_white } else { -for_white }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn score(fen: &str) -> i32 {
        PieceSquare::hand_made().evaluate(&fen.parse().unwrap())
    }

    #[test]
    fn the_starting_position_is_level() {
        assert_eq!(score("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"), 0);
    }

    #[test]
    fn a_table_is_read_from_whites_side_with_rank_8_first() {
        // White's king pawn has moved to e4: the table gives e4 +20 and e2 -20.
        assert_eq!(score("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 1"), 40);
        // The same position scored for Black, who is to move.
        assert_eq!(score("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"), -40);
    }

    #[test]
    fn black_reads_its_table_mirrored() {
        // Black's king pawn on e5 is worth what White's is on e4.
        assert_eq!(score("rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2"), 0);
    }

    #[test]
    fn the_king_tables_are_blended_by_the_material_left() {
        // Bare kings are all endgame: e4 is +40 for White's king, and Black's
        // king on e8 reads e1, which is -30.
        assert_eq!(score("4k3/8/8/8/4K3/8/8/8 w - - 0 1"), 70);
        // With every piece still on, it is all middlegame. White has played
        // e4 (e2 -20, e4 +20), Nf3 (g1 -40, f3 +10), Bc4 (f1 -10, c4 +10) and
        // castled (king e1 0, g1 +30; rook h1 0, f1 0): 40 + 50 + 20 + 30.
        assert_eq!(score("rnbqkbnr/pppppppp/8/8/2B1P3/5N2/PPPP1PPP/RNBQ1RK1 w kq - 0 1"), 140);
        // One queen each and nothing else: the phase is 8 of 24, and the queens
        // cancel. The kings differ by -40 in the middlegame set and by 70 in
        // the endgame set, so the blend is (-40 * 8 + 70 * 16) / 24 = 33,
        // rounded towards zero.
        assert_eq!(score("3qk3/8/8/8/4K3/8/8/3Q4 w - - 0 1"), 33);
    }

    #[test]
    fn a_file_must_give_every_piece_for_both_phases() {
        let zeros = "0 ".repeat(64);
        let five = ["pawn", "knight", "bishop", "rook", "queen"]
            .map(|piece| format!("{piece} both 100 {zeros}"))
            .join("\n");
        assert!(PieceSquare::parse(&five).unwrap_err().contains("king"));
        assert!(PieceSquare::parse(&format!("{five}\nking middlegame 0 {zeros}")).unwrap_err().contains("endgame"));
        assert!(PieceSquare::parse(&format!("{five}\nking both 0 {zeros}")).is_ok());
        assert!(PieceSquare::parse(&format!("{five}\nking both 0 {zeros}\nking endgame 0 {zeros}")).is_err());
        assert!(PieceSquare::parse("pawn both 100 1 2 3").unwrap_err().contains("ends"));
        assert!(PieceSquare::parse("horse both 100").unwrap_err().contains("piece name"));
    }
}
