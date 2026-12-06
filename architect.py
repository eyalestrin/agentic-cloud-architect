"""Install and run the project with a non-virtual-environment Python interpreter."""

import json
import platform
import shutil
import site
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEPENDENCIES = ROOT / ".architect-deps"
MARKER = ".agentic-cloud-architect.json"


def runtime() -> dict[str, str]:
    return {
        "implementation": sys.implementation.name,
        "cache_tag": sys.implementation.cache_tag or "",
        "platform": sys.platform,
        "machine": platform.machine(),
    }


def owned_directory(path: Path) -> bool:
    if path.is_symlink() or not path.is_dir() or (path / MARKER).is_symlink():
        return False
    try:
        marker = json.loads((path / MARKER).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(marker, dict) and marker.get("owner") == "agentic-cloud-architect"


def install(with_tests: bool = False) -> None:
    if DEPENDENCIES.exists() or DEPENDENCIES.is_symlink():
        raise RuntimeError("Dependencies already exist. Run 'architect.py uninstall' before installing again.")
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    requirements = list(project["dependencies"])
    if with_tests:
        requirements.extend(project["optional-dependencies"]["test"])
    with tempfile.TemporaryDirectory(prefix=".architect-install-", dir=ROOT) as staging:
        target = Path(staging) / "dependencies"
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--no-input", "--disable-pip-version-check",
             "--only-binary=:all:", "--target", str(target), *requirements],
            check=True,
        )
        (target / MARKER).write_text(
            json.dumps({"owner": "agentic-cloud-architect", "runtime": runtime(), "tests": with_tests}),
            encoding="utf-8",
        )
        if DEPENDENCIES.exists() or DEPENDENCIES.is_symlink():
            raise RuntimeError(f"Destination appeared during installation; refusing to overwrite {DEPENDENCIES}")
        target.rename(DEPENDENCIES)
    print(f"Installed project dependencies in {DEPENDENCIES}")


def uninstall() -> None:
    if not DEPENDENCIES.exists() and not DEPENDENCIES.is_symlink():
        print("No project-local dependencies are installed.")
        return
    if not owned_directory(DEPENDENCIES):
        raise RuntimeError(f"Refusing to remove unrecognized directory: {DEPENDENCIES}")
    shutil.rmtree(DEPENDENCIES)
    print(f"Removed project dependencies from {DEPENDENCIES}")


def activate() -> None:
    if not owned_directory(DEPENDENCIES):
        raise RuntimeError("Project dependencies are missing or unrecognized. Run 'architect.py install' first.")
    marker = json.loads((DEPENDENCIES / MARKER).read_text(encoding="utf-8"))
    if marker.get("runtime") != runtime():
        raise RuntimeError("Python runtime or platform changed. Uninstall and reinstall dependencies with this Python.")
    dependency_path = str(DEPENDENCIES)
    site.addsitedir(dependency_path)
    sys.path.remove(dependency_path)
    sys.path.insert(1, dependency_path)


def main() -> None:
    if sys.version_info < (3, 11):
        raise RuntimeError("Python 3.11 or later is required.")
    if sys.prefix != sys.base_prefix:
        raise RuntimeError("Virtual environments are not supported. Use a non-virtual-environment Python interpreter.")
    args = sys.argv[1:]
    if not args:
        raise ValueError("A command is required. For the architecture workflow, open Cloud Architect in VS Code.")
    command = args[0]
    if command == "install":
        if args[1:] not in ([], ["--test"]):
            raise ValueError("Usage: architect.py install [--test]")
        install(with_tests=args[1:] == ["--test"])
    elif command == "uninstall":
        if args[1:]:
            raise ValueError("Usage: architect.py uninstall")
        uninstall()
    else:
        activate()
        if command == "mcp":
            if args[1:]:
                raise ValueError("Usage: architect.py mcp")
            from src.mcp_server import main as run_mcp
            run_mcp()
        elif command == "vscode-web":
            if args[1:]:
                raise ValueError("Usage: architect.py vscode-web")
            import socket
            import uvicorn
            from src.web.vscode_backend import bridge_config
            if not bridge_config():
                raise RuntimeError("The VS Code extension must start this command.")
            sock = socket.socket()
            sock.bind(("127.0.0.1", 0))
            sock.listen(128)
            print(f"ARCHITECT_PORT={sock.getsockname()[1]}", flush=True)
            uvicorn.Server(uvicorn.Config("src.web.server:app", log_level="warning")).run(sockets=[sock])
        elif command == "test":
            marker = json.loads((DEPENDENCIES / MARKER).read_text(encoding="utf-8"))
            if not marker.get("tests"):
                raise RuntimeError("Test dependencies are missing. Uninstall and reinstall with 'architect.py install --test'.")
            import pytest
            raise SystemExit(pytest.main(args[1:] or ["-q", str(ROOT / "tests")]))
        else:
            from src.cli import main as run_cli
            sys.argv = ["cloud-architect", *args]
            run_cli()


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
