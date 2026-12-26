# Windows x64 texture encoder

The Windows image encoder in this directory is [vehicle-texture-encoder.exe](windows-x64/vehicle-texture-encoder.exe).
It converts images only. It contains no VISE runtime, game resources, local permissions or protected game reader.
Vehicle Forge code is distributed under [GPL-3.0-only](../../LICENSE), without warranty.

## Reproduce the reviewed build

The [complete Rust source](../texture_dictionary/src/bin/vehicle-texture-encoder.rs), [shared implementation](../texture_dictionary/src/encoding.rs), [manifest](../texture_dictionary/Cargo.toml), [lockfile](../texture_dictionary/Cargo.lock) and [build script](../../tools/build_texture_encoder.py) travel together.
The source revision below identifies the build inputs by content, including every file under src, the manifest and lockfile, using [the versioned fingerprint](../../tools/encoder_release.py). Keep source line endings at LF.

- Target `x86_64-pc-windows-msvc`, Rust 1.100.0 (0ef1bc386059596dada8fb65b50425aab2ea637a), Cargo 1.100.0 (3acc79c0c).
- Source revision `322847238032ac3d30b43efeeb95f792c3e79398ce99a6e424d8d3be02635945`
- 1,390,592 bytes, SHA-256 `f9fcaa13195e50a9e0722256927f7535608a5e0baabd805f38f9966b157a2450`

From the repository root in an x64 MSVC developer shell with the Windows SDK, Python 3.12+ and the pinned Rust toolchain on PATH, use a fresh output folder.

```powershell
cargo fetch --locked --manifest-path compiler/texture_dictionary/Cargo.toml --target x86_64-pc-windows-msvc
$env:CARGO_NET_OFFLINE = "true"
python tools/build_texture_encoder.py "$env:TEMP/forge-encoder-build"
```

The release recipe uses Rust's [static CRT option](https://doc.rust-lang.org/reference/linkage.html#static-and-dynamic-c-runtimes) to avoid a dependency on a separately installed Visual C++ runtime for this executable. Use `dumpbin /dependents` to check for unexpected DLLs. Before distributing, review the [Microsoft toolchain redistribution terms](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files?view=msvc-170) for the applicable edition.

Compare the printed size and hash with the reviewed values. Three clean builds on the same toolchain matched. A different linker, toolchain or source can change the bytes. Review changes independently before updating any pin. The build script cannot change the approved binary or its pins.

## Dependency sources

