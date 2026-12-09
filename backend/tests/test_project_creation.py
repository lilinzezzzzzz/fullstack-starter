import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from uuid import uuid7

import pytest
import tomli_w

from app.config import PROJECT_ROOT


def arguments(target: Path, name: str, port: str) -> list[str]:
    return ["--name", name, "--target-dir", str(target), "--port", port]


def run_creator(script: Path, cwd: Path, arguments: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["sh", str(script), *arguments], cwd=cwd, capture_output=True, text=True, timeout=30
    )


def stage_scaffold_template(destination: Path) -> Path:
    if shutil.which("rsync") is None:
        pytest.skip("rsync is required to stage an isolated scaffold template")
    destination.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "rsync",
            "-a",
            "--exclude=.git",
            "--exclude=.venv",
            "--exclude=node_modules",
            "--exclude=.pnpm-store",
            "--exclude=/.run/",
            "--exclude=/.data/",
            "--exclude=/logs/",
            "--exclude=/frontend/dist/",
            "--exclude=__pycache__",
            "--exclude=.pytest_cache",
            "--exclude=.ruff_cache",
            "--exclude=.env*",
            "--exclude=.secrets*",
            f"{PROJECT_ROOT}/",
            f"{destination}/",
        ],
        check=True,
    )
    return destination


def exported_settings(project: Path) -> dict:
    result = subprocess.run(
        [sys.executable, "-m", "entrypoints.cli", "export-settings"],
        cwd=project / "backend",
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )
    return json.loads(result.stdout)


