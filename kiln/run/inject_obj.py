#!/usr/bin/env python3
"""Inject a file (e.g. import.obj) into the FORGEFS1 (Incudela FS) partition of an NVMe image."""
import struct, sys, os

FFS_MAGIC = 0x3153464547524F46  # "FORGEFS1"
MASK64 = (1 << 64) - 1

def fnvw(words):
    h = 0xcbf29ce484222325
    for w in words:
        h = ((h ^ w) * 0x100000001b3) & MASK64
    return h

def inject_file(img_path, target_name, src_path):
    payload = open(src_path, "rb").read()
    data = bytearray(open(img_path, "rb").read())
    sig = struct.pack("<Q", FFS_MAGIC)
    sb_off = -1
    pos = 0
    while True:
        j = data.find(sig, pos)
        if j < 0:
            break
        if j % 4096 == 0:
            sb_off = j
            break
        pos = j + 1
    if sb_off < 0:
        raise RuntimeError("4 KiB-aligned FORGEFS1 superblock not found in " + img_path)

    sb = list(struct.unpack("<512Q", data[sb_off : sb_off + 4096]))
    it = list(struct.unpack("<512Q", data[sb_off + 4096 : sb_off + 8192]))
    total_blks = sb[2]
    assert sb[511] == fnvw(sb[:511]), "Superblock checksum mismatch"
    assert sb[6] == fnvw(it), "Inode table checksum mismatch"

    # Find existing slot or free slot, and track used blocks
    used = set([0, 1])
    slot = -1
    free_slot = -1
    for i in range(64):
        raw_name = struct.pack("<5Q", *it[i*8 : i*8 + 5])
        if raw_name[0] == 0:
            if free_slot < 0:
                free_slot = i
            continue
        nm = raw_name.split(b"\x00", 1)[0].decode("ascii", errors="replace")
        sz, st, nb = it[i*8 + 5], it[i*8 + 6], it[i*8 + 7]
        if nm == target_name:
            slot = i
        else:
            for b in range(st, st + nb):
                used.add(b)
    if slot < 0:
        slot = free_slot
    if slot < 0:
        raise RuntimeError("No free inode slots")

    nblk = max(1, (len(payload) + 4095) // 4096)
    # First-fit contiguous extent
    start_blk = -1
    run_len = 0
    for b in range(2, total_blks):
        if b not in used:
            if run_len == 0:
                cand = b
            run_len += 1
            if run_len == nblk:
                start_blk = cand
                break
        else:
            run_len = 0
    if start_blk < 0:
        raise RuntimeError("No contiguous space for " + target_name)

    # Write padded file blocks
    padded = payload + b"\x00" * (nblk * 4096 - len(payload))
    data[sb_off + start_blk * 4096 : sb_off + (start_blk + nblk) * 4096] = padded

    # Update inode entry
    nm_bytes = target_name.encode("ascii")[:39].ljust(40, b"\x00")
    nw = struct.unpack("<5Q", nm_bytes)
    for k in range(5):
        it[slot * 8 + k] = nw[k]
    it[slot * 8 + 5] = len(payload)
    it[slot * 8 + 6] = start_blk
    it[slot * 8 + 7] = nblk

    # Bump generation and recompute checksums
    sb[3] = (sb[3] + 1) & MASK64
    if sb[7 + slot] == 0:
        sb[7 + slot] = 1
    sb[6] = fnvw(it)
    sb[511] = fnvw(sb[:511])

    data[sb_off + 4096 : sb_off + 8192] = struct.pack("<512Q", *it)
    data[sb_off : sb_off + 4096] = struct.pack("<512Q", *sb)
    open(img_path, "wb").write(data)
    print(f"INJECTED {target_name}: {len(payload)} bytes ({nblk} blks at blk {start_blk}, slot {slot}) into {img_path}")

if __name__ == "__main__":
    inject_file(sys.argv[1], sys.argv[2], sys.argv[3])
