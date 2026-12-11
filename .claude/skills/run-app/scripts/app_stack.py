#!/usr/bin/env python3
"""Run a disposable copy of Book Worm: real backend and frontend, temporary storage, spare ports.

  app_stack.py up [--model stub|real] [--no-frontend] [--frontend-url URL]
  app_stack.py model STACK normal|down|slow [SECONDS]     change how the stand-in model behaves
  app_stack.py logs STACK [backend|frontend|model]
  app_stack.py down STACK

``up`` prints the stack's details as JSON, and STACK is the directory it reports. Several stacks can run
at once, but only one can run its own frontend. Standard library only.
"""

import argparse
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from sample_documents import write_sample_documents

HERE = Path(__file__).resolve().parent
PREFIX = "bookworm-stack-"
# Nested, so that a file name like "../../x.pdf" that escapes the library still lands inside the stack.
LIBRARY = Path("storage/1/2/3")
REAL_MODEL = "http://localhost:8001"
STALE_AFTER_SECONDS = 3 * 60 * 60


class StackError(Exception):
    """A problem to report to the person running the command."""


def repository_root() -> Path:
    result = subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"],
                            capture_output=True, text=True, check=True)
    return Path(result.stdout.strip())


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def fetch(url: str, body: dict[str, object] | None = None, timeout: float = 5) -> bytes:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def responds(url: str) -> bool:
    try:
        fetch(url)
        return True
    except (urllib.error.URLError, OSError):
        return False


