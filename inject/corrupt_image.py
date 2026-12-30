#!/usr/bin/env python3
"""Corrupt-image injection (plan section 3.2): seeded damage to a COPY of
P1's flash_image.bin. The original is never touched.

Cases: bitflip (XOR one byte at a given offset), header (zero the image
header magic region), crc-zero (zero the image CRC32 field at header+12,
per flash_layout.h). Every run writes a manifest: case, offset, seed,
original byte -> the injection is reproducible or it did not happen.
"""
import argparse, hashlib, json, random
from pathlib import Path

SLOT_A_BASE = 0x08020000
FLASH_BASE = 0x08000000
HEADER_LEN = 32
# Contract v0.4 (P1 M2): the vector table moved from slot+32 to
# slot+128 (Cortex-M vector tables need >=128B VTOR alignment; the old
# placement was silently re-based by hardware). Bytes [32,128) are now
# zero padding (still CRC-covered). A body bitflip must aim at >=128.
IMAGE_VECTOR_OFFSET = 128  # flash_layout.h
IMAGE_CRC_OFFSET = 12  # flash_layout.h: image_crc32 at header+12, over pad+body


def corrupt(src: Path, dst: Path, case: str, seed: int) -> dict:
    data = bytearray(src.read_bytes())
    rng = random.Random(seed)
    slot_off = SLOT_A_BASE - FLASH_BASE
    if case == "bitflip":
        off = slot_off + IMAGE_VECTOR_OFFSET + rng.randrange(0, 512)
        before = data[off]
        data[off] ^= 0xFF
        detail = {"offset": off, "before": before, "after": data[off]}
    elif case == "header":
        off = slot_off
        before = bytes(data[off:off + 4]).hex()
        data[off:off + 4] = b"\x00" * 4
        detail = {"offset": off, "before_hex": before, "after_hex": "00000000"}
    elif case == "crc-zero":
        off = slot_off + IMAGE_CRC_OFFSET
        before = bytes(data[off:off + 4]).hex()
        data[off:off + 4] = b"\x00" * 4
        detail = {"offset": off, "before_hex": before, "after_hex": "00000000"}
    else:
        raise ValueError(case)
    dst.write_bytes(data)
    return {"case": case, "seed": seed, "target": "slot A image",
            "sha256_src": hashlib.sha256(src.read_bytes()).hexdigest(),
            "sha256_dst": hashlib.sha256(bytes(data)).hexdigest(), **detail}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("dst")
    ap.add_argument("--case", default="bitflip", choices=["bitflip", "header", "crc-zero"])
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    m = corrupt(Path(a.src), Path(a.dst), a.case, a.seed)
    print(json.dumps(m, indent=2))
