"""Verify the issued WS-09 files from an extracted package root."""
import hashlib
from pathlib import Path

def verify(root):
    root=Path(root).resolve();names=set()
    for line in (root/"SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip():continue
        expected,name=line.split(maxsplit=1);p=(root/name).resolve()
        if name in names or not p.is_relative_to(root):raise ValueError("Invalid manifest entry "+name)
        with p.open("rb") as f:actual=hashlib.file_digest(f,"sha256").hexdigest()
        if actual!=expected:raise ValueError("Changed file "+name)
        names.add(name)
    if not names:raise ValueError("Empty manifest")
    return len(names)
if __name__=="__main__":print(f"Verified {verify(Path(__file__).parent)} WS-09 payloads.")
