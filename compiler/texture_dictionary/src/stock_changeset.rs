// SPDX-License-Identifier: GPL-3.0-only
use crate::{gamecipher, rpf9toc};
use anyhow::{ensure, Context, Result};
use sha2::{Digest, Sha256};
use std::{
    fs::File,
    io::{Cursor, Read},
    path::Path,
};

pub const TITLE_SHA256: &str =
    "e95020b2fa4a721db3df59fdecf75621730ac559d8835252f6c3b658d5a08993";
const COMMON_SHA256: &str =
    "31dc6aa5394dd8cd3c83b90c9661f37325f22851cc6d5d7150e11041c7618ced";
const XML_SHA256: &str = "419b78c9b4c1429e64c7a98a7303f0ea8d1565303641aa4dff642d84ec9738a3";
const COMMON_SIZE: usize = 6_642_192;

pub fn read(title: &Path) -> Result<Vec<u8>> {
    let common = title.with_file_name("common.rpf");
    let mut archive = Vec::new();
    File::open(&common)
        .with_context(|| format!("Open {}", common.display()))?
        .take(COMMON_SIZE as u64 + 1)
        .read_to_end(&mut archive)?;
    ensure!(
        archive.len() == COMMON_SIZE && format!("{:x}", Sha256::digest(&archive)) == COMMON_SHA256,
        "common.rpf does not match the supported 1.0.2.1 archive fingerprint"
    );
    let mut stream = Cursor::new(archive);
    let mut cipher = gamecipher::open(title)?;
    let toc = rpf9toc::open_toc(cipher.as_mut(), &mut stream, 0)?;
    let entry = toc
        .files()?
        .into_iter()
        .find(|entry| entry.row == 173)
        .context("Missing stock startup changeset")?;
    ensure!(
        entry.offset == 0x12290 && entry.stored == 512 && entry.unpacked == 1590
            && entry.resource.is_none(),
        "Unexpected stock changeset record"
    );
    let (xml, _) = rpf9toc::read_file(cipher.as_mut(), &mut stream, 0, &entry)?;
    ensure!(
        format!("{:x}", Sha256::digest(&xml)) == XML_SHA256,
        "The decoded stock changeset fingerprint does not match 1.0.2.1"
    );
    Ok(xml)
}
