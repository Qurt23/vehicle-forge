// SPDX-License-Identifier: GPL-3.0-only
// Derived from the SixNG contributors' sixng-core, revision
// 7010e8840e202ca7aef1c199a819ac41ac6d9cef (https://github.com/holdmysocks/SixNG).
// Adapted for Vehicle Forge's single-entry, fingerprinted local reader.
//! The game executable of the user's install, read as a file. It is never
//! started, so this works on every platform. Only one game build is
//! supported: the addresses used elsewhere belong to it.
// Parts of this are only used by `gamecipher`, which is Windows x64 only.
#![cfg_attr(not(all(windows, target_arch = "x86_64")), allow(dead_code))]
/// The supported build (PE header time stamp and image size).
pub(crate) const BUILD_STAMP: u32 = 0x6af7_83d4;
pub(crate) const BUILD_IMAGE_SIZE: u32 = 0x0b06_d000;

pub(crate) fn u16le(b: &[u8], o: usize) -> Option<usize> {
    Some(u16::from_le_bytes(b.get(o..o + 2)?.try_into().ok()?) as usize)
}
pub(crate) fn u32le(b: &[u8], o: usize) -> Option<usize> {
    Some(u32::from_le_bytes(b.get(o..o + 4)?.try_into().ok()?) as usize)
}
pub(crate) fn u64le(b: &[u8], o: usize) -> Option<u64> {
    Some(u64::from_le_bytes(b.get(o..o + 8)?.try_into().ok()?))
}

pub(crate) struct Pe<'a> {
    file: &'a [u8],
    opt: usize,
    pub image_base: u64,
    pub image_size: usize,
    pub stamp: u32,
    /// (virtual address, virtual size, file offset, file size)
    pub sections: Vec<(usize, usize, usize, usize)>,
}

impl<'a> Pe<'a> {
    pub fn parse(file: &'a [u8]) -> Option<Pe<'a>> {
        let pe = u32le(file, 0x3c)?;
        if file.get(..2)? != b"MZ" || file.get(pe..pe + 4)? != b"PE\0\0" || u16le(file, pe + 4)? != 0x8664 {
            return None;
        }
        let opt = pe + 24;
        if u16le(file, opt)? != 0x20b {
            return None;
        }
        let table = opt + u16le(file, pe + 20)?;
        let sections = (0..u16le(file, pe + 6)?)
            .map(|i| {
                let o = table + i * 40;
                Some((u32le(file, o + 12)?, u32le(file, o + 8)?, u32le(file, o + 20)?, u32le(file, o + 16)?))
            })
            .collect::<Option<Vec<_>>>()?;
        Some(Pe { file, opt, image_base: u64le(file, opt + 24)?, image_size: u32le(file, opt + 56)?, stamp: u32le(file, pe + 8)? as u32, sections })
    }
    pub fn is_supported_build(&self) -> bool {
        self.stamp == BUILD_STAMP && self.image_size == BUILD_IMAGE_SIZE as usize
    }
    /// File offset of a relative virtual address.
    pub fn off(&self, rva: usize) -> Option<usize> {
        self.sections.iter().find(|s| s.0 <= rva && rva < s.0 + s.3).map(|s| s.2 + rva - s.0)
    }
    pub fn dir(&self, i: usize) -> Option<(usize, usize)> {
        Some((u32le(self.file, self.opt + 112 + i * 8)?, u32le(self.file, self.opt + 116 + i * 8)?))
    }
}
