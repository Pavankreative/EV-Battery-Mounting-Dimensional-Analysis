"""Replay the archived digital study in an isolated disposable directory."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "archive/WS14_Reproducibility.zip"
DIGEST = "2f9fbb25ff5c5201b5ae9454a4511b6638eaac9c1ac6423cf8de28b0d1cd6bc4"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="Rebuild CAD and numerical exports")
    parser.add_argument("--receipt", type=Path, help="Optional new receipt path")
    args = parser.parse_args()
    if sha256(PACKAGE.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Wrong archive bytes")
    with tempfile.TemporaryDirectory(prefix="ev_") as directory:
        target = Path(directory).resolve()
        with ZipFile(PACKAGE) as archive:
            names = archive.namelist()
            if len(names) != 224 or len(set(names)) != 224 or archive.testzip():
                raise ValueError("Unexpected archive index or CRC")
            for name in names:
                if not name.startswith("WS14/") or not (target / name).resolve().is_relative_to(target):
                    raise ValueError("Unexpected extraction path")
            archive.extractall(target)
        print("PASS | WS-14 archive SHA-256, 224 entries and CRC", flush=True)
        receipt = args.receipt.resolve() if args.receipt else target / "check.json"
        command = [sys.executable, "-B", "-X", "utf8", "verify_ws14.py", "--receipt", str(receipt)]
        if args.full:
            command.append("--full")
        subprocess.run(command, cwd=target / "WS14", check=True)


if __name__ == "__main__":
    main()
