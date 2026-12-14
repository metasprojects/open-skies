"""Pack a finished map into a .nomapz for NOCustomMaps 1.4 or later: the same map cut into 1 MiB chunks, each
compressed with Brotli, so the download is about half the size of the .nomap and loads as fast.

Format version 1, little-endian (NOCustomMaps Core/NomapzFormat.cs, MIT), 88 bytes and then the index:
    0  "NOMZ"   4  version 1 (u16)   6  codec 1 = Brotli (u8)   7  flags 0 (u8)   8  chunk size (i32)
    12 bundle length (i64): the uncompressed UnityFS bundle   20 chunk count (i32)
    24 identity (32): SHA-256 of the LZ4HC .nomap of the same build
    56 payload hash (32): SHA-256 of the uncompressed bundle
    88 index: per chunk its offset in the file (i64) and compressed length (i32); then the chunks, each a whole
       Brotli stream, nothing after the last.
The identity is what names the map in the game (cm.<mapId>.<first 8 hex>), so the .nomapz and the .nomap of one
build register under the same name and every mission made for one works with the other.

Usage (the build runs it as its own process, so the worker processes can start):
    python nomapz.py pack <uncompressed bundle> <.nomap> <out .nomapz>
    python nomapz.py check <file.nomapz> [<.nomap>]
"""
import hashlib
import os
import struct
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import brotli

MAGIC, FIXED, ENTRY = b"NOMZ", 88, 12
CHUNK = 1 << 20
QUALITY = 9          # Brotli 9: within a few % of 11 on map bundles, several times faster
BATCH = 16           # chunks per worker task


