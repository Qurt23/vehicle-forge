"""Serialize the known 12 float lanes of one GTA VI bind-matrix record.

The caller supplies 64 bytes allocated by a fragment layout writer. Fourth
lanes belong to that writer. Input must already be in the target basis.
"""
import math
import struct


def write_bind_matrix(record: bytes, columns) -> bytes:
    if len(record) != 64:
        raise ValueError("expected one 64-byte matrix record")
    columns = tuple(tuple(col) for col in columns)
    if len(columns) != 4 or any(len(col) != 3 for col in columns):
        raise ValueError("expected four xyz columns")
    output = bytearray(record)
    for index, col in enumerate(columns):
        if not all(math.isfinite(value) for value in col):
            raise ValueError("matrix must be finite")
        struct.pack_into("<3f", output, index * 16, *col)
    return bytes(output)
