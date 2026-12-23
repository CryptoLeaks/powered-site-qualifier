"""Restore the pinned upstream reference runtime without downloading at runtime."""
from hashlib import sha256
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "vendor/agentic-runtime-6d14439.tar.gz"
DEST = ROOT / "app/agentic_site"
EXPECTED = "59f8c2bea226f76e9644ede129655ca9fbaea49d50fb7a8b394a2beb8a8cc513"

if sha256(ARCHIVE.read_bytes()).hexdigest() != EXPECTED:
    raise SystemExit("Agentic runtime archive checksum mismatch")
with tarfile.open(ARCHIVE, "r:gz") as tar:
    for member in tar.getmembers():
        if not member.name.startswith("runtime/") and member.name != "runtime":
            raise SystemExit("Unexpected member in reference runtime archive")
        if member.issym() or member.islnk() or not (member.isfile() or member.isdir()):
            raise SystemExit("Unsafe member in reference runtime archive")
    tar.extractall(DEST, filter="data")
print("Pinned agentic runtime restored.")