def sha256_file(path, buf=8 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(buf)
            if not b:
                return h.hexdigest()
            h.update(b)


def _compress(job):
    path, first, n, quality = job
    out = []
    with open(path, "rb") as f:
        f.seek(first * CHUNK)
        for _ in range(n):
            b = f.read(CHUNK)
            if not b:
                break
            out.append(brotli.compress(b, quality=quality, lgwin=22))
    return out


def pack(raw, nomap, dst, quality=QUALITY, workers=None, say=print):
    t0 = time.time()
    length = os.path.getsize(raw)
    count = (length + CHUNK - 1) // CHUNK
    say(f"Hashing the map file ({os.path.getsize(nomap) / 2**20:,.0f} MB)...")
    identity = sha256_file(nomap)
    payload = sha256_file(raw)
    workers = workers or max(1, min(6, (os.cpu_count() or 2) - 1))
    jobs = [(str(raw), s, min(BATCH, count - s), quality) for s in range(0, count, BATCH)]
    tmp = str(dst) + ".part"
    lengths = []
    with open(tmp, "wb") as out:
        out.write(b"\0" * (FIXED + ENTRY * count))
        with ProcessPoolExecutor(workers) as ex:
            for i, chunks in enumerate(ex.map(_compress, jobs)):
                for c in chunks:
                    out.write(c)
                    lengths.append(len(c))
                if i % 8 == 0 or i == len(jobs) - 1:
                    say(f"Packing the download: {100 * (i + 1) // len(jobs)}% "
                        f"({sum(lengths) / 2**20:,.0f} MB from {len(lengths) * CHUNK / 2**20:,.0f} MB)")
        if len(lengths) != count:
            raise RuntimeError(f"packed {len(lengths)} chunks, expected {count}")
        head = bytearray(FIXED)
        head[0:4] = MAGIC
        struct.pack_into("<HBBiqi", head, 4, 1, 1, 0, CHUNK, length, count)
        head[24:56] = bytes.fromhex(identity)
        head[56:88] = bytes.fromhex(payload)
        index = bytearray(ENTRY * count)
        at = FIXED + ENTRY * count
        for i, n in enumerate(lengths):
            struct.pack_into("<qi", index, i * ENTRY, at, n)
            at += n
        out.seek(0)
        out.write(head)
        out.write(index)
    os.replace(tmp, dst)
    size = os.path.getsize(dst)
    say(f"Packed: {size / 2**20:,.0f} MB from {os.path.getsize(nomap) / 2**20:,.0f} MB "
        f"({100 * size / os.path.getsize(nomap):.0f}% of the .nomap) in {time.time() - t0:.0f} s")
    return {"identity": identity, "payload": payload, "chunks": count, "bytes": size}


def _recompress(job):
    path, entries, quality, lgwin = job
    out = []
    with open(path, "rb") as f:
        for off, n in entries:
            f.seek(off)
            out.append(brotli.compress(brotli.decompress(f.read(n)), quality=quality, lgwin=lgwin))
    return out


def repack(src, dst, quality=11, lgwin=24, workers=None, say=print):
    """The same map, recompressed harder: every chunk of an existing .nomapz decoded and compressed again (Brotli 11,
    a 16 MB window). Identity and payload hash are unchanged, so the game sees the same map."""
    t0 = time.time()
    h = read_header(src)
    workers = workers or max(1, min(6, (os.cpu_count() or 2) - 1))
    idx = h["index"]
    jobs = [(str(src), idx[s:s + BATCH], quality, lgwin) for s in range(0, len(idx), BATCH)]
    tmp = str(dst) + ".part"
    lengths = []
    with open(tmp, "wb") as out:
        out.write(b"\0" * (FIXED + ENTRY * h["count"]))
        with ProcessPoolExecutor(workers) as ex:
            for i, chunks in enumerate(ex.map(_recompress, jobs)):
                for c in chunks:
                    out.write(c)
                    lengths.append(len(c))
                if i % 8 == 0 or i == len(jobs) - 1:
                    say(f"Repacking: {100 * (i + 1) // len(jobs)}% ({sum(lengths) / 2**20:,.0f} MB so far)")
        head = bytearray(FIXED)
        head[0:4] = MAGIC
        struct.pack_into("<HBBiqi", head, 4, 1, 1, 0, h["chunk"], h["length"], h["count"])
        head[24:56] = bytes.fromhex(h["identity"])
        head[56:88] = bytes.fromhex(h["payload"])
        index = bytearray(ENTRY * h["count"])
        at = FIXED + ENTRY * h["count"]
        for i, n in enumerate(lengths):
            struct.pack_into("<qi", index, i * ENTRY, at, n)
            at += n
        out.seek(0)
        out.write(head)
        out.write(index)
    os.replace(tmp, dst)
    say(f"Repacked: {os.path.getsize(dst) / 2**20:,.0f} MB from {os.path.getsize(src) / 2**20:,.0f} MB in {time.time() - t0:.0f} s")


def read_header(path):
    with open(path, "rb") as f:
        head = f.read(FIXED)
        if head[:4] != MAGIC:
            raise ValueError("not a .nomapz (no NOMZ)")
        version, codec, flags, chunk, length, count = struct.unpack_from("<HBBiqi", head, 4)
        idx = f.read(ENTRY * count)
    entries = [struct.unpack_from("<qi", idx, i * ENTRY) for i in range(count)]
    return {"version": version, "codec": codec, "flags": flags, "chunk": chunk, "length": length, "count": count,
            "identity": head[24:56].hex(), "payload": head[56:88].hex(), "index": entries}


def check(path, nomap=None):
    """The loader's own checks (NomapzHeader.Read), plus a decode of the first, middle and last chunk."""
    h = read_header(path)
    errs = []
    if (h["version"], h["codec"], h["flags"]) != (1, 1, 0):
        errs.append(f"version/codec/flags {h['version']}/{h['codec']}/{h['flags']}, want 1/1/0")
    if h["count"] != (h["length"] + h["chunk"] - 1) // h["chunk"]:
        errs.append("chunk count does not match the bundle length")
    at = FIXED + ENTRY * h["count"]
    for i, (off, n) in enumerate(h["index"]):
        if off != at or n <= 0:
            errs.append(f"chunk {i} at {off} ({n} B), expected at {at}")
            break
        at = off + n
    if os.path.getsize(path) != at:
        errs.append(f"file is {os.path.getsize(path)} B, chunks end at {at}")
    with open(path, "rb") as f:
        for i in sorted({0, h["count"] // 2, h["count"] - 1}):
            off, n = h["index"][i]
            f.seek(off)
            want = min(h["chunk"], h["length"] - i * h["chunk"])
            got = len(brotli.decompress(f.read(n)))
            if got != want:
                errs.append(f"chunk {i} decodes to {got} B, expected {want}")
    if nomap and sha256_file(nomap) != h["identity"]:
        errs.append("identity is not the SHA-256 of the given .nomap")
    return h, errs


if __name__ == "__main__":
    if len(sys.argv) >= 5 and sys.argv[1] == "pack":
        pack(sys.argv[2], sys.argv[3], sys.argv[4], say=lambda s: print(s, flush=True))
    elif len(sys.argv) >= 4 and sys.argv[1] == "repack":
        repack(sys.argv[2], sys.argv[3], quality=int(sys.argv[4]) if len(sys.argv) > 4 else 11,
               lgwin=int(sys.argv[5]) if len(sys.argv) > 5 else 24, say=lambda m: print(m, flush=True))
    elif len(sys.argv) >= 3 and sys.argv[1] == "check":
        hdr, problems = check(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
        print(f"nomapz v{hdr['version']}, {hdr['count']} chunks, bundle {hdr['length']:,} B, identity {hdr['identity'][:8]}")
        print("OK" if not problems else "PROBLEMS: " + "; ".join(problems))
        sys.exit(1 if problems else 0)
    else:
        sys.exit(__doc__)
