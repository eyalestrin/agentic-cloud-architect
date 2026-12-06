import json
import subprocess
import sys

import pytest

import architect


@pytest.fixture
def install_root(tmp_path, monkeypatch):
    root = tmp_path / "project with spaces"
    root.mkdir()
    (root / "pyproject.toml").write_text(
        '[project]\ndependencies = ["example>=1"]\n[project.optional-dependencies]\ntest = ["pytest>=8"]\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(architect, "ROOT", root)
    monkeypatch.setattr(architect, "DEPENDENCIES", root / ".architect-deps")
    return root


def test_install_and_uninstall_only_owned_dependencies(install_root, monkeypatch):
    calls = []

    def fake_pip(command, check):
        calls.append(command)
        target = install_root / command[command.index("--target") + 1]
        target.mkdir()
        (target / "package.txt").write_text("installed", encoding="utf-8")

    monkeypatch.setattr(architect.subprocess, "run", fake_pip)
    architect.install(with_tests=True)
    assert "--only-binary=:all:" in calls[0]
    assert calls[0][-2:] == ["example>=1", "pytest>=8"]
    assert architect.owned_directory(architect.DEPENDENCIES)
    marker = json.loads((architect.DEPENDENCIES / architect.MARKER).read_text(encoding="utf-8"))
    assert marker["tests"] is True
    with pytest.raises(RuntimeError, match="already exist"):
        architect.install()
    architect.uninstall()
    assert not architect.DEPENDENCIES.exists()
    assert (install_root / "pyproject.toml").exists()


def test_refuses_to_delete_unknown_directory(install_root):
    architect.DEPENDENCIES.mkdir()
    (architect.DEPENDENCIES / "user-file").write_text("keep", encoding="utf-8")
    with pytest.raises(RuntimeError, match="unrecognized"):
        architect.uninstall()
    assert (architect.DEPENDENCIES / "user-file").read_text(encoding="utf-8") == "keep"


def test_failed_install_cleans_staging(install_root, monkeypatch):
    def fake_pip(command, check):
        raise subprocess.CalledProcessError(1, command)

    monkeypatch.setattr(architect.subprocess, "run", fake_pip)
    with pytest.raises(subprocess.CalledProcessError):
        architect.install()
    assert not architect.DEPENDENCIES.exists()
    assert list(install_root.iterdir()) == [install_root / "pyproject.toml"]


def test_activate_checks_runtime(install_root, monkeypatch):
    architect.DEPENDENCIES.mkdir()
    extra_path = architect.DEPENDENCIES / "extra"
    extra_path.mkdir()
    (architect.DEPENDENCIES / "extra.pth").write_text("extra\n", encoding="utf-8")
    (architect.DEPENDENCIES / architect.MARKER).write_text(
        json.dumps({"owner": "agentic-cloud-architect", "runtime": architect.runtime()}), encoding="utf-8",
    )
    monkeypatch.setattr(sys, "path", sys.path.copy())
    architect.activate()
    assert sys.path[1] == str(architect.DEPENDENCIES)
    assert str(extra_path) in sys.path
    monkeypatch.setattr(architect, "runtime", lambda: {"platform": "different"})
    with pytest.raises(RuntimeError, match="runtime or platform changed"):
        architect.activate()


@pytest.mark.parametrize("command", ["install", "uninstall", "mcp", "test"])
def test_launcher_rejects_virtual_environment(command, monkeypatch):
    monkeypatch.setattr(sys, "prefix", "/virtual/environment")
    monkeypatch.setattr(sys, "base_prefix", "/system/python")
    monkeypatch.setattr(sys, "argv", ["architect.py", command])
    with pytest.raises(RuntimeError, match="Virtual environments are not supported"):
        architect.main()


def test_removed_standalone_web_command_is_rejected():
    result = subprocess.run(
        [sys.executable, str(architect.ROOT / "architect.py"), "web"],
        capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "invalid choice: 'web'" in result.stderr


@pytest.mark.parametrize("args", [[], ["run"]])
def test_removed_interactive_cli_does_not_request_model_credentials(args):
    result = subprocess.run(
        [sys.executable, str(architect.ROOT / "architect.py"), *args],
        capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "LLM_MODEL" not in result.stderr
    if args:
        assert "invalid choice: 'run'" in result.stderr
    else:
        assert "A command is required" in result.stderr
        assert "VS Code" in result.stderr
