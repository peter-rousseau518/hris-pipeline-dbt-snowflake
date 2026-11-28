"""Builds the folder layout for the one-time DEV contract test (Phase 2, Part F).

Usage: python3 tools/make_contract_test_upload.py ~/Desktop/hris-contract-test

Creates <report>/contract-test/<file>.csv for each of the 10 reports. Drag the 10 report folders into
the landing/ folder of s3://hris-landing-dev-pr518 and S3 keeps the same paths.
"""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from contract import REPORTS  # noqa: E402

src = Path("source_system/reports")
out = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else Path("contract-test-upload")
for report, _cols in REPORTS.values():
    target = out / report / "contract-test"
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src / f"{report}.csv", target / f"{report}.csv")
    print(f"{report}/contract-test/{report}.csv")
print(f"\n10 folders ready in {out}")
