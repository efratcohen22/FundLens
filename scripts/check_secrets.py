"""Look for secrets in every version of every file Git has ever stored.

    python scripts/check_secrets.py

Searches for the real values in .env, and for the shapes of common keys.
Prints file names only, never the value. CI also runs gitleaks.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHAPES = re.compile(
    rb"sk-ant-[\w-]{20,}|ghp_\w{30,}|github_pat_\w{30,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
)


def git(*args: str, data: bytes | None = None) -> bytes:
    return subprocess.run(["git", *args], cwd=ROOT, input=data, capture_output=True, check=True).stdout


def env_secrets() -> list[bytes]:
    path = ROOT / ".env"
    lines = path.read_text("utf-8").splitlines() if path.exists() else []
    pairs = [line.split("=", 1) for line in lines if "=" in line and not line.startswith("#")]
    return [
        value.strip().encode()
        for key, value in pairs
        if re.search("PASSWORD|KEY|TOKEN", key) and len(value.strip()) >= 8 and value.strip() != "change-me"
    ]


def main() -> int:
    secrets = env_secrets()
    listing = git("rev-list", "--objects", "--all").decode("utf-8").splitlines()
    found, checked = set(), 0
    for line in listing:
        object_id, _, name = line.partition(" ")
        if not name or git("cat-file", "-t", object_id).strip() != b"blob":
            continue
        content = git("cat-file", "blob", object_id)
        checked += 1
        if SHAPES.search(content) or any(secret in content for secret in secrets):
            found.add(name)
        if Path(name).name == ".env":
            found.add(name)
    print(f"{checked} stored file versions checked against {len(secrets)} local secrets and 5 key formats")
    for name in sorted(found):
        print(f"SECRET in history: {name}")
    return int(bool(found))


if __name__ == "__main__":
    sys.exit(main())
