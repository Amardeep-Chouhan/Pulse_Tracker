"""Run manually from the project root with the API stopped."""
from pathlib import Path
import re
import secrets
import tempfile
import os

def rotate(path: Path) -> None:
    if path.is_symlink() or not path.is_file():
        raise SystemExit("Expected a regular local .env file")
    data = path.read_bytes()
    key = rb"(?im)^[ \t]*(?:export[ \t]+)?PULSETRACK_JWT_SECRET[ \t]*=[^\r\n]*"
    if len(re.findall(key, data)) != 1:
        raise SystemExit("Expected exactly one PULSETRACK_JWT_SECRET line")
    changed = re.sub(key, b"PULSETRACK_JWT_SECRET=" + secrets.token_urlsafe(64).encode(), data)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".env.", delete=False) as tmp:
        temp = Path(tmp.name)
        tmp.write(changed)
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)

if __name__ == "__main__":
    rotate(Path(".env"))
    print("Local JWT secret replaced. Restart the API.")
