"""Run a private PostgreSQL 17 cluster without Docker or administrator rights.

    python scripts/local_postgres.py start | stop | status

Binaries are the official EDB "binaries" zip, unpacked to ~/.fundlens/pgsql.
The cluster lives in ~/.fundlens/pgdata because initdb on Windows is unreliable
under paths that contain non-ASCII characters. It listens on 127.0.0.1 only.
Docker users can ignore this file and run `docker compose up db`.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from etl.config import settings  # noqa: E402

HOME = Path(os.environ.get("FUNDLENS_HOME", Path.home() / ".fundlens"))
BIN = HOME / "pgsql" / "bin"
DATA = HOME / "pgdata"
LOG = HOME / "postgres.log"


def run(program: str, *args: str, **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run([str(BIN / f"{program}.exe"), *args], text=True, **kwargs)


def is_running() -> bool:
    return run("pg_ctl", "status", "-D", str(DATA), capture_output=True).returncode == 0


def init_cluster() -> None:
    with tempfile.NamedTemporaryFile("w", delete=False, suffix=".tmp") as fh:
        fh.write(settings.postgres_password)
    try:
        run(
            "initdb", "-D", str(DATA), "-U", settings.postgres_user, "-E", "UTF8",
            "--locale=C", "--auth=scram-sha-256", f"--pwfile={fh.name}",
            check=True, stdout=subprocess.DEVNULL,
        )  # fmt: skip
    finally:
        os.unlink(fh.name)
    with (DATA / "postgresql.conf").open("a", encoding="utf-8") as conf:
        conf.write(
            f"\nlisten_addresses = '127.0.0.1'\nport = {settings.postgres_port}\n"
            "shared_buffers = 128MB\ntimezone = 'UTC'\n"
        )


def start() -> None:
    if not (DATA / "PG_VERSION").exists():
        init_cluster()
    if not is_running():
        run("pg_ctl", "start", "-w", "-D", str(DATA), "-l", str(LOG), check=True,
            stdout=subprocess.DEVNULL)  # fmt: skip
    env = {**os.environ, "PGPASSWORD": settings.postgres_password}
    conn = ["-h", "127.0.0.1", "-p", str(settings.postgres_port), "-U", settings.postgres_user]
    for name in (settings.postgres_db, f"{settings.postgres_db}_test"):
        found = run(
            "psql", *conn, "-d", "postgres", "-tAc",
            f"SELECT 1 FROM pg_database WHERE datname = '{name}'",
            env=env, capture_output=True, check=True,
        )  # fmt: skip
        if not found.stdout.strip():
            run("createdb", *conn, name, env=env, check=True)
    print(f"PostgreSQL is running on 127.0.0.1:{settings.postgres_port}")


def main() -> int:
    command = sys.argv[1] if len(sys.argv) > 1 else "status"
    if command == "start":
        start()
    elif command == "stop":
        run("pg_ctl", "stop", "-D", str(DATA), "-m", "fast", check=True)
    elif command == "status":
        print("running" if is_running() else "stopped")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
