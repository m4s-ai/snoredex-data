#!/usr/bin/env python3
"""Check against the real programs that the count stores totals and neither IP address nor browser (#1762).

    python apps/visitor_stats/test_stack.py --goatcounter path/to/goatcounter --caddy path/to/caddy
"""
from argparse import ArgumentParser
from contextlib import closing
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import json
import os
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ORIGIN = "https://www.snoredex.app"
BROWSER = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) ReaderBrowser/77.7"
BOT = "Mozilla/5.0 (compatible; ExampleBot/88.8)"
ADDRESS = "203.0.113.77"
SITE = """insert into sites (code, cname, settings, user_defaults, created_at, first_hit_at)
    values ('stats', 'stats.example.org', '{}', '{}', datetime(), datetime())"""
SECRETS = ("ReaderBrowser", "ExampleBot", ADDRESS, "accept-secret")


def free_port() -> int:
    with closing(socket.socket()) as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def wait_for(port: int) -> None:
    for _ in range(100):
        with closing(socket.socket()) as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.1)
    raise SystemExit(f"nothing listens on port {port}")


def wait_for_totals(database: Path) -> None:
    """GoatCounter writes every ten seconds. Its sessions exist only after that, so stop it no earlier."""
    for _ in range(150):
        if totals(database):
            return
        time.sleep(0.1)


def count(port: int, query: str, agent: str = BROWSER, method: str = "POST", origin: str = ORIGIN, path: str = "/count") -> int:
    headers = {"User-Agent": agent, "Origin": origin, "X-Forwarded-For": ADDRESS, "X-Real-IP": ADDRESS,
               "CF-Connecting-IP": ADDRESS, "Forwarded": f"for={ADDRESS}", "Accept-Language": "accept-secret",
               "Referer": f"{ORIGIN}/?q=accept-secret"}
    request = Request(f"http://127.0.0.1:{port}{path}?{query}", data=b"" if method == "POST" else None,
                      headers=headers, method=method)
    try:
        with urlopen(request, timeout=5) as answer:
            return answer.status
    except HTTPError as error:
        return error.code


def stop(process) -> None:
    process.send_signal(signal.SIGINT)
    process.wait(20)


def totals(database: Path) -> dict:
    with closing(sqlite3.connect(database)) as db:
        return dict(db.execute("select path, sum(total) from hit_counts join paths using (path_id) group by path"))


def rows(database: Path, table: str) -> int:
    with closing(sqlite3.connect(database)) as db:
        return db.execute(f"select count(*) from {table}").fetchone()[0]


def sessions(database: Path) -> dict:
    """What GoatCounter keeps on a clean stop to recognise visitors after the next start."""
    with closing(sqlite3.connect(database)) as db:
        kept = db.execute("select value from store where key = 'session'").fetchone()
    return json.loads(kept[0])["sessions"] if kept else {}


def expect(name: str, passed: bool, detail="") -> bool:
    print(f"[{'ok ' if passed else 'FAIL'}] {name}" + (f": {detail}" if detail and not passed else ""))
    return passed


def requests(port: int) -> list[bool]:
    page = "p=%2Fcards%2Fitem-1%2F&r=example.net"
    return [
        expect("page views are accepted", [count(port, page) for _ in range(3)] == [200] * 3),
        expect("a function is accepted", count(port, "p=search&e=true") == 200),
        expect("a bot gets an empty answer", count(port, "p=%2Fbot%2F", agent=BOT) == 204),
        expect("a request without a browser line gets an empty answer", count(port, "p=%2Fbot%2F", agent="") == 204),
        expect("another website cannot count", count(port, "p=%2Fother%2F", origin="https://example.net") == 404),
        expect("the dashboard is not reachable from outside",
               [count(port, "", method="GET", path=path) for path in ("/", "/count", "/user/new", "/api/v0/me")] == [404] * 4),
    ]


def stored(folder: Path, database: Path) -> list[bool]:
    found = totals(database)
    contents = b"".join(path.read_bytes() for path in folder.rglob("*") if path.is_file())
    leaked = [secret for secret in SECRETS if secret.encode() in contents]
    return [
        expect("only the accepted requests count, each one", found == {"/cards/item-1": 3, "search": 1}, found),
        expect("no single page view and no bot is stored", [rows(database, name) for name in ("hits", "bots")] == [0, 0]),
        expect("no session is written on shutdown", sessions(database) == {}, sessions(database)),
        expect("no visitor address or browser in the database or a log", not leaked, leaked),
    ]


def run(goatcounter: str, caddy: str, folder: Path) -> bool:
    database, inner, outer = folder / "db.sqlite3", free_port(), free_port()
    connection = f"sqlite+{database}"
    subprocess.run([goatcounter, "db", "newdb", "-db", connection], check=True)
    for statement in (SITE, (HERE / "settings.sql").read_text(encoding="utf-8")):
        subprocess.run([goatcounter, "db", "query", "-db", connection, statement], check=True)
    environment = os.environ | {"COUNT_LISTEN": str(outer), "GOATCOUNTER": f"127.0.0.1:{inner}", "STATS_HOST": "stats.example.org",
                                "XDG_DATA_HOME": str(folder), "XDG_CONFIG_HOME": str(folder)}
    with (folder / "goatcounter.log").open("wb") as inner_log, (folder / "door.log").open("wb") as outer_log:
        server = subprocess.Popen([goatcounter, "serve", "-automigrate", "-db", connection, "-listen", f"127.0.0.1:{inner}",
                                   "-ratelimit", "count:50/1"], stdout=inner_log, stderr=inner_log)
        door = subprocess.Popen([caddy, "run", "--config", str(HERE / "Caddyfile"), "--adapter", "caddyfile"],
                                stdout=outer_log, stderr=outer_log, env=environment)
        try:
            wait_for(inner)
            wait_for(outer)
            passed = requests(outer)
            wait_for_totals(database)
            stop(server)
            passed.append(expect("a stopped counter answers with an error", count(outer, "p=%2Fdown%2F") == 502))
        finally:
            for process in (server, door):
                if process.poll() is None:
                    stop(process)
    return all(passed + stored(folder, database))


def main() -> int:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--goatcounter", required=True)
    parser.add_argument("--caddy", required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        return 0 if run(args.goatcounter, args.caddy, Path(folder)) else 1


if __name__ == "__main__":
    sys.exit(main())
