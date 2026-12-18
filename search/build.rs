//! Stamps the binary with the commit it was built from. `scripts/build_search.sh`
//! passes the commit in, and a plain `cargo build` gets "unstamped".

fn main() {
    println!("cargo:rerun-if-env-changed=LADDER_COMMIT");
    let commit = std::env::var("LADDER_COMMIT").unwrap_or_else(|_| "unstamped".into());
    println!("cargo:rustc-env=LADDER_COMMIT={commit}");
}
