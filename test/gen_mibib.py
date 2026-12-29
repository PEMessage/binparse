#!/usr/bin/env python3
"""Generate test data for ``binparser -s mibib``.

Builds a 256 KiB Qualcomm MIBIB partition-table image with two 128 KiB
copies.  Each copy contains the 16-byte MIBIB header, the primary partition
table at 0x800, the auxiliary table at 0x1000, and the footer header at
0x1800.

Format references (pinned GitHub permalinks):
  https://github.com/1980490718/u-boot-2016/blob/36378babfcaf405e2f848b3cc159a3d3d6be854c/tools/pack.py#L240-L337
  https://github.com/bkerler/edl/blob/fff63bc9599b7d1e9508a273c0eebe8ed6129548/qc_nand_extract.py#L33-L233
"""

import struct
import sys
import zlib

PAGE_SIZE = 0x800
BLOCK_SIZE = 0x20000

HEADER_MAGIC = (0xFE569FAC, 0xCD7F127A)
PART_TABLE_MAGIC = (0x55EE73AA, 0xE35EBDDB)
AUX_TABLE_MAGIC = (0xAA7D1B9A, 0x1F7D48BC)
FOOTER_MAGIC = (0x9D41BEA1, 0xF1DED2EA)

# (name, offset in erase blocks, length in erase blocks)
PARTITIONS = [
    ("0:SBL1", 0, 12),
    ("0:MIBIB", 12, 8),
    ("0:APPSBL", 20, 12),
    ("rootfs", 32, 64),
]


def make_block(age: int) -> bytes:
    block = bytearray(b"\xff" * BLOCK_SIZE)

    # Header at 0x0000.
    struct.pack_into("<4I", block, 0, *HEADER_MAGIC, 4, age)

    # Primary partition table at 0x0800: erase-block units.
    t1 = PAGE_SIZE
    struct.pack_into("<4I", block, t1, *PART_TABLE_MAGIC, 4, len(PARTITIONS))
    for i, (name, start, length) in enumerate(PARTITIONS):
        struct.pack_into(
            "<16sIIBBBB",
            block,
            t1 + 16 + i * 28,
            name.encode("ascii").ljust(16, b"\0"),
            start,
            length,
            0xFF,
            0xFF,
            0,
            0,
        )
    # Unused table slots are zero-filled up to the fixed 32-entry area.
    t1_end = t1 + 16 + len(PARTITIONS) * 28
    block[t1_end : t1 + 0x390] = b"\0" * (t1 + 0x390 - t1_end)

    # Auxiliary table at 0x1000: same layout, alternate units/flags.
    t2 = 2 * PAGE_SIZE
    struct.pack_into("<4I", block, t2, *AUX_TABLE_MAGIC, 4, len(PARTITIONS))
    for i, (name, start, length) in enumerate(PARTITIONS):
        struct.pack_into(
            "<16sIIBBBB",
            block,
            t2 + 16 + i * 28,
            name.encode("ascii").ljust(16, b"\0"),
            start * 0x40,
            length * 0x40,
            0xFF,
            0xFF,
            0,
            0xFF,
        )
    t2_end = t2 + 16 + len(PARTITIONS) * 28
    block[t2_end : t2 + 0x390] = b"\0" * (t2 + 0x390 - t2_end)

    # Footer header at 0x1800 (checksum is synthetic; field layout matters).
    checksum = zlib.crc32(block[:0x1800]) & 0xFFFFFFFF
    struct.pack_into("<4I", block, 3 * PAGE_SIZE, *FOOTER_MAGIC, 1, checksum)
    return bytes(block)


def main() -> None:
    sys.stdout.buffer.write(make_block(0) + make_block(1))


if __name__ == "__main__":
    main()
