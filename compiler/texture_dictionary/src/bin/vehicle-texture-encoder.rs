// SPDX-License-Identifier: GPL-3.0-only
//! Source ZIP build. Accepts images only. No game installation reader.
#[path = "../encoding.rs"]
mod encoding;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    if args.as_slice() == ["--capabilities"] {
        println!("vehicle-forge-helper-v1 texture-encoder-v1");
        return Ok(());
    }
    encoding::run(&args)
}
