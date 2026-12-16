"""READ-ONLY diagnostic: which database does the backend actually use, and where is a user?

Usage (from the repository root, with the same shell/venv you start uvicorn from):

    cd backend
    python -m scripts.db_whoami
    python -m scripts.db_whoami --email test4@gmail.com
    python -m scripts.db_whoami --email test4@gmail.com --scan-server
    python -m scripts.db_whoami --email test4@gmail.com --scan-server --also-port 5432

What it does
------------
1. Shows, for every CAREER_DB_* setting, WHERE its value comes from
   (process environment / backend/.env / built-in default). ``core/db.py`` loads
   ``.env`` with ``override=False``, so a variable already set in the shell or in
   the OS silently wins over ``.env``. That is the most common reason the same
   code starts reading a different database after a "fix".
2. Connects with ``default_transaction_read_only=on`` and prints the
   server-confirmed database, port, and row counts of the key tables.
3. With ``--email`` checks whether that user exists in the effective database.
4. With ``--scan-server`` repeats the check in every other database on the same
   server (and on ``--also-port`` ports) so you can find where the user really is.

Safety
------
* Every connection is opened read-only. Nothing is written.
* Passwords are never printed.
* The protected database ``career_intelligence_main`` is never opened.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.engine import URL, make_url  # noqa: E402

try:  # python-dotenv is optional in core/db.py as well
    from dotenv import dotenv_values
except ImportError:  # pragma: no cover
    dotenv_values = None

from app.core.db import (  # noqa: E402
    PROTECTED_DATABASE,
    DatabaseConfigurationError,
    build_database_url,
)

SETTINGS = (
    "CAREER_DB_URL",
    "CAREER_DB_HOST",
    "CAREER_DB_PORT",
    "CAREER_DB_NAME",
    "CAREER_DB_USER",
    "CAREER_DB_PASSWORD",
)
SECRET = {"CAREER_DB_URL", "CAREER_DB_PASSWORD"}
DEFAULTS = {
    "CAREER_DB_HOST": "localhost",
    "CAREER_DB_PORT": "5433",
    "CAREER_DB_NAME": "career_intelligence",
    "CAREER_DB_USER": "postgres",
}
KEY_TABLES = ("careers", "skills", "career_skills", "users")
READ_ONLY = {"options": "-c default_transaction_read_only=on"}


def _classify(shell_env: dict[str, str], dotenv: dict[str, str | None]) -> list[dict]:
    rows = []
    for name in SETTINGS:
        in_shell = bool(shell_env.get(name, "").strip())
        in_dotenv = bool((dotenv.get(name) or "").strip())
        if in_shell:
            source = "PROCESS ENV" + (" (shadows .env)" if in_dotenv and shell_env[name] != dotenv[name] else "")
        elif in_dotenv:
            source = "backend/.env"
        elif name in DEFAULTS:
            source = "built-in default"
        else:
            source = "not set"
        effective = shell_env.get(name) if in_shell else (dotenv.get(name) if in_dotenv else DEFAULTS.get(name))
        rows.append({"name": name, "source": source, "value": effective,
                     "shell": shell_env.get(name) if in_shell else None,
                     "dotenv": dotenv.get(name) if in_dotenv else None})
    return rows


def _show_value(name: str, value: str | None) -> str:
    if value is None or value == "":
        return "-"
    if name == "CAREER_DB_PASSWORD":
        return "<set>"
    if name == "CAREER_DB_URL":
        try:
            url = make_url(value)
            return f"<set> -> host={url.host} port={url.port} database={url.database}"
        except Exception:
            return "<set, unparsable>"
    return value


def _table_counts(conn) -> dict[str, str]:
    counts = {}
    for table in KEY_TABLES:
        exists = conn.execute(text("SELECT to_regclass(:t) IS NOT NULL"), {"t": f"public.{table}"}).scalar()
        if not exists:
            counts[table] = "missing"
            continue
        counts[table] = str(conn.execute(text(f'SELECT count(*) FROM "{table}"')).scalar())
    return counts


def _email_found(conn, email: str) -> str:
    exists = conn.execute(text("SELECT to_regclass('public.users') IS NOT NULL")).scalar()
    if not exists:
        return "no users table"
    exact = conn.execute(text("SELECT count(*) FROM users WHERE email = :e"), {"e": email}).scalar()
    if exact:
        return "FOUND"
    loose = conn.execute(
        text("SELECT count(*) FROM users WHERE lower(trim(email)) = lower(trim(:e))"), {"e": email}
    ).scalar()
    return "FOUND (case/whitespace differs)" if loose else "not found"


def _inspect(url: URL, email: str | None) -> dict:
    engine = create_engine(url, connect_args=READ_ONLY, pool_pre_ping=True, future=True)
    try:
        with engine.connect() as conn:
            current = conn.execute(text("SELECT current_database()")).scalar()
            port = conn.execute(text("SELECT inet_server_port()")).scalar()
            result = {"database": current, "server_port": port, "counts": _table_counts(conn)}
            if email:
                result["email"] = _email_found(conn, email)
            return result
    finally:
        engine.dispose()


def _print_inspection(label: str, info: dict) -> None:
    print(f"  {label}")
    print(f"    server-confirmed database : {info['database']}  (server port {info['server_port']})")
    print("    rows: " + ", ".join(f"{k}={v}" for k, v in info["counts"].items()))
    if "email" in info:
        print(f"    email lookup               : {info['email']}")


def _scan(base: URL, email: str | None, extra_ports: list[int]) -> None:
    ports = [base.port] + [p for p in extra_ports if p != base.port]
    for port in ports:
        server_url = base.set(port=port, database="postgres")
        print(f"\n  Server {base.host}:{port}")
        try:
            engine = create_engine(server_url, connect_args=READ_ONLY, pool_pre_ping=True, future=True)
            with engine.connect() as conn:
                names = [r[0] for r in conn.execute(text(
                    "SELECT datname FROM pg_database WHERE datallowconn AND NOT datistemplate ORDER BY datname"
                ))]
            engine.dispose()
        except Exception as exc:  # noqa: BLE001 - diagnostic tool, report type only
            print(f"    cannot connect: {type(exc).__name__} (wrong port, server down, or credentials differ)")
            continue
        for name in names:
            if name.casefold() == PROTECTED_DATABASE.casefold():
                print(f"    - {name:<32} skipped (protected, never opened by this tool)")
                continue
            if name == "postgres":
                continue
            try:
                info = _inspect(base.set(port=port, database=name), email)
                line = ", ".join(f"{k}={v}" for k, v in info["counts"].items())
                tail = f" | email: {info['email']}" if "email" in info else ""
                print(f"    - {name:<32} {line}{tail}")
            except Exception as exc:  # noqa: BLE001
                print(f"    - {name:<32} cannot inspect ({type(exc).__name__})")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="db_whoami", description=__doc__.split("\n")[0])
    parser.add_argument("--email", help="Check whether this user email exists.")
    parser.add_argument("--scan-server", action="store_true",
                        help="Also check every other (non-protected) database on the server.")
    parser.add_argument("--also-port", action="append", type=int, default=[], metavar="PORT",
                        help="Additional Postgres port(s) to scan, e.g. 5432. Repeatable.")
    args = parser.parse_args(argv)

    shell_env = {k: os.environ.get(k, "") for k in SETTINGS}  # captured BEFORE .env is loaded
    env_file = BACKEND_ROOT / ".env"
    dotenv = dict(dotenv_values(env_file)) if dotenv_values and env_file.exists() else {}

    print("1) Where each setting comes from")
    print(f"   backend/.env present: {'yes' if env_file.exists() else 'NO'}")
    for row in _classify(shell_env, dotenv):
        print(f"   {row['name']:<20} {row['source']:<28} {_show_value(row['name'], row['value'])}")
        if "shadows" in row["source"]:
            print(f"      .env says: {_show_value(row['name'], row['dotenv'])}  <- ignored, process env wins")

    print("\n2) Effective connection used by the backend")
    try:
        url = make_url(build_database_url())
    except DatabaseConfigurationError as exc:
        print(f"   NOT CONFIGURED / REFUSED: {exc}")
        return 2
    print(f"   host={url.host} port={url.port} database={url.database} user={url.username}")
    try:
        info = _inspect(url, args.email)
    except Exception as exc:  # noqa: BLE001
        print(f"   cannot connect: {type(exc).__name__}")
        return 3
    _print_inspection("result", info)

    if args.scan_server:
        print("\n3) Other databases on the same server(s)")
        _scan(url, args.email, args.also_port)
    elif args.email:
        print("\n   Not found here? re-run with --scan-server [--also-port 5432].")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())