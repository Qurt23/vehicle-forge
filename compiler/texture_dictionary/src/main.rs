// SPDX-License-Identifier: GPL-3.0-only
use std::{env, error::Error, path::Path};

mod encoding;
mod gamecipher;
mod gameexe;
mod rpf9toc;
mod stock_changeset;

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = env::args().skip(1).collect();
    if args.as_slice() == ["--capabilities"] {
        #[cfg(all(windows, target_arch = "x86_64"))]
        let protected_reader = std::arch::is_x86_feature_detected!("avx2");
        #[cfg(not(all(windows, target_arch = "x86_64")))]
        let protected_reader = false;
        println!("vehicle-forge-helper-v1 stock-reader-v1 avx2={}", u8::from(protected_reader));
        return Ok(());
    }
    if let [command, title] = args.as_slice() {
        if command == "--read-stock-changeset" {
            use std::io::Write;
            std::io::stdout().lock().write_all(&stock_changeset::read(Path::new(title))?)?;
            return Ok(());
        }
    }
    encoding::run(&args)
}
