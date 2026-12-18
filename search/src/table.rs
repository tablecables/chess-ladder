//! The transposition table: results of positions already searched, kept so
//! that a position reached again by another move order is not searched again.

use cozy_chess::{Move, Piece, Square};

use crate::position::MATE_BOUND;

/// What a stored score says about the position's true score at that depth.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Bound {
    /// The score is exact.
    Exact,
    /// The true score is at least this: the search stopped early because the
    /// position was already too good for the side to move.
    Lower,
    /// The true score is at most this: no move reached the score the side to
    /// move already had elsewhere.
    Upper,
}

impl Bound {
    /// What a finished search of a position says about its score. The search
    /// was given the window from `alpha` to `beta` and found `best`.
    pub fn of(best: i32, alpha: i32, beta: i32) -> Bound {
        if best >= beta {
            Bound::Lower // it stopped early, so there may be better still
        } else if best > alpha {
            Bound::Exact
        } else {
            Bound::Upper // no move reached alpha, and moves were cut short on the way
        }
    }
}

/// One stored result, as the search reads it back.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Stored {
    pub depth: u32,
    pub score: i32,
    pub bound: Bound,
    pub best: Option<Move>,
}

impl Stored {
    /// The score to return for a search with the window from `alpha` to
    /// `beta`, if this result settles it. An exact score always does. A bound
    /// does only when it falls outside the window on its own side.
    pub fn answers(&self, alpha: i32, beta: i32) -> Option<i32> {
        let settles = match self.bound {
            Bound::Exact => true,
            Bound::Lower => self.score >= beta,
            Bound::Upper => self.score <= alpha,
        };
        settles.then_some(self.score)
    }
}

#[derive(Clone, Copy, Default)]
struct Slot {
    key: u64,
    score: i16,
    best: u16,
    depth: u8,
    bound: u8, // 0 means the slot is empty
}

const BYTES_PER_SLOT: usize = std::mem::size_of::<Slot>();

pub struct Table {
    slots: Vec<Slot>,
}

impl Table {
    /// A table that takes about `megabytes` of memory. Zero gives a table that
    /// stores nothing.
    pub fn new(megabytes: usize) -> Self {
        Self { slots: vec![Slot::default(); megabytes * 1024 * 1024 / BYTES_PER_SLOT] }
    }

    pub fn clear(&mut self) {
        self.slots.fill(Slot::default());
    }

    fn index(&self, key: u64) -> usize {
        // Spreads the keys evenly over any table size, not only powers of two.
        ((key as u128 * self.slots.len() as u128) >> 64) as usize
    }

    /// The stored result for this position, if there is one. `ply` is how far
    /// the position is below the root, which mate scores are counted from.
    pub fn probe(&self, key: u64, ply: usize) -> Option<Stored> {
        if self.slots.is_empty() {
            return None;
        }
        let slot = self.slots[self.index(key)];
        if slot.bound == 0 || slot.key != key {
            return None;
        }
        Some(Stored {
            depth: slot.depth as u32,
            score: from_stored(slot.score as i32, ply),
            bound: [Bound::Exact, Bound::Lower, Bound::Upper][slot.bound as usize - 1],
            best: unpack(slot.best),
        })
    }

    /// Keep a result. A result for another position in the same slot is
    /// replaced. A result for the same position is replaced unless the old one
    /// was searched deeper and the new one is not exact.
    pub fn store(&mut self, key: u64, ply: usize, depth: u32, score: i32, bound: Bound, best: Option<Move>) {
        if self.slots.is_empty() {
            return;
        }
        let index = self.index(key);
        let old = self.slots[index];
        let same_position = old.bound != 0 && old.key == key;
        if same_position && depth < old.depth as u32 && bound != Bound::Exact {
            return;
        }
        self.slots[index] = Slot {
            key,
            score: to_stored(score, ply) as i16,
            // A result with no best move keeps the move the position had before.
            best: match best {
                Some(mv) => pack(mv),
                None if same_position => old.best,
                None => 0,
            },
            depth: depth.min(u8::MAX as u32) as u8,
            bound: match bound {
                Bound::Exact => 1,
                Bound::Lower => 2,
                Bound::Upper => 3,
            },
        };
    }
}

/// A mate score counts plies from the root. The same position can sit at
/// different distances from the root, so the table holds the distance from the
/// position itself and the two functions below convert.
fn to_stored(score: i32, ply: usize) -> i32 {
    if score > MATE_BOUND {
        score + ply as i32
    } else if score < -MATE_BOUND {
        score - ply as i32
    } else {
        score
    }
}

fn from_stored(score: i32, ply: usize) -> i32 {
    if score > MATE_BOUND {
        score - ply as i32
    } else if score < -MATE_BOUND {
        score + ply as i32
    } else {
        score
    }
}

