from __future__ import annotations

import json
import re
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import cast

import pytest

from dashboard import doctor

ROOT = Path(__file__).resolve().parents[1]
RUNTIME_PACKAGES = {
    "typescript": "typescript",
    "esbuild": "esbuild",
    "playwright": "@playwright/test",
}


def _capture_checks(
    monkeypatch: pytest.MonkeyPatch, root: Path, *, run_probes: bool
) -> tuple[dict[str, doctor.ToolCheck], dict[str, str | None]]:
    expected_versions: dict[str, str | None] = {}
    probe_attribute = "_probe"
    original_probe = cast(Callable[..., doctor.ToolCheck], getattr(doctor, probe_attribute))

    def capture(
        name: str,
        argv: list[str],
        *,
        required: bool,
        expected: str | None = None,
    ) -> doctor.ToolCheck:
        if name in RUNTIME_PACKAGES:
            expected_versions[name] = expected
            if run_probes:
                return original_probe(name, argv, required=required, expected=expected)
        return doctor.ToolCheck(name=name, status="ok")

    monkeypatch.setattr(doctor, "__file__", str(root / "src" / "dashboard" / "doctor.py"))
    monkeypatch.setattr(doctor, "_probe", capture)
    checks = {check.name: check for check in doctor.checks()}
    return checks, expected_versions


