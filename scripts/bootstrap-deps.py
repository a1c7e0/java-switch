#!/usr/bin/env python3
"""Acquire OpenJDK 25 and libffi dependencies; no graphics stack or game files."""
import hashlib
import json
import os
import pathlib
import tarfile
import tempfile
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
DEPS = ROOT / ".deps"
LOCK = json.loads((ROOT / "dependencies.lock.json").read_text())


def file_sha256(path):
    hasher = hashlib.sha256()
    with pathlib.Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def fetch_url(url, expected_sha256, dest):
    dest = pathlib.Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and not dest.is_symlink() and file_sha256(dest) == expected_sha256:
        return dest
    fd, tmp_name = tempfile.mkstemp(dir=dest.parent, prefix="." + dest.name + ".tmp.")
    os.close(fd)
    tmp = pathlib.Path(tmp_name)
    try:
        urllib.request.urlretrieve(url, tmp)
        actual = file_sha256(tmp)
        if actual != expected_sha256:
            raise ValueError(
                f"SHA-256 mismatch for {url}: expected {expected_sha256}, got {actual}"
            )
        if dest.is_symlink():
            dest.unlink()
        os.replace(tmp, dest)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    return dest


def fetch(name):
    entry = LOCK[name]
    return fetch_url(entry["url"], entry["sha256"], DEPS / (name + ".archive"))


def main():
    DEPS.mkdir(exist_ok=True)
    if not any((DEPS / "host-jdk25").glob("*/bin/javac")):
        with tarfile.open(fetch("host_jdk25")) as archive:
            archive.extractall(DEPS / "host-jdk25", filter="data")
    print("Pinned OpenJDK 25 dependencies verified")


if __name__ == "__main__":
    main()
