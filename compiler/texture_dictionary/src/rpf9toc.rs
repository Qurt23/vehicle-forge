// SPDX-License-Identifier: GPL-3.0-only
// Derived from the SixNG contributors' sixng-core, revision
// 7010e8840e202ca7aef1c199a819ac41ac6d9cef (https://github.com/holdmysocks/SixNG).
// Adapted for Vehicle Forge's single-entry, fingerprinted local reader.
#![allow(dead_code)]
//! RPF9 table of contents.
//!
//! The table is a small column store behind the 0x40-byte header. It is read
//! through an [`ArchiveCipher`] ([`crate::gamecipher`]).
//!
//! ```text
//! 0x00 header, plain (see rpf9.rs): 0x04 toc_end, 0x08 idx_end, 0x1a u16 nsec,
//!      0x1c u32 bsz, 0x20 u16 ncol, 0x22 u16 n22, 0x24 u32 rows, 0x2c u8 w,
//!      0x2e u8 crypto selector, 0x30 u32 tail
//! A = 0x40            section table: nsec x { u16 id, u16, u32 offset from B }
//! B = A + r16(nsec*8) block of bsz bytes holding the sections
//!                     [A, B) and [B, B+bsz-tail): block cipher, built-in key
//!                     picked by the selector, one chained run.
//!                     Section 1 = { u32 key id, u16 type, 16-byte IV at +6 }:
//!                     with that key, [B+bsz-tail, B+bsz) and then
//!                     [B+bsz, idx_end), chained (IV reset for types 3..5).
//! C = r16(B + bsz)    column table: ncol x { u64 name hash, u32 count,
//!                     u32 offset, u16 element size, u16 flags }
//! D = C + ncol*24     row index: for each row, one w-byte element index per
//!                     flag-0 column, in column order; all ones = no value
//! T = align8(D + ..)  column data; a flag-0 column's elements start at
//!                     T + offset. A flag-1 column has one element per row,
//!                     starting at idx_end.
//! ```
//!
//! Columns read so far:
//! * `33f70dfaf2c50989` file entry, 24 bytes: u64 q (low 40 bits = offset / 16,
//!   the rest flags), u64 stored size / 16, u64 unpacked size.
//! * `ba180afb232d1b4b` resource entry, 20 bytes: u64 q (low 32 bits = size
//!   of the unpacked first part, with flags in the low 4 bits; the high half
//!   is not read), u32 stored size / 16, u32 offset / 16, u32 resource type.
//!   Most inner archives use this instead of the file entry.
//! * `286030a358a789fb` crypto record, 64 bytes: u32 key id, u16 type (0x11 =
//!   stream cipher), IV at +6, five u64 at +0x18: first, on, off, tail, ?.
//! * `73bcb72dce74f11f` file id, 8 bytes: the name id of the file, the first
//!   half of MurmurHash3 x64 128 (seed 0) of its lower-case name
//!   (`meta7a::asset_id`). Checked on groom files, whose names have no
//!   extension (`<placeholder>_base`, `<placeholder>_base_lod1`).
//!
//! An encrypted file is one cipher stream over its stored bytes (the keystream
//! position is the offset in the data), but only some spans are encrypted:
//! `[0, first+on)`, then `on` bytes after every `off` bytes, and the last
//! `tail` bytes. `off` = 0 means everything. A resource starts with 16 zero
//! bytes; its data, the keystream and the spans all start after them.
//!
//! Stored data is a row of chunks, each on a 16-byte boundary: a zlib stream
//! (64 KiB of data in a file; more in a resource), or 64 KiB as they are when
//! they did not compress. Entry flag 0x100 means one raw deflate stream
//! instead. A resource may hold a second part after the first; that part is
//! not read here.
use anyhow::{anyhow, ensure, Context, Result};
use serde::Serialize;
use std::io::{Read, Seek, SeekFrom};

pub const COL_ENTRY: u64 = 0x33f7_0dfa_f2c5_0989;
pub const COL_CRYPTO: u64 = 0x2860_30a3_58a7_89fb;
pub const COL_RESOURCE: u64 = 0xba18_0afb_232d_1b4b;
/// A resource's data starts after this many zero bytes.
pub const RESOURCE_PREFIX: usize = 16;
/// Entry flag: the stored bytes are one raw deflate stream.
pub const FLAG_RAW_DEFLATE: u32 = 0x100;
const CHUNK: usize = 0x10000;
/// Larger than any table seen (the biggest is a few MiB); guards bad headers.
const MAX_TOC: u32 = 1 << 28;

