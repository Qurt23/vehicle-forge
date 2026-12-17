# SPDX-License-Identifier: GPL-3.0-only
# Clear TOC and single-chunk decoding adapted from the SixNG contributors'
# crates/sixng-core/src/rpf9toc.rs, revision 7010e8840e202ca7aef1c199a819ac41ac6d9cef.
# https://github.com/holdmysocks/SixNG
"""Read the build 1.0.2.1 stock changeset from an authorized clear common.rpf."""
import struct
import zlib

from reference_data import changeset_from_bytes

ENTRY = 0x33F70DFAF2C50989
CRYPTO = 0x286030A358A789FB
ROW = 173
STOCK_SIZE = 1590


class ProtectedArchive(ValueError):
    """The archive requires a provider with authorized decoded access."""


def align(value, boundary):
    return (value + boundary - 1) & -boundary


def stock_entry(stream):
    header = stream.read(0x40)
    if len(header) != 0x40 or header[:4] != b"9FPR":
        raise ValueError("Invalid common.rpf header")
    if header[0x2E]:
        raise ProtectedArchive("The common.rpf table of contents is protected")
    end, index_end = struct.unpack_from("<II", header, 4)
    sections, section_bytes, ncol, direct, rows = struct.unpack_from("<HIHHI", header, 0x1A)
    width = header[0x2C]
    columns_at = align(0x40 + align(sections * 8, 16) + section_bytes, 16)
    rows_at = columns_at + ncol * 24
    if not (0x40 <= rows_at <= index_end <= end <= 16 * 1024 * 1024
            and 1 <= width <= 4 and ROW < rows):
        raise ValueError("Unsupported common.rpf table layout")
    toc = header + stream.read(end - len(header))
    if len(toc) != end:
        raise ValueError("Truncated common.rpf table")
    if any(struct.unpack_from("<H", toc, 0x40 + 8 * n)[0] == 1 for n in range(sections)):
        raise ProtectedArchive("The common.rpf table has a protected section")
    columns = [struct.unpack_from("<QIIHH", toc, columns_at + 24 * n) for n in range(ncol)]
    if direct != sum(col[4] == 1 for col in columns) or any(col[4] not in (0, 1) for col in columns):
        raise ValueError("Unsupported common.rpf column flags")
    indexed = [i for i, col in enumerate(columns) if col[4] == 0]
    table = align(rows_at + rows * width * len(indexed), 8)
    if table > index_end:
        raise ValueError("Truncated common.rpf row index")

    def cell(kind, expected_size):
        matches = [i for i, col in enumerate(columns) if col[0] == kind]
        if not matches:
            return None
        if len(matches) != 1:
            raise ValueError("Duplicate common.rpf column")
        i = matches[0]
        _, count, offset, size, flags = columns[i]
        if size != expected_size:
            raise ValueError("Unsupported common.rpf cell size")
        element = ROW
        start, limit = index_end, end
        if not flags:
            pos = rows_at + (ROW * len(indexed) + indexed.index(i)) * width
            element = int.from_bytes(toc[pos:pos + width], "little")
            if element == (1 << (8 * width)) - 1:
                return None
            start, limit = table + offset, index_end
        pos = start + element * size
        if element >= count or pos + size > limit:
            raise ValueError("Common.rpf cell is outside its table")
        return toc[pos:pos + size]

    if cell(CRYPTO, 64) is not None:
        raise ProtectedArchive("The stock startup changeset is protected")
    entry = cell(ENTRY, 24)
    if entry is None:
        raise ValueError("Stock startup changeset row is missing")
    packed, size, unpacked = struct.unpack("<QQQ", entry)
    offset, flags, stored = (packed & ((1 << 40) - 1)) * 16, packed >> 40, size * 16
    if offset < end or unpacked != STOCK_SIZE or not 16 <= stored <= align(STOCK_SIZE + 64, 16):
        raise ValueError("Unexpected stock changeset extent")
    stream.seek(offset)
    data = stream.read(stored)
    if len(data) != stored:
        raise ValueError("Truncated stock changeset")
    # This stock file is smaller than one SixNG file chunk.
    if flags & 0x100 or data.startswith(b"\x78\xda"):
        decoder = zlib.decompressobj(-15 if flags & 0x100 else 15)
        out = decoder.decompress(data, STOCK_SIZE + 1)
        if len(out) != STOCK_SIZE or not decoder.eof or len(decoder.unused_data) >= 16:
            raise ValueError("Invalid stock changeset compression")
        data = out
    else:
        if stored != align(STOCK_SIZE, 16):
            raise ValueError("Unexpected uncompressed stock changeset size")
        data = data[:STOCK_SIZE]
    return changeset_from_bytes(data)
