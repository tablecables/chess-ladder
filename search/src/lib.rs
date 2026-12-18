//! The chess ladder's search: one alpha-beta search, a choice of evaluators,
//! and a UCI front end.
//!
//! - `eval`       the evaluators, which score a position with no search
//! - `reference`  the plain search that the real one is tested against, and
//!                the rules both follow
//! - `search`     the search that plays
//! - `table`      the transposition table
//! - `position`   what both searches need from a position
//! - `uci`        the text protocol

pub mod eval;
pub mod position;
pub mod reference;
pub mod search;
pub mod table;
pub mod uci;