/// The decryption an archive needs. Contexts are opaque handles owned by the
/// cipher.
pub trait ArchiveCipher {
    /// Block-cipher context for the built-in key the header selector names.
    fn header_key(&mut self, selector: u8) -> Result<usize>;
    /// Block-cipher context for a key id and IV from a descriptor.
    fn block_key(&mut self, key_id: u32, iv: &[u8; 16]) -> Result<usize>;
    /// Restart the chain of a block-cipher context.
    fn block_reset(&mut self, ctx: usize, iv: &[u8; 16]) -> Result<()>;
    /// Decrypt whole 16-byte blocks in place, continuing the context's chain.
    /// A trailing partial block is left alone.
    fn block_decrypt(&mut self, ctx: usize, buf: &mut [u8]) -> Result<()>;
    /// Decrypt `buf` in place as one stream from position 0.
    fn stream_decrypt(&mut self, key_id: u32, iv: &[u8; 16], buf: &mut [u8]) -> Result<()>;
}

#[derive(Debug, Clone, Serialize)]
pub struct Column {
    #[serde(serialize_with = "hex64")]
    pub hash: u64,
    pub count: u32,
    pub offset: u32,
    pub elem_size: u16,
    pub flags: u16,
}

fn hex64<S: serde::Serializer>(v: &u64, s: S) -> std::result::Result<S::Ok, S::Error> {
    s.serialize_str(&format!("{v:016x}"))
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CryptoRecord {
    pub key_id: u32,
    pub kind: u16,
    pub iv: [u8; 16],
    /// first, on, off, tail, and one value not understood yet.
    pub pattern: [u64; 5],
}

#[derive(Debug, Clone)]
pub struct FileEntry {
    pub row: u32,
    /// Offset from the start of the archive.
    pub offset: u64,
    pub flags: u32,
    pub stored: u64,
    pub unpacked: u64,
    pub crypto: Option<CryptoRecord>,
    /// Set for a resource entry: (q, resource type). `flags` is 0 then and
    /// `unpacked` is the size of the first part.
    pub resource: Option<(u64, u32)>,
}

impl FileEntry {
    /// Where the data starts in the stored bytes.
    pub fn data_start(&self) -> usize {
        if self.resource.is_some() { RESOURCE_PREFIX } else { 0 }
    }
}

/// A decrypted table of contents.
pub struct Toc {
    /// Header and table, decrypted, `toc_end` bytes.
    pub raw: Vec<u8>,
    pub selector: u8,
    pub rows: u32,
    pub index_width: u8,
    pub columns: Vec<Column>,
    /// Section id -> offset in `raw`.
    pub sections: Vec<(u16, usize)>,
    indexed: Vec<usize>,
    d: usize,
    t: usize,
    idx_end: usize,
}

fn r16(x: usize) -> usize {
    (x + 15) & !15
}
fn u16le(b: &[u8], o: usize) -> u16 {
    u16::from_le_bytes([b[o], b[o + 1]])
}
fn u32le(b: &[u8], o: usize) -> u32 {
    u32::from_le_bytes(b[o..o + 4].try_into().unwrap())
}
fn u64le(b: &[u8], o: usize) -> u64 {
    u64::from_le_bytes(b[o..o + 8].try_into().unwrap())
}
fn span(b: &mut [u8], from: usize, to: usize) -> Result<&mut [u8]> {
    b.get_mut(from..to).ok_or_else(|| anyhow!("table of contents: span {from:#x}..{to:#x} is outside the table"))
}

/// Read and decrypt the table of contents of the archive that starts at `base`
/// (0 for a file on disk, the entry offset for a nested archive).
pub fn open_toc<R: Read + Seek>(cipher: &mut dyn ArchiveCipher, f: &mut R, base: u64) -> Result<Toc> {
    let mut h = vec![0u8; 0x40];
    f.seek(SeekFrom::Start(base))?;
    f.read_exact(&mut h)?;
    ensure!(&h[..4] == b"9FPR", "not an RPF9 archive at {base:#x}");
    let toc_end = u32le(&h, 4);
    let idx_end = u32le(&h, 8) as usize;
    ensure!((0x40..=MAX_TOC).contains(&toc_end), "table of contents size {toc_end:#x} is not plausible");
    h.resize(toc_end as usize, 0);
    f.read_exact(&mut h[0x40..]).context("table of contents is cut short")?;
    let nsec = u16le(&h, 0x1a) as usize;
    let bsz = u32le(&h, 0x1c) as usize;
    let tail = u32le(&h, 0x30) as usize;
    let selector = h[0x2e];
    let a = 0x40;
    let b = a + r16(nsec * 8);
    ensure!(tail <= bsz && b + bsz <= h.len() && idx_end <= h.len(), "table of contents header does not add up");
    if selector != 0 {
        let mode = (selector & 1) + 1;
        ensure!(mode == 2, "header crypto mode {mode} is not supported");
        let ctx = cipher.header_key(selector >> 1)?;
        cipher.block_decrypt(ctx, span(&mut h, a, b)?)?;
        cipher.block_decrypt(ctx, span(&mut h, b, b + bsz - tail)?)?;
    }
    let mut sections = Vec::with_capacity(nsec);
    for i in 0..nsec {
        let o = a + i * 8;
        sections.push((u16le(&h, o), b + u32le(&h, o + 4) as usize));
    }
    if let Some(&(_, d)) = sections.iter().find(|s| s.0 == 1) {
        ensure!(d + 22 <= h.len(), "key descriptor is outside the table");
        let key_id = u32le(&h, d);
        let kind = u16le(&h, d + 4);
        let iv: [u8; 16] = h[d + 6..d + 22].try_into().unwrap();
        let ctx = cipher.block_key(key_id, &iv)?;
        let s0 = b + bsz - tail;
        if tail != 0 {
            cipher.block_decrypt(ctx, span(&mut h, s0, s0 + tail)?)?;
            if (3..=5).contains(&kind) {
                cipher.block_reset(ctx, &iv)?;
            }
        }
        cipher.block_decrypt(ctx, span(&mut h, b + bsz, idx_end)?)?;
    }
    Toc::parse(h, sections)
}

impl Toc {
    fn parse(raw: Vec<u8>, sections: Vec<(u16, usize)>) -> Result<Toc> {
        let h = &raw;
        let nsec = u16le(h, 0x1a) as usize;
        let bsz = u32le(h, 0x1c) as usize;
        let ncol = u16le(h, 0x20) as usize;
        let n22 = u16le(h, 0x22) as usize;
        let rows = u32le(h, 0x24);
        let w = h[0x2c];
        let idx_end = u32le(h, 8) as usize;
        let c = r16(0x40 + r16(nsec * 8) + bsz);
        let d = c + ncol * 24;
        ensure!(d <= h.len(), "column table is outside the table of contents");
        let columns: Vec<Column> = (0..ncol)
            .map(|i| {
                let o = c + i * 24;
                Column { hash: u64le(h, o), count: u32le(h, o + 8), offset: u32le(h, o + 12), elem_size: u16le(h, o + 16), flags: u16le(h, o + 18) }
            })
            .collect();
        let indexed: Vec<usize> = (0..ncol).filter(|&i| columns[i].flags == 0).collect();
        ensure!(ncol == 0 || (1..=4).contains(&w), "row index width {w} is not supported");
        ensure!(
            indexed.len() + n22 == ncol,
            "column flags do not match the header ({} indexed of {ncol}, header says {n22} direct): wrong key or unknown layout",
            indexed.len()
        );
        let t = (d + indexed.len() * rows as usize * w as usize + 7) & !7;
        ensure!(t <= h.len(), "row index is outside the table of contents");
        Ok(Toc { selector: h[0x2e], rows, index_width: w, columns, sections, indexed, d, t, idx_end, raw })
    }

    pub fn column(&self, hash: u64) -> Option<usize> {
        self.columns.iter().position(|c| c.hash == hash)
    }

    /// Element index of `row` in column `col`; None when the row has no value.
    pub fn index(&self, col: usize, row: u32) -> Option<u32> {
        if row >= self.rows {
            return None;
        }
        if self.columns.get(col)?.flags != 0 {
            return Some(row);
        }
        let j = self.indexed.iter().position(|&c| c == col)?;
        let w = self.index_width as usize;
        let o = self.d + (row as usize * self.indexed.len() + j) * w;
        let mut v = 0u32;
        for (k, &x) in self.raw.get(o..o + w)?.iter().enumerate() {
            v |= (x as u32) << (8 * k);
        }
        let none = if w == 4 { u32::MAX } else { (1u32 << (8 * w)) - 1 };
        (v != none).then_some(v)
    }

    /// The bytes of element `i` of column `col`.
    pub fn cell(&self, col: usize, i: u32) -> Option<&[u8]> {
        let c = self.columns.get(col)?;
        let sz = c.elem_size as usize;
        let base = if c.flags != 0 { self.idx_end } else { self.t + c.offset as usize };
        let o = base + i as usize * sz;
        self.raw.get(o..o + sz)
    }

    /// Every row that has a file entry or a resource entry.
    pub fn files(&self) -> Result<Vec<FileEntry>> {
        let ce = self.column(COL_ENTRY);
        let cr = self.column(COL_RESOURCE);
        ensure!(ce.is_some() || cr.is_some(), "this archive has no entry column of a known kind");
        if let Some(c) = ce {
            ensure!(self.columns[c].elem_size == 24, "file entry size {} is not 24", self.columns[c].elem_size);
        }
        if let Some(c) = cr {
            ensure!(self.columns[c].elem_size == 20, "resource entry size {} is not 20", self.columns[c].elem_size);
        }
        let cc = self.column(COL_CRYPTO).filter(|&c| self.columns[c].elem_size == 64);
        let mut out = Vec::new();
        for row in 0..self.rows {
            let file = ce.and_then(|c| self.index(c, row).map(|i| (c, i)));
            let res = cr.and_then(|c| self.index(c, row).map(|i| (c, i)));
            let Some((col, i)) = file.or(res) else { continue };
            let e = self.cell(col, i).ok_or_else(|| anyhow!("row {row}: entry {i} is outside the table"))?;
            let q = u64le(e, 0);
            let crypto = match cc.and_then(|c| self.index(c, row).map(|i| (c, i))) {
                None => None,
                Some((c, i)) => {
                    let d = self.cell(c, i).ok_or_else(|| anyhow!("row {row}: crypto record {i} is outside the table"))?;
                    let mut pattern = [0u64; 5];
                    for (k, p) in pattern.iter_mut().enumerate() {
                        *p = u64le(d, 0x18 + k * 8);
                    }
                    Some(CryptoRecord { key_id: u32le(d, 0), kind: u16le(d, 4), iv: d[6..22].try_into().unwrap(), pattern })
                }
            };
            out.push(if file.is_some() {
                FileEntry {
                    row,
                    offset: (q & 0xff_ffff_ffff) << 4,
                    flags: (q >> 40) as u32,
                    stored: u64le(e, 8).checked_mul(16).ok_or_else(|| anyhow!("row {row}: stored size overflows"))?,
                    unpacked: u64le(e, 16),
                    crypto,
                    resource: None,
                }
            } else {
                FileEntry {
                    row,
                    offset: (u32le(e, 12) as u64) << 4,
                    flags: 0,
                    stored: (u32le(e, 8) as u64) << 4,
                    unpacked: q & 0xffff_fff0,
                    crypto,
                    resource: Some((q, u32le(e, 16))),
                }
            });
        }
        Ok(out)
    }
}

pub fn encrypted_spans(size: u64, pattern: &[u64; 5]) -> Vec<(u64, u64)> {
    let (first, on, off, tail) = (pattern[0], pattern[1], pattern[2], pattern[3]);
    if off == 0 || on == 0 {
        return vec![(0, size)];
    }
    let head = first.saturating_add(on);
    let mut out = vec![(0, head.min(size))];
    let mut p = head.saturating_add(off);
    while p < size {
        out.push((p, on.min(size - p)));
        p = p.saturating_add(on).saturating_add(off);
    }
    if tail != 0 {
        // The last `tail` bytes, merged into whatever they overlap.
        let from = size.saturating_sub(tail);
        while out.last().is_some_and(|s| s.0 >= from) {
            out.pop();
        }
        match out.last_mut() {
            Some(s) if s.0 + s.1 >= from => s.1 = size - s.0,
            _ => out.push((from, size - from)),
        }
    }
    out
}

/// How the stored bytes of a file were checked.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum Check {
    /// Compressed: every stream ended cleanly, the size matches and all stored
    /// bytes were used.
    Inflated,
    /// Not compressed, so there is no checksum to test the bytes against.
    Stored,
}

