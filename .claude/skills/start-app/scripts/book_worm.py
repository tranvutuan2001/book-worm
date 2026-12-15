#!/usr/bin/env python3
"""Start and stop Book Worm for real use: the user's own library, on ports 8000 and 3000 of this machine.

  book_worm.py start
  book_worm.py stop

``stop`` ends only the processes that ``start`` recorded. The process handling comes from run-app, but this
is a separate command so that run-app can never reach the user's library. Standard library only.
"""

import argparse
import os
import signal
import socket
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "run-app/scripts"))

from app_stack import REAL_MODEL, Stack, StackError, repository_root  # noqa: E402  # needs the path above

# Not in the temporary directory, where run-app looks for old copies and stops them.
RUN_DIRECTORY = HERE / ".running"
HOST = "0.0.0.0"  # so that the ports a Docker sandbox publishes reach the app
BACKEND_PORT = 8000
FRONTEND_PORT = 3000
MODEL_PORT = 7001


class RealStack(Stack):
    """The running app. Its state outlives a restart of the computer, after which process ids are used again, so
    each process is also recognised by its start time."""

    def start(self, name: str, command: list[str], cwd: Path, env: dict[str, str], port: int) -> None:
        super().start(name, command, cwd, env, port)
        process = self.state["processes"][name]
        process["started"] = start_time(process["pid"])
        self.save()

    def tail(self, name: str, lines: int = 40) -> str:
        """What a failed start prints. Uvicorn writes this line after claiming its port and before it handles any
        request. From there on the log can hold document text."""
        before_requests = super().tail(name, sys.maxsize).partition("Uvicorn running on")[0]
        return "\n".join(before_requests.splitlines()[-lines:])

    def stop(self) -> None:
        for name, process in list(self.state["processes"].items()):
            if not is_still_ours(process["pid"], process.get("started")):
                print(f"skipped {name}: process {process['pid']} is gone or belongs to something else", file=sys.stderr)
                del self.state["processes"][name]
        super().stop()


def is_still_ours(pid: int, started: str | None) -> bool:
    try:
        return os.waitpid(pid, os.WNOHANG)[0] == 0  # our own child, so its id cannot have been used again
    except ChildProcessError:
        return bool(started) and start_time(pid) == started


def start_time(pid: int) -> str:
    """The same text in every language and time zone, or nothing when there is no such process."""
    return subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], env=os.environ | {"LC_ALL": "C", "TZ": "UTC"},
                          capture_output=True, text=True, check=False).stdout.strip()


def taken_ports() -> list[str]:
    return [str(port) for port in (BACKEND_PORT, FRONTEND_PORT) if accepts_connections(port)]


def accepts_connections(port: int) -> bool:
    """Connect instead of trying to bind, which macOS can allow next to a listener on all interfaces."""
    for address in ("127.0.0.1", "::1"):
        try:
            socket.create_connection((address, port), timeout=2).close()
            return True
        except OSError:
            continue
    return False


def start(_: argparse.Namespace) -> None:
    if RUN_DIRECTORY.exists():
        raise StackError("this skill already started Book Worm. If it does not answer, run `stop` and then `start`.")
    if taken := taken_ports():
        raise StackError(f"port {' and port '.join(taken)} already in use. Nothing was started or stopped.")

    root = repository_root()
    next_command = root / "frontend/node_modules/.bin/next"
    if not next_command.exists():
        raise StackError("frontend has no packages; run `npm install` in frontend/")
    # Asked first, because `pipenv run` would create a missing virtualenv without its packages.
    if subprocess.run(["pipenv", "--venv"], cwd=root / "backend", capture_output=True, check=False).returncode:
        raise StackError("backend has no virtualenv; run `pipenv install` in backend/")

    # In a sandbox oMLX is not on localhost, and the backend's own default address reaches it. The user's shell and
    # backend/.env, which `pipenv run` loads, can still change it.
    model = {"LLM_SERVER_URL": f"{REAL_MODEL}/v1"} if accepts_connections(MODEL_PORT) else {}
    backend_environment = model | os.environ | {"KMP_DUPLICATE_LIB_OK": "TRUE"}
    backend_url, frontend_url = f"http://localhost:{BACKEND_PORT}", f"http://localhost:{FRONTEND_PORT}"

    RUN_DIRECTORY.mkdir()
    stack = RealStack(RUN_DIRECTORY)
    try:
        stack.save()
        # The log level is set so that UVICORN_LOG_LEVEL cannot hide the line that `tail` cuts at.
        stack.start("backend", ["pipenv", "run", "python", "-m", "uvicorn", "main:app", "--host", HOST,
                                "--port", str(BACKEND_PORT), "--log-level", "info"],
                    root / "backend", backend_environment, BACKEND_PORT)
        stack.wait_for("backend", f"{backend_url}/openapi.json", 60)
        # Not `npm run dev`: its command line lacks the port `stop` looks for.
        stack.start("frontend", [str(next_command), "dev", "-H", HOST, "-p", str(FRONTEND_PORT)],
                    root / "frontend", dict(os.environ), FRONTEND_PORT)
        stack.wait_for("frontend", frontend_url, 90)
    except BaseException:
        stack.stop()
        raise
    print(f"Book Worm is running at {frontend_url} (backend: {backend_url})")


def stop(_: argparse.Namespace) -> None:
    if not RUN_DIRECTORY.exists():
        raise StackError("nothing to stop, because this skill has not started Book Worm")
    RealStack(RUN_DIRECTORY).stop()
    if taken := taken_ports():
        raise StackError(f"port {' and port '.join(taken)} still in use by a process this skill does not know. "
                         "It was left running.")
    print("Book Worm is stopped")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(required=True)
    commands.add_parser("start").set_defaults(run=start)
    commands.add_parser("stop").set_defaults(run=stop)

    args = parser.parse_args()
    try:
        args.run(args)
    except StackError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    sys.exit(main())
