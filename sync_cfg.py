#!/usr/bin/env python3
"""Mirror upstream plaintext HTTP config files into cfg/ so the iOS bundle can fetch them over HTTPS."""

from __future__ import annotations

import hashlib
import urllib.request
from pathlib import Path

BASE = "http://ossduo.baicanuc.cn/ossfiles/1768320816"
FALLBACK_BASE = "http://ossone.baicanuc.cn/ossfiles/1768320816"
FILES = ("api.txt", "ioswex.txt", "guangya.txt", "aibaidu001.txt", "quarknew.txt")
CFG_DIR = Path(__file__).resolve().parent / "cfg"
TIMEOUT = 20


def fetch(url: str) -> bytes | None:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            data = resp.read()
    except Exception as exc:
        print(f"  miss {url}: {exc}")
        return None
    if not data or len(data) > 2 * 1024 * 1024:
        return None
    lowered = data[:512].lower()
    if b"<html" in lowered or b"<!doctype" in lowered:
        return None
    return data


def main() -> None:
    CFG_DIR.mkdir(exist_ok=True)
    changed = False
    for name in FILES:
        data = fetch(f"{BASE}/{name}") or fetch(f"{FALLBACK_BASE}/{name}")
        if data is None:
            print(f"{name}: keep existing")
            continue
        dest = CFG_DIR / name
        old = dest.read_bytes() if dest.exists() else None
        if old == data:
            print(f"{name}: unchanged ({len(data)} B, {hashlib.md5(data).hexdigest()})")
            continue
        dest.write_bytes(data)
        changed = True
        print(f"{name}: updated ({len(data)} B, {hashlib.md5(data).hexdigest()})")
    print("changed:", changed)


if __name__ == "__main__":
    main()