fn inflate_one(buf: &[u8], zlib: bool, limit: usize) -> Option<(Vec<u8>, usize)> {
    let mut d = flate2::Decompress::new(zlib);
    let mut out = Vec::with_capacity(limit.min(CHUNK).max(64));
    loop {
        let used = d.total_in() as usize;
        match d.decompress_vec(&buf[used..], &mut out, flate2::FlushDecompress::Finish) {
            Ok(flate2::Status::StreamEnd) => return Some((out, d.total_in() as usize)),
            Ok(_) => {
                if out.len() > limit {
                    return None;
                }
                if out.len() == out.capacity() {
                    out.reserve(out.len().max(CHUNK));
                } else if d.total_in() as usize == used && used == buf.len() {
                    return None; // input ran out before the stream ended
                }
            }
            Err(_) => return None,
        }
    }
}

/// Unpack the stored bytes of a file (after decryption) to `unpacked` bytes.
pub fn unpack(stored: &[u8], unpacked: u64, flags: u32) -> Result<(Vec<u8>, Check)> {
    unpack_from(stored, 0, unpacked, flags)
}

/// [`unpack`] for data that starts at `start` in `stored`.
pub fn unpack_from(stored: &[u8], start: usize, unpacked: u64, flags: u32) -> Result<(Vec<u8>, Check)> {
    ensure!(start <= stored.len(), "stored bytes are shorter than the {start}-byte prefix");
    let want = usize::try_from(unpacked)?;
    if flags & FLAG_RAW_DEFLATE != 0 {
        let (data, used) = inflate_one(stored, false, want).ok_or_else(|| anyhow!("the deflate stream is damaged"))?;
        ensure!(data.len() == want, "unpacked to {} bytes, the table says {want}", data.len());
        ensure!(stored.len() - used < 16, "{} stored bytes were left over", stored.len() - used);
        return Ok((data, Check::Inflated));
    }
    let mut out: Vec<u8> = Vec::with_capacity(want.min(1 << 28));
    let (mut p, mut raw, mut chunks) = (start, 0usize, 0usize);
    while p < stored.len() && out.len() < want {
        let left = want - out.len();
        chunks += 1;
        let z = if stored[p..].starts_with(&[0x78, 0xda]) { inflate_one(&stored[p..], true, left) } else { None };
        match z {
            Some((data, used)) => {
                out.extend_from_slice(&data);
                p = r16(p + used);
            }
            None => {
                let n = left.min(CHUNK);
                let part = stored.get(p..p + n).ok_or_else(|| anyhow!("stored bytes end inside a chunk at {p:#x}"))?;
                out.extend_from_slice(part);
                p = r16(p + n);
                raw += 1;
            }
        }
    }
    ensure!(out.len() == want, "unpacked to {} bytes, the table says {want}", out.len());
    ensure!(
        p == stored.len(),
        "used {p:#x} of {:#x} stored bytes{}",
        stored.len(),
        if start != 0 { " (a resource with a second part, which is not read yet)" } else { "" }
    );
    Ok((out, if raw == chunks { Check::Stored } else { Check::Inflated }))
}

