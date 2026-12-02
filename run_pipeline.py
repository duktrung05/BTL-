"""Reproduce the course project with the Python interpreter running this file."""

import argparse
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true", help="Download source data again")
    parser.add_argument("--semantic", action="store_true", help="Also download MiniLM and build both vector indexes")
    parser.add_argument("--max-per-category", type=int, default=1000, help="Maximum Vietnamese passages per topic")
    args = parser.parse_args()
    steps = [["-m", "unittest", "discover", "-s", "tests", "-v"]]
    if args.refresh or not (BACKEND / "data/raw/vietnamese-medical-dataset.jsonl").exists():
        steps.append(["scripts/download_vietnamese.py"])
    steps += [
        ["scripts/prepare_vietnamese.py", "data/raw/vietnamese-medical-dataset.jsonl", "--output-dir", "data/processed", "--max-per-category", str(args.max_per_category)],
        ["scripts/audit_dataset.py"],
        ["-m", "ml.train_nb"],
        ["-m", "ml.build_search"],
    ]
    if args.semantic:
        steps.append(["-m", "ml.build_semantic", "--download"])
    steps.append(["scripts/verify_project.py"])
    for number, arguments in enumerate(steps, start=1):
        print(f"\nSTEP {number}/{len(steps)}: {' '.join(arguments)}", flush=True)
        subprocess.run([sys.executable, *arguments], cwd=BACKEND, check=True)
    print("\nDONE. Start the server with Python -m server, then open http://127.0.0.1:8000.")


if __name__ == "__main__":
    main()