/// A move in 16 bits. No real move is all zeros, because that would go from a1
/// to a1, so zero stands for "no move".
fn pack(mv: Move) -> u16 {
    let promotion = mv.promotion.map_or(0, |piece| piece as u16 + 1);
    mv.from as u16 | (mv.to as u16) << 6 | promotion << 12
}

fn unpack(bits: u16) -> Option<Move> {
    if bits == 0 {
        return None;
    }
    Some(Move {
        from: Square::index((bits & 63) as usize),
        to: Square::index((bits >> 6 & 63) as usize),
        promotion: match bits >> 12 {
            0 => None,
            piece => Some(Piece::index(piece as usize - 1)),
        },
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::position::MATE;

    fn mv(text: &str) -> Move {
        text.parse().unwrap()
    }

    #[test]
    fn a_result_is_classed_by_where_it_fell_in_the_window() {
        assert_eq!(Bound::of(5, 0, 10), Bound::Exact);
        assert_eq!(Bound::of(10, 0, 10), Bound::Lower);
        assert_eq!(Bound::of(30, 0, 10), Bound::Lower);
        assert_eq!(Bound::of(0, 0, 10), Bound::Upper);
        assert_eq!(Bound::of(-30, 0, 10), Bound::Upper);
    }

    #[test]
    fn a_bound_answers_only_from_its_own_side_of_the_window() {
        let stored = |bound| Stored { depth: 1, score: 20, bound, best: None };
        // Exact: the answer whatever the window.
        assert_eq!(stored(Bound::Exact).answers(0, 10), Some(20));
        assert_eq!(stored(Bound::Exact).answers(15, 25), Some(20));
        // "At least 20" settles a search that only asks whether 10 is reached.
        assert_eq!(stored(Bound::Lower).answers(0, 10), Some(20));
        assert_eq!(stored(Bound::Lower).answers(0, 20), Some(20));
        assert_eq!(stored(Bound::Lower).answers(15, 25), None);
        assert_eq!(stored(Bound::Lower).answers(30, 40), None);
        // "At most 20" settles a search that already has 30 elsewhere.
        assert_eq!(stored(Bound::Upper).answers(30, 40), Some(20));
        assert_eq!(stored(Bound::Upper).answers(20, 40), Some(20));
        assert_eq!(stored(Bound::Upper).answers(15, 25), None);
        assert_eq!(stored(Bound::Upper).answers(0, 10), None);
    }

    #[test]
    fn a_slot_is_sixteen_bytes() {
        assert_eq!(BYTES_PER_SLOT, 16);
        assert_eq!(Table::new(1).slots.len(), 65_536);
    }

    #[test]
    fn a_stored_result_is_read_back() {
        let mut table = Table::new(1);
        table.store(42, 3, 5, -17, Bound::Lower, Some(mv("e2e4")));
        let stored = table.probe(42, 3).unwrap();
        assert_eq!(stored, Stored { depth: 5, score: -17, bound: Bound::Lower, best: Some(mv("e2e4")) });
        assert_eq!(table.probe(43, 3), None);
        table.clear();
        assert_eq!(table.probe(42, 3), None);
    }

    #[test]
    fn moves_keep_their_promotion_piece() {
        for text in ["a7a8q", "a7b8n", "h2h1r", "b2c1b", "h8a1", "b1a1"] {
            assert_eq!(unpack(pack(mv(text))), Some(mv(text)));
        }
        assert_eq!(unpack(0), None);
    }

    #[test]
    fn a_mate_score_is_counted_from_where_it_is_read() {
        let mut table = Table::new(1);
        // A mate 7 plies from the root, seen from a position 3 plies down: it
        // is 4 plies from that position.
        table.store(1, 3, 4, MATE - 7, Bound::Exact, None);
        // Reached again 5 plies down, the same mate is 9 plies from the root.
        assert_eq!(table.probe(1, 5).unwrap().score, MATE - 9);
        table.store(2, 3, 4, -(MATE - 8), Bound::Exact, None);
        assert_eq!(table.probe(2, 1).unwrap().score, -(MATE - 6));
    }

    #[test]
    fn a_deeper_result_survives_a_shallower_bound_for_the_same_position() {
        let mut table = Table::new(1);
        table.store(9, 0, 6, 50, Bound::Exact, Some(mv("e2e4")));
        table.store(9, 0, 2, 10, Bound::Upper, Some(mv("d2d4")));
        assert_eq!(table.probe(9, 0).unwrap().score, 50);
        table.store(9, 0, 2, 10, Bound::Exact, None);
        let stored = table.probe(9, 0).unwrap();
        assert_eq!((stored.depth, stored.score), (2, 10));
        assert_eq!(stored.best, Some(mv("e2e4")), "the old move is kept when the new result has none");
    }

    #[test]
    fn a_table_of_no_size_stores_nothing() {
        let mut table = Table::new(0);
        table.store(1, 0, 1, 1, Bound::Exact, None);
        assert_eq!(table.probe(1, 0), None);
    }
}