/// Decrypt the encrypted spans of a file's stored bytes in place. `start` is
/// where the data begins ([`FileEntry::data_start`]).
pub fn decrypt_stored(cipher: &mut dyn ArchiveCipher, stored: &mut [u8], start: usize, rec: &CryptoRecord) -> Result<()> {
    ensure!(rec.kind == 0x11, "crypto record type {:#x} is not supported", rec.kind);
    let Some(stored) = stored.get_mut(start..) else { return Ok(()) };
    let spans = encrypted_spans(stored.len() as u64, &rec.pattern);
    if spans.len() == 1 && spans[0] == (0, stored.len() as u64) {
        return cipher.stream_decrypt(rec.key_id, &rec.iv, stored);
    }
    // The keystream runs over the whole file, so decrypt a copy up to the end
    // of the last span and keep only the spans.
    let end = spans.last().map(|s| (s.0 + s.1) as usize).unwrap_or(0);
    let mut full = stored[..end].to_vec();
    cipher.stream_decrypt(rec.key_id, &rec.iv, &mut full)?;
    for (o, n) in spans {
        let (o, n) = (o as usize, n as usize);
        stored[o..o + n].copy_from_slice(&full[o..o + n]);
    }
    Ok(())
}

/// Read one file of the archive at `base`, decrypted and unpacked.
pub fn read_file<R: Read + Seek>(cipher: &mut dyn ArchiveCipher, f: &mut R, base: u64, e: &FileEntry) -> Result<(Vec<u8>, Check)> {
    ensure!(e.stored <= 1 << 32, "stored size {:#x} is not plausible", e.stored);
    let mut stored = vec![0u8; e.stored as usize];
    f.seek(SeekFrom::Start(base + e.offset))?;
    f.read_exact(&mut stored).context("file data is cut short")?;
    if let Some(rec) = &e.crypto {
        decrypt_stored(cipher, &mut stored, e.data_start(), rec)?;
    }
    unpack_from(&stored, e.data_start(), e.unpacked, e.flags)
}
