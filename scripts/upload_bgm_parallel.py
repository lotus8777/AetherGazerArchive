#!/usr/bin/env python3
"""Upload missing MP3s from game-dump/bgm_mp3 to server in parallel tar chunks (resumable)."""

from __future__ import annotations

import shutil
import subprocess
import tarfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

REPO_DIR = Path(r"d:\GitHub\AetherGazerArchive")
BGM_DIR = REPO_DIR / "game-dump" / "bgm_mp3"
CHUNKS_DIR = REPO_DIR / "game-dump" / "bgm_chunks"
SSH_EXE = r"C:\Program Files\Git\usr\bin\ssh.exe"
SCP_EXE = r"C:\Program Files\Git\usr\bin\scp.exe"
HOST = "root@203.24.88.28"
PORT = "21602"
REMOTE_DIR = "/var/www/aether-archive/audio/bgm"


def upload_chunk(idx: int, files: list[Path]) -> tuple[int, int]:
    CHUNKS_DIR.mkdir(parents=True, exist_ok=True)
    tar_path = CHUNKS_DIR / f"bgm_chunk_{idx}.tar"
    with tarfile.open(tar_path, "w") as tf:
        for f in files:
            tf.add(f, arcname=f.name)

    remote_tar = f"/tmp/bgm_chunk_{idx}.tar"
    r1 = subprocess.run([SCP_EXE, "-P", PORT, str(tar_path), f"{HOST}:{remote_tar}"], capture_output=True, text=True)
    if r1.returncode != 0:
        raise RuntimeError(f"chunk {idx} scp failed: {r1.stderr}")

    r2 = subprocess.run(
        [SSH_EXE, "-p", PORT, HOST, f"tar -xf {remote_tar} -C {REMOTE_DIR} && rm -f {remote_tar}"],
        capture_output=True,
        text=True,
    )
    if r2.returncode != 0:
        raise RuntimeError(f"chunk {idx} remote extract failed: {r2.stderr}")

    tar_path.unlink(missing_ok=True)
    return idx, len(files)


def main() -> None:
    res = subprocess.run([SSH_EXE, "-p", PORT, HOST, f"ls -1 {REMOTE_DIR}"], capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Failed to list remote dir: {res.stderr}")
    remote_files = set(ln.strip() for ln in res.stdout.splitlines() if ln.strip())

    local_mp3s = sorted(BGM_DIR.glob("*.mp3"))
    missing = [f for f in local_mp3s if f.name not in remote_files]
    print(f"Local MP3s: {len(local_mp3s)}, already on server: {len(remote_files)}, to upload: {len(missing)}")
    if not missing:
        return

    total_mb = sum(f.stat().st_size for f in missing) / (1024 * 1024)
    print(f"Total missing payload: {total_mb:.1f} MB")

    workers = 6
    buckets: list[list[Path]] = [[] for _ in range(workers)]
    for i, f in enumerate(missing):
        buckets[i % workers].append(f)
    buckets = [b for b in buckets if b]

    with ThreadPoolExecutor(max_workers=len(buckets)) as ex:
        futs = [ex.submit(upload_chunk, idx + 1, b) for idx, b in enumerate(buckets)]
        for fut in as_completed(futs):
            idx, cnt = fut.result()
            print(f"  chunk {idx} uploaded & unpacked ({cnt} files)")

    shutil.rmtree(CHUNKS_DIR, ignore_errors=True)
    chk = subprocess.run([SSH_EXE, "-p", PORT, HOST, f"chmod 644 {REMOTE_DIR}/*.mp3 && ls -1 {REMOTE_DIR} | wc -l"], capture_output=True, text=True)
    print("Remote MP3 total after upload:", chk.stdout.strip())


if __name__ == "__main__":
    main()