[License and copyright texts](LICENSES.txt) include the Rust MIT notice and the dependency set resolved for Windows, including build tools. See also [the corresponding Rust library and its notices](https://github.com/rust-lang/rust/tree/0ef1bc386059596dada8fb65b50425aab2ea637a/library) and [the local library copyright index](RUST-LIBRARY.txt).

The local index reproduces the notice document from the [Rust 1.100.0 Windows x64 compiler archive](https://static.rust-lang.org/dist/rustc-1.100.0-x86_64-pc-windows-msvc.tar.xz) as inert text, with trailing whitespace normalized. The original `share/doc/rust/COPYRIGHT-library.html` has SHA-256 `626556344c12679d7cab2c1aa2ce80de01937b62c2c88c62f0650a469be18799`. No compiler download is needed for normal use.
Use `cargo vendor --locked --versioned-dirs --manifest-path compiler/texture_dictionary/Cargo.toml` to obtain local copies. Archive checksums and the OpenRage revision are pinned in Cargo.lock. Source access must be maintained while distributing the binary. The Windows target resolves 59 registry packages and two Git packages. The lockfile also covers other targets. Check the target graph using `cargo metadata --locked --format-version 1 --filter-platform x86_64-pc-windows-msvc --manifest-path compiler/texture_dictionary/Cargo.toml`. Before changing the encoder or documentation, review the actual dependency sources, their notices and third-party runtime terms. The archive checker verifies the reviewed notice files and cannot determine redistribution rights.

- [adler2 2.0.1](https://static.crates.io/crates/adler2/adler2-2.0.1.crate)
- [anyhow 1.0.104](https://static.crates.io/crates/anyhow/anyhow-1.0.104.crate)
- [autocfg 1.5.1](https://static.crates.io/crates/autocfg/autocfg-1.5.1.crate)
- [bcdec_rs 0.2.1](https://static.crates.io/crates/bcdec_rs/bcdec_rs-0.2.1.crate)
- [bitflags 2.13.2](https://static.crates.io/crates/bitflags/bitflags-2.13.2.crate)
- [block-buffer 0.10.4](https://static.crates.io/crates/block-buffer/block-buffer-0.10.4.crate)
- [bumpalo 3.20.4](https://static.crates.io/crates/bumpalo/bumpalo-3.20.4.crate)
- [bytemuck 1.25.2](https://static.crates.io/crates/bytemuck/bytemuck-1.25.2.crate)
- [bytemuck_derive 1.12.1](https://static.crates.io/crates/bytemuck_derive/bytemuck_derive-1.12.1.crate)
- [byteorder-lite 0.1.0](https://static.crates.io/crates/byteorder-lite/byteorder-lite-0.1.0.crate)
- [cfg-if 1.0.5](https://static.crates.io/crates/cfg-if/cfg-if-1.0.5.crate)
- [cpufeatures 0.2.17](https://static.crates.io/crates/cpufeatures/cpufeatures-0.2.17.crate)
- [crc32fast 1.5.6](https://static.crates.io/crates/crc32fast/crc32fast-1.5.6.crate)
- [crypto-common 0.1.7](https://static.crates.io/crates/crypto-common/crypto-common-0.1.7.crate)
- [digest 0.10.7](https://static.crates.io/crates/digest/digest-0.10.7.crate)
- [fdeflate 0.3.7](https://static.crates.io/crates/fdeflate/fdeflate-0.3.7.crate)
- [flate2 1.1.11](https://static.crates.io/crates/flate2/flate2-1.1.11.crate)
- [generic-array 0.14.7](https://static.crates.io/crates/generic-array/generic-array-0.14.7.crate)
- [image 0.25.10](https://static.crates.io/crates/image/image-0.25.10.crate)
- [itoa 1.0.19](https://static.crates.io/crates/itoa/itoa-1.0.19.crate)
- [libm 0.2.16](https://static.crates.io/crates/libm/libm-0.2.16.crate)
- [log 0.4.35](https://static.crates.io/crates/log/log-0.4.35.crate)
- [memchr 2.8.4](https://static.crates.io/crates/memchr/memchr-2.8.4.crate)
- [miniz_oxide 0.8.9](https://static.crates.io/crates/miniz_oxide/miniz_oxide-0.8.9.crate)
- [miniz_oxide 0.9.1](https://static.crates.io/crates/miniz_oxide/miniz_oxide-0.9.1.crate)
- [moxcms 0.8.1](https://static.crates.io/crates/moxcms/moxcms-0.8.1.crate)
- [num-traits 0.2.19](https://static.crates.io/crates/num-traits/num-traits-0.2.19.crate)
- [once_cell 1.21.4](https://static.crates.io/crates/once_cell/once_cell-1.21.4.crate)
- [or-io 0.2.0](https://github.com/ragetools/openrage/tree/5f5c0d5dd4e38c6938434a289377b9694ededafc)
- [or-io-macros 0.2.0](https://github.com/ragetools/openrage/tree/5f5c0d5dd4e38c6938434a289377b9694ededafc)
- [paste 1.0.15](https://static.crates.io/crates/paste/paste-1.0.15.crate)
- [pin-project-lite 0.2.19](https://static.crates.io/crates/pin-project-lite/pin-project-lite-0.2.19.crate)
- [png 0.18.1](https://static.crates.io/crates/png/png-0.18.1.crate)
- [proc-macro2 1.0.107](https://static.crates.io/crates/proc-macro2/proc-macro2-1.0.107.crate)
- [pxfm 0.1.30](https://static.crates.io/crates/pxfm/pxfm-0.1.30.crate)
- [quote 1.0.47](https://static.crates.io/crates/quote/quote-1.0.47.crate)
- [ruzstd 0.8.3](https://static.crates.io/crates/ruzstd/ruzstd-0.8.3.crate)
- [serde 1.0.230](https://static.crates.io/crates/serde/serde-1.0.230.crate)
- [serde_core 1.0.230](https://static.crates.io/crates/serde_core/serde_core-1.0.230.crate)
- [serde_derive 1.0.230](https://static.crates.io/crates/serde_derive/serde_derive-1.0.230.crate)
- [serde_json 1.0.157](https://static.crates.io/crates/serde_json/serde_json-1.0.157.crate)
- [sha2 0.10.9](https://static.crates.io/crates/sha2/sha2-0.10.9.crate)
- [simd-adler32 0.3.10](https://static.crates.io/crates/simd-adler32/simd-adler32-0.3.10.crate)
- [syn 2.0.119](https://static.crates.io/crates/syn/syn-2.0.119.crate)
- [syn 3.0.10](https://static.crates.io/crates/syn/syn-3.0.10.crate)
- [texpresso 2.0.2](https://static.crates.io/crates/texpresso/texpresso-2.0.2.crate)
- [texture2ddecoder 0.1.2](https://static.crates.io/crates/texture2ddecoder/texture2ddecoder-0.1.2.crate)
- [thiserror 2.0.21](https://static.crates.io/crates/thiserror/thiserror-2.0.21.crate)
- [thiserror-impl 2.0.21](https://static.crates.io/crates/thiserror-impl/thiserror-impl-2.0.21.crate)
- [tracing 0.1.44](https://static.crates.io/crates/tracing/tracing-0.1.44.crate)
- [tracing-attributes 0.1.31](https://static.crates.io/crates/tracing-attributes/tracing-attributes-0.1.31.crate)
- [tracing-core 0.1.36](https://static.crates.io/crates/tracing-core/tracing-core-0.1.36.crate)
- [twox-hash 2.1.5](https://static.crates.io/crates/twox-hash/twox-hash-2.1.5.crate)
- [typenum 1.20.1](https://static.crates.io/crates/typenum/typenum-1.20.1.crate)
- [unicode-ident 1.0.27](https://static.crates.io/crates/unicode-ident/unicode-ident-1.0.27.crate)
- [version_check 0.9.5](https://static.crates.io/crates/version_check/version_check-0.9.5.crate)
- [zlib-rs 0.6.9](https://static.crates.io/crates/zlib-rs/zlib-rs-0.6.9.crate)
- [zmij 1.0.23](https://static.crates.io/crates/zmij/zmij-1.0.23.crate)
- [zopfli 0.8.4](https://static.crates.io/crates/zopfli/zopfli-0.8.4.crate)
- [zune-core 0.5.4](https://static.crates.io/crates/zune-core/zune-core-0.5.4.crate)
- [zune-jpeg 0.5.15](https://static.crates.io/crates/zune-jpeg/zune-jpeg-0.5.15.crate)
