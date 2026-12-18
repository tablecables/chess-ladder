//! What the search needs from a position beyond the board library: a key for
//! "the same position", the scores that end a line, and moves written the way
//! UCI writes them.

use cozy_chess::{get_pawn_attacks, BitBoard, Board, Color, File, Move, Piece, Rank, Square};

/// The score for giving checkmate at the root. A mate found `ply` plies below
/// the root scores `MATE - ply`, so a quicker mate scores higher.
pub const MATE: i32 = 32_000;
/// Larger than any score a position can have.
pub const INFINITY: i32 = 32_001;
/// The search never goes deeper than this many plies below the root.
pub const MAX_PLY: usize = 128;
/// Scores above this are checkmates, not evaluations.
pub const MATE_BOUND: i32 = MATE - MAX_PLY as i32 - 1;

/// A number that is equal for two positions exactly when the rules of chess
/// treat them as the same position: the same pieces, side to move and castling
/// rights, and the same en passant capture on offer.
///
/// The board library notes an en passant file after every two-square pawn
/// move. The rules count it only when a pawn can legally make the capture, so
/// the file is left out of the key when none can.
pub fn key(board: &Board) -> u64 {
    match board.en_passant() {
        Some(file) if en_passant_is_legal(board, file) => board.hash(),
        _ => board.hash_without_ep(),
    }
}

fn en_passant_is_legal(board: &Board, file: File) -> bool {
    let us = board.side_to_move();
    let target = Square::new(file, Rank::Sixth.relative_to(us));
    let capturers = get_pawn_attacks(target, !us) & board.colored_pieces(us, Piece::Pawn);
    capturers.into_iter().any(|from| board.is_legal(Move { from, to: target, promotion: None }))
}

/// Has this position occurred before, in the game or earlier in the line being
/// searched? `earlier` holds the keys of every position before this one,
/// oldest first.
///
/// Only positions since the last capture or pawn move can match, and only
/// those with the same side to move, so the scan steps back two plies at a
/// time for as far as the fifty-move counter reaches.
pub fn repeated(key: u64, earlier: &[u64], halfmove_clock: u8) -> bool {
    let reach = (halfmove_clock as usize).min(earlier.len());
    let mut back = 4; // the nearest a position can come round again
    while back <= reach {
        if earlier[earlier.len() - back] == key {
            return true;
        }
        back += 2;
    }
    false
}

/// The score of a position where the side to move has no legal move, seen from
/// that side: checkmate, counted from the root, or stalemate.
pub fn no_moves_score(board: &Board, ply: usize) -> i32 {
    if board.checkers().is_empty() { 0 } else { -(MATE - ply as i32) }
}

pub fn has_legal_move(board: &Board) -> bool {
    board.generate_moves(|_| true)
}

pub fn in_check(board: &Board) -> bool {
    !board.checkers().is_empty()
}

/// Every legal move, in the order the board library produces them.
pub fn legal_moves(board: &Board) -> Vec<Move> {
    let mut moves = Vec::with_capacity(48);
    board.generate_moves(|piece_moves| {
        moves.extend(piece_moves);
        false
    });
    moves
}

/// The squares a pawn of the side to move can only reach by promoting or by
/// capturing en passant.
pub fn pawn_special_targets(board: &Board) -> BitBoard {
    let us = board.side_to_move();
    let last_rank = Rank::Eighth.relative_to(us).bitboard();
    match board.en_passant() {
        Some(file) => last_rank | Square::new(file, Rank::Sixth.relative_to(us)).bitboard(),
        None => last_rank,
    }
}

/// Does this legal move capture a piece or promote a pawn? These are the moves
/// that quiescence follows.
pub fn is_capture_or_promotion(board: &Board, mv: Move) -> bool {
    if board.colors(!board.side_to_move()).has(mv.to) {
        return true;
    }
    board.piece_on(mv.from) == Some(Piece::Pawn) && pawn_special_targets(board).has(mv.to)
}

/// The move as UCI writes it. The board library writes castling as the king
/// taking its own rook, and UCI writes it as the king moving two squares.
pub fn to_uci(board: &Board, mv: Move) -> String {
    if board.colors(board.side_to_move()).has(mv.to) {
        let file = if mv.to.file() > mv.from.file() { File::G } else { File::C };
        return format!("{}{}", mv.from, Square::new(file, mv.from.rank()));
    }
    mv.to_string()
}

/// Read a move written the UCI way. Returns `None` when the text is not a
/// legal move in this position.
pub fn from_uci(board: &Board, text: &str) -> Option<Move> {
    let mut mv: Move = text.parse().ok()?;
    let us = board.side_to_move();
    if board.piece_on(mv.from) == Some(Piece::King) && board.king(us) == mv.from {
        let files_moved = mv.to.file() as i32 - mv.from.file() as i32;
        if files_moved.abs() == 2 {
            let rights = board.castle_rights(us);
            let rook_file = if files_moved > 0 { rights.short } else { rights.long };
            mv.to = Square::new(rook_file?, mv.from.rank());
        }
    }
    board.is_legal(mv).then_some(mv)
}