class Stack:
    """The processes and temporary files that make up one running copy."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.state_file = directory / "stack.json"
        self.state: dict = json.loads(self.state_file.read_text()) if self.state_file.exists() else {"processes": {}}

    def save(self) -> None:
        self.state_file.write_text(json.dumps(self.state, indent=2))

    def start(self, name: str, command: list[str], cwd: Path, env: dict[str, str], port: int) -> None:
        with (self.directory / f"{name}.log").open("wb") as log:
            process = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                       stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        self.state["processes"][name] = {"pid": process.pid, "port": port}
        self.save()

    def wait_for(self, name: str, url: str, seconds: int) -> None:
        pid = self.state["processes"][name]["pid"]
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if responds(url):
                return
            if os.waitpid(pid, os.WNOHANG)[0]:
                raise StackError(f"{name} stopped while starting:\n{self.tail(name)}")
            time.sleep(0.3)
        raise StackError(f"{name} did not answer within {seconds}s:\n{self.tail(name)}")

    def tail(self, name: str, lines: int = 40) -> str:
        log = self.directory / f"{name}.log"
        return "\n".join(log.read_text(errors="replace").splitlines()[-lines:]) if log.exists() else "(no log)"

    def stop(self) -> None:
        for name, process in self.state["processes"].items():
            pid, port = process["pid"], str(process["port"])
            listing = subprocess.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True, text=True, check=False)
            if port not in listing.stdout:  # already gone, or the pid now belongs to something else
                continue
            for signum, patience in ((signal.SIGTERM, 5.0), (signal.SIGKILL, 2.0)):
                _signal_group(pid, signum)
                deadline = time.monotonic() + patience
                while (alive := _group_alive(pid)) and time.monotonic() < deadline:
                    time.sleep(0.1)
                if not alive:
                    break
            print(f"stopped {name}", file=sys.stderr)
        shutil.rmtree(self.directory, ignore_errors=True)


def _signal_group(pid: int, signum: int) -> bool:
    """Signal a process group. macOS answers EPERM, not ESRCH, when only finished processes are left in it."""
    try:
        os.killpg(pid, signum)
        return True
    except (ProcessLookupError, PermissionError):
        return False


def _group_alive(pid: int) -> bool:
    try:
        os.waitpid(pid, os.WNOHANG)  # reap it when it is our own child
    except ChildProcessError:
        pass
    return _signal_group(pid, 0)


def stacks_root() -> Path:
    return Path(tempfile.gettempdir()).resolve()


def open_stack(directory: str) -> Stack:
    path = Path(directory).resolve()
    if path.parent != stacks_root() or not path.name.startswith(PREFIX) or not (path / "stack.json").exists():
        raise StackError(f"{directory} is not a running stack")
    return Stack(path)


def remove_stale_stacks() -> None:
    for path in stacks_root().glob(f"{PREFIX}*"):
        if (path / "stack.json").exists() and time.time() - path.stat().st_mtime > STALE_AFTER_SECONDS:
            Stack(path).stop()


def backend_environment(root: Path, directory: Path, model_url: str) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("LANGFUSE_")}
    return env | {
        "PYTHONPATH": str(root / "backend"),
        "KMP_DUPLICATE_LIB_OK": "TRUE",
        "DATA_STORAGE_PATH": str(directory / LIBRARY / "data"),
        "PDF_STORAGE_PATH": str(directory / LIBRARY / "pdf"),
        "LLM_SERVER_URL": f"{model_url}/v1",
        "LANGFUSE_TRACING_ENABLED": "false",
    }


def up(args: argparse.Namespace) -> None:
    remove_stale_stacks()
    root = repository_root()
    if args.model == "real" and not responds(f"{REAL_MODEL}/health"):
        raise StackError(f"llm-server is not running at {REAL_MODEL}. Start it, or use --model stub.")

    stack = Stack(Path(tempfile.mkdtemp(prefix=PREFIX)).resolve())
    stack.save()
    try:
        (stack.directory / LIBRARY / "data").mkdir(parents=True)
        (stack.directory / LIBRARY / "pdf").mkdir()
        write_sample_documents(stack.directory / "documents")

        model_url = REAL_MODEL
        if args.model == "stub":
            port = free_port()
            model_url = f"http://127.0.0.1:{port}"
            stack.start("model", [sys.executable, str(HERE / "model_stub.py"), str(port)], HERE, dict(os.environ), port)
            stack.wait_for("model", f"{model_url}/health", 10)

        # The interpreter is run directly, because `pipenv run` would let backend/.env override the
        # temporary storage. Running outside backend/ keeps .env and logs/ out of it as well.
        python = subprocess.run(["pipenv", "--py"], cwd=root / "backend", capture_output=True, text=True, check=False)
        if python.returncode:
            raise StackError("backend has no virtualenv; run `pipenv install` in backend/")
        port = free_port()
        backend_url = f"http://localhost:{port}"
        stack.start("backend", [python.stdout.strip(), "-m", "uvicorn", "main:app", "--port", str(port)],
                    stack.directory, backend_environment(root, stack.directory, model_url), port)
        stack.wait_for("backend", f"{backend_url}/openapi.json", 60)
        if json.loads(fetch(f"{backend_url}/documents"))["documents"]:
            raise StackError("the new backend already lists documents, so its storage is not isolated; stopping")

        frontend_url = args.frontend_url
        if not args.no_frontend:
            if not (HERE / "node_modules" / "playwright-core").exists():
                subprocess.run(["npm", "ci", "--silent", "--no-audit", "--no-fund"], cwd=HERE, check=True)
            if not frontend_url:
                port = free_port()
                frontend_url = f"http://localhost:{port}"
                stack.start("frontend", [str(root / "frontend/node_modules/.bin/next"), "dev", "-p", str(port)],
                            root / "frontend", dict(os.environ), port)
                try:
                    stack.wait_for("frontend", frontend_url, 90)
                except StackError as exc:
                    if "Unable to acquire lock" not in str(exc):
                        raise
                    raise StackError("another `next dev` is already running for this checkout. Leave it running "
                                     "and pass its address: --frontend-url http://localhost:3001") from None

        stack.state |= {"model": args.model, "backend": backend_url, "frontend": frontend_url}
        stack.save()
    except BaseException:
        stack.stop()
        raise
    print(json.dumps({
        "stack": str(stack.directory), "backend": backend_url, "frontend": frontend_url, "model": args.model,
        "documents": str(stack.directory / "documents"), "library": str(stack.directory / LIBRARY / "data"),
        "browser_helper": str(HERE / "browser.mjs"),
    }, indent=2))


def set_model(args: argparse.Namespace) -> None:
    stack = open_stack(args.stack)
    if stack.state["model"] != "stub":
        raise StackError("this stack uses the real model, which cannot be controlled")
    port = stack.state["processes"]["model"]["port"]
    fetch(f"http://127.0.0.1:{port}/behaviour", {"mode": args.mode, "seconds": args.seconds})
    print(f"model is now {args.mode}" + (f" ({args.seconds:g}s per reply)" if args.mode == "slow" else ""))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(required=True)

    command = commands.add_parser("up")
    command.add_argument("--model", choices=("stub", "real"), default="stub")
    command.add_argument("--no-frontend", action="store_true")
    command.add_argument("--frontend-url", help="use a frontend that is already running instead of starting one")
    command.set_defaults(run=up)

    command = commands.add_parser("model")
    command.add_argument("stack")
    command.add_argument("mode", choices=("normal", "slow", "down"))
    command.add_argument("seconds", nargs="?", type=float, default=8)
    command.set_defaults(run=set_model)

    command = commands.add_parser("logs")
    command.add_argument("stack")
    command.add_argument("name", nargs="?", choices=("backend", "frontend", "model"), default="backend")
    command.set_defaults(run=lambda args: print(open_stack(args.stack).tail(args.name)))

    command = commands.add_parser("down")
    command.add_argument("stack")
    command.set_defaults(run=lambda args: open_stack(args.stack).stop())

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
