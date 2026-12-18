use std::io;
use std::sync::{Arc, Mutex};

fn main() {
    ladder_search::uci::run(io::stdin().lock(), Arc::new(Mutex::new(io::stdout())));
}