def test_doctor_expectations_match_runtime_package_pins(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    package = cast(
        dict[str, object],
        json.loads((ROOT / "runtime" / "package.json").read_text(encoding="utf-8")),
    )
    dev_dependencies = cast(dict[str, object], package["devDependencies"])
    expected = {
        "typescript": dev_dependencies["typescript"],
        "esbuild": dev_dependencies["esbuild"],
        "playwright": dev_dependencies["@playwright/test"],
    }
    checks, expected_versions = _capture_checks(monkeypatch, ROOT, run_probes=False)

    assert expected_versions == expected
    assert all(checks[name].status == "ok" for name in RUNTIME_PACKAGES)


def test_doctor_uv_expectation_matches_pyproject_required_version(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, str | None] = {}

    def capture(
        name: str,
        argv: list[str],
        *,
        required: bool,
        expected: str | None = None,
    ) -> doctor.ToolCheck:
        if name == "uv":
            captured[name] = expected
        return doctor.ToolCheck(name=name, status="ok")

    monkeypatch.setattr(doctor, "__file__", str(ROOT / "src" / "dashboard" / "doctor.py"))
    monkeypatch.setattr(doctor, "_probe", capture)
    doctor.checks()

    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    required = cast(dict[str, object], cast(dict[str, object], pyproject["tool"])["uv"])[
        "required-version"
    ]
    assert captured["uv"] == cast(str, required).removeprefix("==")


def test_doctor_servo_expectation_matches_docker_pin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict[str, str | None] = {}

    def capture(
        name: str,
        argv: list[str],
        *,
        required: bool,
        expected: str | None = None,
    ) -> doctor.ToolCheck:
        if name == "servo":
            captured[name] = expected
        return doctor.ToolCheck(name=name, status="ok")

    monkeypatch.setattr(doctor, "_SERVO_IMAGE_VERSION_FILE", tmp_path / "missing")
    monkeypatch.setattr(doctor, "_SERVO_IMAGE_EXECUTABLE", tmp_path / "missing-servo")
    monkeypatch.delenv("SERVO_BIN", raising=False)
    monkeypatch.setattr(doctor, "__file__", str(ROOT / "src" / "dashboard" / "doctor.py"))
    monkeypatch.setattr(doctor, "_probe", capture)
    doctor.checks()

    dockerfile = (ROOT / "docker" / "dashboard-tools.Dockerfile").read_text(encoding="utf-8")
    match = re.search(r"^ARG SERVO_URL=.*/download/v([^/]+)/", dockerfile, re.MULTILINE)
    assert match is not None
    assert captured["servo"] == match.group(1)


def test_doctor_servo_expectation_prefers_image_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict[str, str | None] = {}

    def capture(
        name: str,
        argv: list[str],
        *,
        required: bool,
        expected: str | None = None,
    ) -> doctor.ToolCheck:
        if name == "servo":
            captured[name] = expected
        return doctor.ToolCheck(name=name, status="ok")

    version_file = tmp_path / "VERSION"
    version_file.write_text("0.8.0\n", encoding="utf-8")
    monkeypatch.setattr(doctor, "_SERVO_IMAGE_VERSION_FILE", version_file)
    monkeypatch.setattr(doctor, "__file__", str(ROOT / "src" / "dashboard" / "doctor.py"))
    monkeypatch.setattr(doctor, "_probe", capture)
    doctor.checks()

    assert captured["servo"] == "0.8.0"


def test_doctor_emsdk_expectation_prefers_image_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict[str, str | None] = {}

    def capture(
        name: str,
        argv: list[str],
        *,
        required: bool,
        expected: str | None = None,
    ) -> doctor.ToolCheck:
        if name == "emcc":
            captured[name] = expected
        return doctor.ToolCheck(name=name, status="ok")

    version_file = tmp_path / "emscripten-version.txt"
    version_file.write_text('"7.0.3"\n', encoding="utf-8")
    monkeypatch.setattr(doctor, "_EMSDK_IMAGE_VERSION_FILE", version_file)
    monkeypatch.setattr(doctor, "__file__", str(ROOT / "src" / "dashboard" / "doctor.py"))
    monkeypatch.setattr(doctor, "_probe", capture)
    doctor.checks()

    assert captured["emcc"] == "7.0.3"


def test_doctor_servo_legacy_image_without_version_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict[str, str | None] = {}

    def capture(
        name: str,
        argv: list[str],
        *,
        required: bool,
        expected: str | None = None,
    ) -> doctor.ToolCheck:
        if name == "servo":
            captured[name] = expected
        return doctor.ToolCheck(name=name, status="ok")

    legacy_executable = tmp_path / "servoshell"
    legacy_executable.write_text("", encoding="utf-8")
    monkeypatch.setattr(doctor, "_SERVO_IMAGE_VERSION_FILE", tmp_path / "missing")
    monkeypatch.setattr(doctor, "_SERVO_IMAGE_EXECUTABLE", legacy_executable)
    monkeypatch.setattr(doctor, "__file__", str(ROOT / "src" / "dashboard" / "doctor.py"))
    monkeypatch.setattr(doctor, "_probe", capture)
    doctor.checks()

    assert captured["servo"] is None


def test_doctor_servo_host_servo_bin_does_not_skip_pin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict[str, str | None] = {}

    def capture(
        name: str,
        argv: list[str],
        *,
        required: bool,
        expected: str | None = None,
    ) -> doctor.ToolCheck:
        if name == "servo":
            captured[name] = expected
        return doctor.ToolCheck(name=name, status="ok")

    host_executable = tmp_path / "host-servoshell"
    host_executable.write_text("", encoding="utf-8")
    monkeypatch.setenv("SERVO_BIN", str(host_executable))
    monkeypatch.setattr(doctor, "_SERVO_IMAGE_VERSION_FILE", tmp_path / "missing")
    monkeypatch.setattr(doctor, "_SERVO_IMAGE_EXECUTABLE", tmp_path / "missing-servo")
    monkeypatch.setattr(doctor, "__file__", str(ROOT / "src" / "dashboard" / "doctor.py"))
    monkeypatch.setattr(doctor, "_probe", capture)
    doctor.checks()

    dockerfile = (ROOT / "docker" / "dashboard-tools.Dockerfile").read_text(encoding="utf-8")
    match = re.search(r"^ARG SERVO_URL=.*/download/v([^/]+)/", dockerfile, re.MULTILINE)
    assert match is not None
    assert captured["servo"] == match.group(1)


def test_runtime_version_prefers_dev_dependencies_and_falls_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    package_path = runtime / "package.json"
    package_path.write_text(
        json.dumps(
            {
                "devDependencies": {"typescript": "dev-pin"},
                "dependencies": {"typescript": "runtime-pin", "esbuild": "0.28.2"},
            }
        ),
        encoding="utf-8",
    )
    _, expected_versions = _capture_checks(monkeypatch, tmp_path, run_probes=False)

    assert expected_versions == {
        "typescript": "dev-pin",
        "esbuild": "0.28.2",
        "playwright": "",
    }


@pytest.mark.parametrize(
    ("package_data", "missing_tools"),
    [
        (None, set(RUNTIME_PACKAGES)),
        ({"devDependencies": {"typescript": "7.1.0", "esbuild": "0.28.2"}}, {"playwright"}),
        ("{invalid", set(RUNTIME_PACKAGES)),
    ],
    ids=["missing-package-json", "missing-pin", "unreadable-package-json"],
)
def test_missing_runtime_pins_fail_closed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    package_data: dict[str, object] | str | None,
    missing_tools: set[str],
) -> None:
    if package_data is not None:
        runtime = tmp_path / "runtime"
        runtime.mkdir()
        content = package_data if isinstance(package_data, str) else json.dumps(package_data)
        (runtime / "package.json").write_text(content, encoding="utf-8")

    checks, expected_versions = _capture_checks(monkeypatch, tmp_path, run_probes=True)

    for name in missing_tools:
        assert expected_versions[name] == ""
        assert checks[name].status == "fail"
