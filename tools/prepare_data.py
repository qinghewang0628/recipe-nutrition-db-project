"""Verify the five supplied course CSVs and rebuild the eleven application tables."""
import argparse
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="directory containing the five original CSVs")
    source = parser.parse_args().source.resolve()
    project = Path(__file__).resolve().parents[1] / "part_a"
    raw = project / "data" / "raw"
    verified = []
    for line in (raw / "MANIFEST.sha256").read_text(encoding="utf-8-sig").splitlines():
        digest, name = line.split()
        candidate = source / name
        if not candidate.is_file() or hashlib.sha256(candidate.read_bytes()).hexdigest() != digest:
            raise SystemExit(f"Missing or mismatched course CSV: {name}")
        verified.append(candidate)
    for file in verified:
        target = raw / file.name
        if file != target.resolve():
            shutil.copyfile(file, target)
    for target in ("mappings", "clean-data"):
        subprocess.run([sys.executable, "make.py", target], cwd=project, check=True)
    print("Prepared the x1 application data in part_a/data/clean.")


if __name__ == "__main__":
    main()