/// Read a position from FEN. The two move counters may be left off, as some
/// programs do.
pub fn from_fen(fen: &str) -> Result<Board, String> {
    let fields: Vec<&str> = fen.split_whitespace().collect();
    let full = match fields.len() {
        4 => format!("{} 0 1", fields.join(" ")),
        5 => format!("{} 1", fields.join(" ")),
        _ => fields.join(" "),
    };
    Board::from_fen(&full, false).map_err(|err| format!("{err} ({fen})"))
}

/// The side that is not to move.
pub fn them(board: &Board) -> Color {
    !board.side_to_move()
}

#[cfg(test)]
mod tests {
    use super::*;

    fn board(fen: &str) -> Board {
        from_fen(fen).unwrap()
    }

    fn play(board: &mut Board, moves: &str) {
        for text in moves.split_whitespace() {
            let mv = from_uci(board, text).unwrap_or_else(|| panic!("{text} is not legal"));
            board.play(mv);
        }
    }

    #[test]
    fn an_en_passant_file_nobody_can_use_does_not_change_the_key() {
        // After 1. e4 no black pawn can capture on e3.
        let mut after_e4 = Board::default();
        play(&mut after_e4, "e2e4");
        let same_without_the_file = board("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1");
        assert_ne!(after_e4.hash(), same_without_the_file.hash());
        assert_eq!(key(&after_e4), key(&same_without_the_file));
    }

    #[test]
    fn an_en_passant_capture_on_offer_changes_the_key() {
        let on_offer = board("rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3");
        let not_on_offer = board("rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq - 0 3");
        assert_ne!(key(&on_offer), key(&not_on_offer));
    }

    #[test]
    fn an_en_passant_capture_that_would_expose_the_king_does_not_count() {
        // The white pawn on e5 is pinned along the fifth rank once d5 is
        // empty, so it cannot take the pawn that just came to d5.
        let pinned = board("8/8/8/K2pP2r/8/8/8/7k w - d6 0 1");
        let without = board("8/8/8/K2pP2r/8/8/8/7k w - - 0 1");
        assert_eq!(key(&pinned), key(&without));
    }

    #[test]
    fn a_position_repeats_when_both_sides_go_out_and_back() {
        let mut game = Board::default();
        let mut earlier = Vec::new();
        for text in "g1f3 g8f6 f3g1 f6g8".split_whitespace() {
            assert!(!repeated(key(&game), &earlier, game.halfmove_clock()));
            earlier.push(key(&game));
            let mv = from_uci(&game, text).unwrap();
            game.play(mv);
        }
        assert!(repeated(key(&game), &earlier, game.halfmove_clock()));
    }

    #[test]
    fn a_position_from_before_a_pawn_move_is_out_of_reach() {
        let keys = [7, 1, 2, 3, 4];
        assert!(repeated(1, &keys, 4));
        assert!(!repeated(1, &keys, 3)); // the counter says a pawn moved since
        assert!(!repeated(2, &keys, 5)); // other side to move
    }

    #[test]
    fn castling_is_written_as_a_two_square_king_move() {
        let both = board("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1");
        for text in ["e1g1", "e1c1"] {
            let mv = from_uci(&both, text).unwrap();
            assert_eq!(both.piece_on(mv.to), Some(Piece::Rook), "the library's own form takes the rook");
            assert_eq!(to_uci(&both, mv), text);
        }
        let black = board("r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1");
        for text in ["e8g8", "e8c8"] {
            assert_eq!(to_uci(&black, from_uci(&black, text).unwrap()), text);
        }
    }

    #[test]
    fn every_legal_move_survives_being_written_and_read_back() {
        for fen in [
            "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
            "rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3",
            "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
            "8/P6k/8/8/8/8/6K1/8 w - - 0 1",
        ] {
            let position = board(fen);
            for mv in legal_moves(&position) {
                assert_eq!(from_uci(&position, &to_uci(&position, mv)), Some(mv), "{fen} {mv}");
            }
        }
    }

    #[test]
    fn illegal_and_malformed_moves_are_refused() {
        let start = Board::default();
        for text in ["e2e5", "e1g1", "e7e5", "zz", "", "e2e4q"] {
            assert_eq!(from_uci(&start, text), None, "{text}");
        }
    }

    #[test]
    fn captures_and_promotions_are_told_from_quiet_moves() {
        let position = board("rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3");
        let kind = |text: &str| is_capture_or_promotion(&position, from_uci(&position, text).unwrap());
        assert!(kind("e5f6"), "en passant");
        assert!(!kind("e5e6"));
        assert!(!kind("g1f3"));
        let promoting = board("1n4k1/P7/8/8/8/8/8/R3K2R w KQ - 0 1");
        let kind = |text: &str| is_capture_or_promotion(&promoting, from_uci(&promoting, text).unwrap());
        assert!(kind("a7a8q"));
        assert!(kind("a7b8n"));
        assert!(!kind("e1g1"), "castling is not a capture, though the library writes it as one");
        assert!(!kind("a1a6"));
    }

    #[test]
    fn a_fen_may_leave_off_its_move_counters() {
        assert_eq!(board("8/P6k/8/8/8/8/6K1/8 w - -"), board("8/P6k/8/8/8/8/6K1/8 w - - 0 1"));
        assert!(from_fen("not a position").is_err());
    }
}
