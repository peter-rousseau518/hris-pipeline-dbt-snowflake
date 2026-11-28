"""
Checks every source report against the load contract before it is shipped:
same columns in the same order, values fit their types and lengths, required columns are never empty.
Usage: python tools/check_contract.py [folder]   (default: source_system/reports)
"""
import csv
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from contract import REPORTS  # noqa: E402

folder = Path(sys.argv[1] if len(sys.argv) > 1 else "source_system/reports")
problems = 0


def fits(value, sf_type):
    if sf_type.startswith("VARCHAR"):
        return len(value) <= int(re.search(r"\((\d+)\)", sf_type).group(1))
    if sf_type == "DATE":
        try:
            date.fromisoformat(value)
            return True
        except ValueError:
            return False
    if sf_type.startswith("NUMBER"):
        p, s = map(int, re.search(r"\((\d+),(\d+)\)", sf_type).groups())
        try:
            v = float(value)
        except ValueError:
            return False
        whole = len(str(int(abs(v))))
        return whole <= p - s
    return True


for table, (fname, cols) in REPORTS.items():
    path = folder / f"{fname}.csv"
    with open(path, newline="") as f:
        reader = csv.reader(f)
        header = [h.lower() for h in next(reader)]
        expected = [c[0] for c in cols]
        if header != expected:
            print(f"FAIL {fname}: header {header} != contract {expected}")
            problems += 1
            continue
        n = bad = 0
        for row in reader:
            n += 1
            for value, (name, sf_type, required) in zip(row, cols):
                if value == "":
                    if required:
                        bad += 1
                        if bad <= 3:
                            print(f"  {fname} row {n}: {name} is empty")
                elif not fits(value, sf_type):
                    bad += 1
                    if bad <= 3:
                        print(f"  {fname} row {n}: {name}={value!r} does not fit {sf_type}")
        print(f"{'OK  ' if bad == 0 else 'FAIL'} {fname:22s} {n:>7,} rows, {len(cols):>2} columns, {bad} problems")
        problems += bad
sys.exit(1 if problems else 0)
