"""Create local secrets without printing values or overwriting a file."""

import os
import secrets
from pathlib import Path

root = Path(__file__).resolve().parents[1]
text = (root / ".env.example").read_text()
for name in ("JWT_SECRET_KEY", "POSTGRES_PASSWORD"):
    text = text.replace(f"{name}=\n", f"{name}={secrets.token_hex(32)}\n")
with os.fdopen(
    os.open(root / ".env", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
) as stream:
    stream.write(text)
