"""
Download Loghub 2k-line structured samples (about 1.7 MB in total) into data/external/loghub/.

Loghub (https://github.com/logpai/loghub) is "freely available for research or academic
work", with attribution. It is NOT open-source licensed, and its logs are not sanitized.
The files are therefore downloaded locally and git-ignored, never committed. See
data/README.md.

Standard library only. Usage:
    python scripts/fetch_loghub.py [System ...]
"""

from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

# Pinned to a specific commit so results are reproducible even if Loghub changes.
LOGHUB_COMMIT = "dd61d0952749ee7963bde24220d1be5ede023033"
BASE = f"https://raw.githubusercontent.com/logpai/loghub/{LOGHUB_COMMIT}"
SYSTEMS = ["Linux", "OpenSSH", "Apache", "Zookeeper", "HDFS"]
DEST = Path(__file__).resolve().parent.parent / "data" / "external" / "loghub"
MAX_BYTES = 2_000_000  # refuse anything unexpectedly large for a "2k" sample


def fetch(system: str) -> Path:
    name = f"{system}_2k.log_structured.csv"
    out = DEST / name
    if out.exists():
        print(f"exists   {out.relative_to(DEST.parent.parent.parent)}")
        return out
    url = f"{BASE}/{system}/{name}"
    with urllib.request.urlopen(url, timeout=30) as resp:
        data = resp.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise RuntimeError(f"{url} is larger than {MAX_BYTES} bytes; refusing")
    DEST.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    print(f"fetched  {out.relative_to(DEST.parent.parent.parent)}  ({len(data):,} bytes)")
    return out


def main(argv: list[str]) -> int:
    print("Loghub datasets: research/academic use, cite https://github.com/logpai/loghub")
    for system in argv or SYSTEMS:
        fetch(system)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