def test_create_project_is_clean_independent_and_keeps_locked_dependencies(tmp_path: Path) -> None:
    target = tmp_path / "directory with spaces 中文" / "my application"
    protected = (
        ".gitignore",
        ".prettierrc.toml",
        ".prettierignore",
        "configs/app.toml",
        "frontend/configs/vite.toml",
        "backend/pyproject.toml",
        "backend/uv.lock",
        "frontend/package.json",
        "frontend/pnpm-lock.yaml",
    )
    before = {name: (PROJECT_ROOT / name).read_bytes() for name in protected}
    result = run_creator(
        PROJECT_ROOT / "scripts/create-project.sh",
        tmp_path,
        [*arguments(target, "ledger-app", "18123"), "--vite-port", "5182"],
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "python -m entrypoints.cli db-check" in result.stdout
    assert "sh entrypoints/service.sh run" in result.stdout
    settings = exported_settings(target)
    assert settings["application"]["title"] == "ledger-app"
    assert settings["service"]["port"] == 18123
    service_script = (target / "entrypoints/service.sh").read_text(encoding="utf-8")
    assert not re.search(r"^server_port=\d+$", service_script, re.MULTILINE)
    assert not (target / ".env").exists()
    assert not (target / ".env.example").exists()
    assert "vite" not in settings
    vite = tomllib.loads((target / "frontend/configs/vite.toml").read_text())
    expected_vite = tomllib.loads(before["frontend/configs/vite.toml"].decode())
    expected_vite.update(port=5182, proxy_target="http://127.0.0.1:18123")
    assert vite == expected_vite
    assert Path(settings["data_dir"]) == target.resolve() / ".data"
    assert Path(settings["backup_directory"]) == target.resolve() / ".data/backups"
    assert Path(settings["logging"]["directory"]) == target.resolve() / "logs"
    for relative in (
        ".data",
        ".run",
        "data",
        "logs",
        ".git",
        "fullstack-starter.pid.lock",
        "backend/.venv",
        "frontend/node_modules",
        "frontend/.pnpm-store",
        "frontend/dist",
    ):
        assert not (target / relative).exists(), relative
    assert (target / "backend/migrations/versions/0001_baseline.py").is_file()
    assert (target / "backend/migrations/development.py").is_file()
    assert (target / "backend/migrations/operations.py").is_file()
    assert (target / "backend/maintenance/backup.py").is_file()
    assert (target / "backend/maintenance/dev_config.py").is_file()
    assert (target / "backend/maintenance/doctor.py").is_file()
    assert not (target / "backend/app/maintenance").exists()
    assert (target / "Makefile").is_file()
    assert (target / "backend/app/application.py").is_file()
    assert (target / "backend/app/telemetry/adapter.py").is_file()
    assert (target / "backend/app/utils/lazy_proxy.py").is_file()
    assert not (target / "backend/app/api.py").exists()
    assert (target / "backend/app/infra/__init__.py").is_file()
    assert (target / "backend/app/infra/database.py").is_file()
    assert (target / "backend/app/infra/errors.py").is_file()
    assert (target / "backend/app/infra/frontend.py").is_file()
    assert (target / "backend/app/infra/logging.py").is_file()
    assert not (target / "backend/app/infra/logging_setup.py").exists()
    assert (target / "backend/app/infra/middleware.py").is_file()
    assert not (target / "backend/app/errors.py").exists()
    assert not (target / "backend/app/middleware.py").exists()
    assert not (target / "backend/app/infrastructure").exists()
    assert not (target / "backend/app/database.py").exists()
    assert not (target / "backend/app/logging_setup.py").exists()
    assert not (target / "backend/app/frontend.py").exists()
    assert not (target / "backend/app/main.py").exists()
    for scaffold_only in (
        "scripts",
        "backend/tests/test_project_creation.py",
        "docs/project-creation.md",
        "docs/project-alignment.md",
    ):
        assert not (target / scaffold_only).exists(), scaffold_only
    provenance_path = target / ".scaffold.json"
    assert provenance_path.is_file()
    provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
    assert provenance["format"] == 1
    assert provenance["template_name"] == "fullstack-starter"
    assert provenance["template_version"] == "0.1.0"
    assert re.fullmatch(r"[0-9a-f]{40}", provenance["template_commit"])
    assert isinstance(provenance["template_dirty"], bool)
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", provenance["created_at"])
    assert (target / "entrypoints/service.sh").is_file()
    assert sorted(path.name for path in (target / "entrypoints").iterdir()) == ["service.sh"]
    assert (target / "backend/entrypoints/api.py").is_file()
    assert (target / "backend/entrypoints/__init__.py").is_file()
    assert not (target / "backend/entrypoints/service.py").exists()
    assert not (target / "backend/entrypoints/service_control.py").exists()
    assert (target / "backend/entrypoints/cli.py").is_file()
    assert not (target / "backend/app/cli.py").exists()
    assert not (target / "entrypoints/__init__.py").exists()
    assert not (target / "backend/entrypoints/service.sh").exists()
    assert not (target / "backend/tools").exists()
    help_result = subprocess.run(
        [sys.executable, "-m", "entrypoints.cli", "--help"],
        cwd=target / "backend",
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert help_result.returncode == 0, help_result.stdout + help_result.stderr
    assert "--config" in help_result.stdout
    assert "export-service-settings" in help_result.stdout
    assert not (target / ".data").exists()
    assert not (target / "logs").exists()
    assert not (target / "backend/app/scaffold.py").exists()
    assert not (target / "backend/app/service.py").exists()
    assert (target / "frontend/src/types/api.generated.d.ts").is_file()
    assert (target / ".gitignore").is_file()
    for name in (".prettierrc.toml", ".prettierignore"):
        assert (target / name).read_bytes() == before[name]
        assert not (target / "frontend" / name).exists()
    assert "所有应用配置项均为必填" in (target / "configs/app.toml").read_text()
    assert (
        json.loads((target / "frontend/package.json").read_text())["name"] == "ledger-app-frontend"
    )
    original_lock = tomllib.loads(before["backend/uv.lock"].decode())
    generated_lock = tomllib.loads((target / "backend/uv.lock").read_text())
    original_packages = {
        package["name"]: package
        for package in original_lock["package"]
        if package["source"] != {"virtual": "."}
    }
    generated_packages = {
        package["name"]: package
        for package in generated_lock["package"]
        if package["source"] != {"virtual": "."}
    }
    assert generated_packages == original_packages
    assert (target / "frontend/pnpm-lock.yaml").read_bytes() == before["frontend/pnpm-lock.yaml"]
    assert (target / "README.md").read_text().startswith("# ledger-app\n")
    assert "http://127.0.0.1:18123/" in (target / "README.md").read_text()
    history_text = (target / "docs/history.md").read_text(encoding="utf-8")
    assert "fullstack-starter" in history_text
    assert "0.1.0" in history_text
    assert provenance["template_commit"] in history_text
    assert "不代表新项目 ledger-app 已完成验证" in history_text
    assert "2026-11-17" not in history_text
    assert all((PROJECT_ROOT / name).read_bytes() == data for name, data in before.items())

    migration_config = tomllib.loads((target / "configs/app.toml").read_text())
    migration_config["testing"]["temporary_directory"] = str(tmp_path / "migration-scratch")
    config_file = tmp_path / "migration-check.toml"
    config_file.write_text(tomli_w.dumps(migration_config))
    check = subprocess.run(
        [sys.executable, "-m", "entrypoints.cli", "--config", str(config_file), "db-check"],
        cwd=target / "backend",
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert check.returncode == 0, check.stdout + check.stderr
    assert "Migration check passed" in check.stdout
    assert not (target / ".data").exists()
    assert not (target / ".run").exists()
    assert list((tmp_path / "migration-scratch").iterdir()) == []


@pytest.mark.parametrize(
    "options",
    [
        ["--name", "Bad_Name"],
        ["--name", "../escape"],
        ["--port", "0"],
        ["--port", "65536"],
        ["--port", "not-a-number"],
        ["--vite-port", "18123"],
    ],
)
def test_invalid_project_arguments_do_not_create_a_target(
    tmp_path: Path, options: list[str]
) -> None:
    target = tmp_path / "must-not-exist"
    result = run_creator(
        PROJECT_ROOT / "scripts/create-project.sh",
        tmp_path,
        [*arguments(target, "sample-app", "18123"), *options],
    )
    assert result.returncode != 0
    assert not target.exists()


def test_relative_target_is_resolved_from_callers_working_directory(tmp_path: Path) -> None:
    result = run_creator(
        PROJECT_ROOT / "scripts/create-project.sh",
        tmp_path,
        arguments(Path("nested/new-project"), "relative-app", "18123"),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    target = tmp_path / "nested/new-project"
    assert (target / "configs/app.toml").is_file()
    assert exported_settings(target)["application"]["title"] == "relative-app"


@pytest.mark.parametrize("kind", ["directory", "file", "symlink"])
def test_existing_targets_are_never_overwritten(tmp_path: Path, kind: str) -> None:
    target = tmp_path / "existing"
    marker = tmp_path / "marker"
    marker.write_text("keep")
    if kind == "directory":
        target.mkdir()
        (target / "content").write_text("keep")
    elif kind == "file":
        target.write_text("keep")
    else:
        target.symlink_to(marker)
    result = run_creator(
        PROJECT_ROOT / "scripts/create-project.sh",
        tmp_path,
        arguments(target, "sample-app", "18123"),
    )
    assert result.returncode == 1
    assert "already exists" in result.stderr
    assert marker.read_text() == "keep"
    if kind == "directory":
        assert list(target.iterdir()) == [target / "content"]
        assert (target / "content").read_text() == "keep"
    else:
        assert target.read_text() == "keep"


def test_target_inside_scaffold_is_rejected(tmp_path: Path) -> None:
    target = PROJECT_ROOT / f"rejected-creator-{uuid7().hex}"
    result = run_creator(
        PROJECT_ROOT / "scripts/create-project.sh",
        tmp_path,
        arguments(target, "sample-app", "18123"),
    )
    assert result.returncode == 1
    assert "outside the scaffold" in result.stderr
    assert not target.exists()


def test_failed_copy_removes_only_its_new_target(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    binary = tmp_path / "bin"
    binary.mkdir()
    rsync = binary / "rsync"
    rsync.write_text("#!/bin/sh\nexit 12\n")
    rsync.chmod(0o755)
    monkeypatch.setenv("PATH", str(binary) + os.pathsep + os.environ["PATH"])
    marker = tmp_path / "keep"
    marker.write_text("keep")
    target = tmp_path / "failed-copy"
    result = run_creator(
        PROJECT_ROOT / "scripts/create-project.sh",
        tmp_path,
        arguments(target, "sample-app", "18123"),
    )
    assert result.returncode == 1
    assert not target.exists()
    assert marker.read_text() == "keep"


def test_reusing_template_with_custom_paths_excludes_and_rebases_absolute_paths(
    tmp_path: Path,
) -> None:
    first = stage_scaffold_template(tmp_path / "first")
    with (first / "configs/app.toml").open("rb") as handle:
        config = tomllib.load(handle)
    vite = tomllib.loads((first / "frontend/configs/vite.toml").read_text())
    port = vite["port"]
    config["allowed_origins"] = [
        "http://127.0.0.1:18001",
        "http://localhost:18001",
        f"http://127.0.0.1:{port}",
        f"http://localhost:{port}",
        "https://example.test",
    ]
    for field, directory in (
        ("data_dir", "custom/storage"),
        ("backup_directory", "custom/snapshots"),
        ("frontend_dir", "custom/output"),
    ):
        config[field] = str(first / directory)
        (first / directory).mkdir(parents=True)
        (first / directory / "private").write_text("must not copy")
    config["frontend_clean_output"] = False
    config["logging"]["directory"] = str(first / "custom/logs")
    (first / "custom/logs").mkdir()
    (first / "custom/logs/private").write_text("must not copy")
    (first / "custom/storage/app.sqlite3.lock").touch()
    (first / "configs/app.toml").write_text(tomli_w.dumps(config))
    second = tmp_path / "second"
    result = run_creator(
        first / "scripts/create-project.sh",
        tmp_path,
        [*arguments(second, "second-app", str(port)), "--vite-port", str(port + 1)],
    )
    assert result.returncode == 0, result.stdout + result.stderr
    settings = exported_settings(second)
    copied_vite = tomllib.loads((second / "frontend/configs/vite.toml").read_text())
    assert copied_vite["port"] == port + 1
    assert copied_vite["proxy_target"] == f"http://127.0.0.1:{port}"
    assert settings["allowed_origins"] == [
        f"http://127.0.0.1:{port}",
        f"http://localhost:{port}",
        f"http://127.0.0.1:{port + 1}",
        f"http://localhost:{port + 1}",
        "https://example.test",
    ]
    assert Path(settings["data_dir"]) == second.resolve() / "custom/storage"
    assert not list(second.rglob("private"))
    assert not (second / "custom/storage/app.sqlite3.lock").exists()
    assert f"http://127.0.0.1:{port}/" in (second / "README.md").read_text()
    subprocess.run(["git", "init", "--quiet"], cwd=second, check=True, capture_output=True)
    ignored = subprocess.run(
        [
            "git",
            "check-ignore",
            "--no-index",
            "custom/storage/app.sqlite3",
            "custom/snapshots/backup.sqlite3",
            "custom/output/index.html",
            "custom/logs/app.log",
            "custom/storage/app.sqlite3.lock",
        ],
        cwd=second,
        check=True,
        capture_output=True,
        text=True,
    )
    assert len(ignored.stdout.splitlines()) == 5


def test_external_runtime_path_is_rejected_without_touching_its_data(tmp_path: Path) -> None:
    template = stage_scaffold_template(tmp_path / "template")
    outside = tmp_path / "external-data"
    outside.mkdir()
    marker = outside / "keep"
    marker.write_text("keep")
    path = template / "configs/app.toml"
    config = tomllib.loads(path.read_text())
    config["data_dir"] = str(outside)
    path.write_text(tomli_w.dumps(config))
    target = tmp_path / "rejected"
    result = run_creator(
        template / "scripts/create-project.sh",
        tmp_path,
        arguments(target, "sample-app", "18124"),
    )
    assert result.returncode == 1
    assert "data_dir must be inside" in result.stderr
    assert not target.exists()
    assert marker.read_text() == "keep"


@pytest.mark.parametrize(
    "field", ["logging.directory", "frontend_dir", "testing.temporary_directory"]
)
@pytest.mark.parametrize("destination", ["backend/app", "entrypoints"])
def test_creator_rejects_source_paths_before_copying(
    tmp_path: Path,
    field: str,
    destination: str,
) -> None:
    template = stage_scaffold_template(tmp_path / "template")
    path = template / "configs/app.toml"
    config = tomllib.loads(path.read_text())
    config["frontend_clean_output"] = False
    if field == "frontend_dir":
        config[field] = destination
    else:
        section, name = field.split(".")
        config[section][name] = destination
    path.write_text(tomli_w.dumps(config))
    original = (template / "backend/app/application.py").read_bytes()
    target = tmp_path / "rejected"
    result = run_creator(
        template / "scripts/create-project.sh",
        tmp_path,
        arguments(target, "sample-app", "18124"),
    )
    assert result.returncode == 1
    assert "project source" in result.stderr
    assert not target.exists()
    assert (template / "backend/app/application.py").read_bytes() == original


def test_creator_rejects_invalid_template_settings_before_copying(tmp_path: Path) -> None:
    template = stage_scaffold_template(tmp_path / "template")
    config_path = template / "configs/app.toml"
    config = tomllib.loads(config_path.read_text(encoding="utf-8"))
    config["service"]["port"] = 0
    config_path.write_text(tomli_w.dumps(config), encoding="utf-8")
    target = tmp_path / "invalid-config"
    result = run_creator(
        template / "scripts/create-project.sh",
        tmp_path,
        arguments(target, "sample-app", "18124"),
    )
    assert result.returncode == 1
    assert "service.port" in result.stderr
    assert not target.exists()


def test_creator_rejects_missing_entrypoint_and_removes_only_new_target(tmp_path: Path) -> None:
    template = stage_scaffold_template(tmp_path / "template")
    excluded = (
        "/.prettierrc.toml",
        "/.prettierignore",
        "/backend/app/application.py",
        "/backend/app/infra/__init__.py",
        "/backend/app/infra/database.py",
        "/backend/app/infra/errors.py",
        "/backend/app/infra/frontend.py",
        "/backend/app/infra/logging.py",
        "/backend/app/infra/middleware.py",
        "/entrypoints/service.sh",
        "/backend/entrypoints/api.py",
        "/backend/entrypoints/cli.py",
        "/frontend/src/App.tsx",
    )
    with (template / ".gitignore").open("a") as handle:
        handle.write("\n" + "\n".join(excluded) + "\n")
    target = tmp_path / "incomplete"
    result = run_creator(
        template / "scripts/create-project.sh",
        tmp_path,
        arguments(target, "sample-app", "18124"),
    )
    assert result.returncode == 1
    assert "missing required files" in result.stderr
    for name in (
        ".prettierrc.toml",
        ".prettierignore",
        "backend/app/application.py",
        "backend/app/infra/__init__.py",
        "backend/app/infra/database.py",
        "backend/app/infra/errors.py",
        "backend/app/infra/frontend.py",
        "backend/app/infra/logging.py",
        "backend/app/infra/middleware.py",
        "entrypoints/service.sh",
        "backend/entrypoints/api.py",
        "backend/entrypoints/cli.py",
        "frontend/src/App.tsx",
    ):
        assert name in result.stderr
    assert not target.exists()
    for name in (
        ".prettierrc.toml",
        ".prettierignore",
        "backend/app/application.py",
        "backend/app/infra/__init__.py",
        "backend/app/infra/database.py",
        "backend/app/infra/errors.py",
        "backend/app/infra/frontend.py",
        "backend/app/infra/logging.py",
        "backend/app/infra/middleware.py",
        "entrypoints/service.sh",
        "backend/entrypoints/api.py",
        "backend/entrypoints/cli.py",
        "frontend/src/App.tsx",
    ):
        assert (template / name).is_file()


@pytest.mark.parametrize(
    "missing_file",
    [
        ".prettierrc.toml",
        ".prettierignore",
        "Makefile",
        "backend/app/infra/logging.py",
        "backend/entrypoints/__init__.py",
        "backend/app/telemetry/adapter.py",
        "backend/app/utils/lazy_proxy.py",
        "backend/entrypoints/cli.py",
        "entrypoints/service.sh",
        "backend/entrypoints/api.py",
        "frontend/configs/vite.toml",
    ],
)
def test_creator_rejects_missing_required_source_without_changing_template_data(
    tmp_path: Path, missing_file: str
) -> None:
    template = stage_scaffold_template(tmp_path / "template")
    (template / missing_file).unlink()
    marker = template / ".data/keep.txt"
    marker.parent.mkdir()
    marker.write_text("keep template data")
    target = tmp_path / "incomplete"

    result = run_creator(
        template / "scripts/create-project.sh",
        tmp_path,
        arguments(target, "sample-app", "18124"),
    )

    assert result.returncode == 1, result.stdout + result.stderr
    assert "missing required files" in result.stderr
    assert missing_file in result.stderr
    assert not target.exists()
    assert marker.read_text() == "keep template data"
    assert not (template / missing_file).exists()


@pytest.mark.parametrize("record_present", [False, True])
def test_creator_always_excludes_project_runtime_and_restores_its_ignore_rule(
    tmp_path: Path,
    record_present: bool,
) -> None:
    template = stage_scaffold_template(tmp_path / "template")
    ignore = template / ".gitignore"
    ignore.write_text(
        "\n".join(line for line in ignore.read_text().splitlines() if line.strip("/") != ".run")
        + "\n"
    )
    private = template / ".run/instance.json"
    private.parent.mkdir()
    if record_present:
        private.write_text(json.dumps({"format": 3, "pid": 1, "started_at": "stale"}))
    for name in ("control.lock", "console.log", "run.lock"):
        (private.parent / name).write_text("private runtime artifact")
    target = tmp_path / "copy"
    result = run_creator(
        template / "scripts/create-project.sh",
        tmp_path,
        arguments(target, "copy-app", "18124"),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert not (target / ".run").exists()
    assert "/.run/" in (target / ".gitignore").read_text().splitlines()
    assert private.exists() is record_present
    assert (private.parent / "control.lock").read_text() == "private runtime artifact"


def test_git_ignores_private_files_and_runtime_artifacts(tmp_path: Path) -> None:
    (tmp_path / ".gitignore").write_text((PROJECT_ROOT / ".gitignore").read_text())
    subprocess.run(["git", "init", "--quiet"], cwd=tmp_path, check=True, capture_output=True)
    paths = [
        ".env.local",
        ".secrets.production",
        ".run/instance.json",
        ".run/instance.json.pending",
        ".run/run.lock",  # 旧版本产物仍应忽略，不表示实现继续使用它。
        ".run/control.lock",
        ".run/console.log",
        "custom/app.sqlite3-wal",
        "custom/app.sqlite3-shm",
    ]
    result = subprocess.run(
        ["git", "check-ignore", "--no-index", *paths],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.splitlines() == paths


def test_creator_excludes_dependency_symlinks(tmp_path: Path) -> None:
    template = stage_scaffold_template(tmp_path / "template")
    external = tmp_path / "external-dependencies"
    external.mkdir()
    marker = external / "keep"
    marker.write_text("dependency cache")
    for relative in ("backend/.venv", "frontend/node_modules"):
        (template / relative).symlink_to(external, target_is_directory=True)
    target = tmp_path / "generated"
    copied = run_creator(
        template / "scripts/create-project.sh",
        tmp_path,
        arguments(target, "generated-app", "18124"),
    )
    assert copied.returncode == 0, copied.stderr
    assert not (target / "backend/.venv").exists()
    assert not (target / "frontend/node_modules").exists()
    assert marker.read_text() == "dependency cache"


@pytest.mark.parametrize("directory", ["private", "private/synthetic", "PRIVATE/synthetic"])
def test_creator_rejects_private_public_output_before_copying(
    tmp_path: Path, directory: str
) -> None:
    template = stage_scaffold_template(tmp_path / "template")
    config = template / "configs/app.toml"
    document = tomllib.loads(config.read_text())
    document.update(frontend_dir=directory, frontend_clean_output=False)
    config.write_text(tomli_w.dumps(document))
    target = tmp_path / "rejected"
    rejected = run_creator(
        template / "scripts/create-project.sh",
        tmp_path,
        arguments(target, "sample-app", "18124"),
    )
    assert rejected.returncode == 1
    assert "protected" in rejected.stderr
    assert not target.exists()
    assert config.exists()


def test_creator_excludes_obsolete_shell_even_when_template_contains_it(tmp_path: Path) -> None:
    template = stage_scaffold_template(tmp_path / "template")
    legacy = template / "backend/entrypoints/service.sh"
    legacy.write_text("#!/bin/sh\nexit 0\n")
    target = tmp_path / "clean-copy"
    result = run_creator(
        template / "scripts/create-project.sh", tmp_path, arguments(target, "clean-copy", "18124")
    )
    assert result.returncode == 0, result.stderr
    assert not (target / "backend/entrypoints/service.sh").exists()
    assert (target / "entrypoints/service.sh").is_file()
    assert sorted(path.name for path in (target / "entrypoints").iterdir()) == ["service.sh"]
    assert (target / "backend/entrypoints/api.py").is_file()
    assert legacy.read_text() == "#!/bin/sh\nexit 0\n"


@pytest.mark.parametrize("extra", ["__init__.py", "extra.py", "extra.sh", "run_api.sh", "nested"])
def test_creator_rejects_unsupported_root_entrypoint_content(tmp_path: Path, extra: str) -> None:
    template = stage_scaffold_template(tmp_path / "template")
    unsupported = template / "entrypoints" / extra
    if extra == "nested":
        unsupported.mkdir()
    else:
        unsupported.write_text("synthetic unsupported content\n")
    target = tmp_path / "rejected"
    result = run_creator(
        template / "scripts/create-project.sh", tmp_path, arguments(target, "rejected-app", "18124")
    )
    assert result.returncode == 1
    assert "unsupported files" in result.stderr
    assert extra in result.stderr
    assert not target.exists()
    assert unsupported.exists()


def test_generated_documents_are_clean_linked_and_prettier_formatted(tmp_path: Path) -> None:
    target = tmp_path / "clean-docs-app"
    result = run_creator(
        PROJECT_ROOT / "scripts/create-project.sh",
        tmp_path,
        [*arguments(target, "clean-docs-app", "8080"), "--vite-port", "3000"],
    )
    assert result.returncode == 0, result.stdout + result.stderr

    forbidden_tokens = (
        "scaffold-only",
        "project-creation.md",
        "project-alignment.md",
        "create_project.py",
        "create-project.sh",
        "../scripts/",
    )
    markdown_files = sorted(target.rglob("*.md"))
    assert markdown_files
    for doc in markdown_files:
        text = doc.read_text(encoding="utf-8")
        for token in forbidden_tokens:
            assert token not in text, f"{token} leaked into {doc.relative_to(target)}"
        for match in re.finditer(r"\[[^\]]+\]\(([^)]+)\)", text):
            link = match.group(1).strip()
            if link.startswith(("http://", "https://", "#")):
                continue
            target_part = link.split("#", 1)[0]
            if not target_part:
                continue
            resolved = (doc.parent / target_part).resolve()
            assert resolved.is_relative_to(target.resolve()), link
            assert resolved.exists(), f"Broken link {link} in {doc.relative_to(target)}"

    prettier = PROJECT_ROOT / "frontend/node_modules/.bin/prettier"
    if prettier.is_file() and shutil.which("node") is not None:
        declared_node = (PROJECT_ROOT / ".node-version").read_text(encoding="utf-8").strip()
        declared_parts = tuple(int(part) for part in declared_node.split(".")[:3])
        probe = subprocess.run(
            ["node", "--version"], capture_output=True, text=True, check=False, timeout=5
        )
        version_match = re.search(r"v?(\d+)\.(\d+)\.(\d+)", probe.stdout)
        actual_parts = (
            tuple(int(part) for part in version_match.groups())
            if probe.returncode == 0 and version_match is not None
            else None
        )
        if (
            actual_parts is not None
            and actual_parts[0] == declared_parts[0]
            and actual_parts >= declared_parts
        ):
            docs_to_check = [str(target / "README.md"), str(target / "AGENTS.md")]
            docs_to_check.extend(str(path) for path in sorted((target / "docs").glob("*.md")))
            docs_to_check.append(str(target / "backend/AGENTS.md"))
            docs_to_check.append(str(target / "backend/migrations/AGENTS.md"))
            docs_to_check.append(str(target / "frontend/AGENTS.md"))
            check = subprocess.run(
                [
                    str(prettier),
                    "--config",
                    str(PROJECT_ROOT / ".prettierrc.toml"),
                    "--check",
                    *docs_to_check,
                ],
                cwd=target,
                capture_output=True,
                text=True,
                timeout=30,
            )
            assert check.returncode == 0, check.stdout + check.stderr


def test_non_git_template_does_not_inherit_outer_git_repository(tmp_path: Path) -> None:
    if shutil.which("git") is None:
        pytest.skip("git is required to test outer repository isolation")
    subprocess.run(["git", "init", "--quiet"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "commit", "--allow-empty", "-m", "outer commit"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
    )

    template = stage_scaffold_template(tmp_path / "nested/template")
    target = tmp_path / "generated"
    result = run_creator(
        template / "scripts/create-project.sh",
        tmp_path,
        arguments(target, "non-git-app", "18125"),
    )
    assert result.returncode == 0, result.stdout + result.stderr

    provenance = json.loads((target / ".scaffold.json").read_text(encoding="utf-8"))
    assert provenance["template_commit"] is None
    assert provenance["template_dirty"] is None
    history_text = (target / "docs/history.md").read_text(encoding="utf-8")
    assert "未纳入 Git 版本控制" in history_text


def test_broken_scaffold_only_marker_is_rejected_without_leaving_target(tmp_path: Path) -> None:
    template = stage_scaffold_template(tmp_path / "template")
    readme = template / "README.md"
    readme.write_text(
        readme.read_text(encoding="utf-8") + "\n<!-- scaffold-only:start -->\nunclosed\n",
        encoding="utf-8",
    )
    target = tmp_path / "broken-marker"
    result = run_creator(
        template / "scripts/create-project.sh",
        tmp_path,
        arguments(target, "broken-app", "18126"),
    )
    assert result.returncode == 1
    assert "scaffold-only" in result.stderr
    assert not target.exists()
