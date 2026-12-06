from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from pathlib import Path
from subprocess import CompletedProcess
from typing import Any

import pytest

from dashboard import generate as generation
from dashboard import mcp_server
from dashboard._envelope import sidecar_path, write_envelope
from dashboard.contract import load_contract
from dashboard.factory import load_factory
from dashboard.gates import run_gates
from dashboard.generate import build_config, generate

EXAMPLE = Path(__file__).parents[1] / "examples" / "smart-kettle" / "smart-kettle.dash.json"
SPEC = Path(__file__).parent / "fixtures" / "prodeng" / "factory-test-spec.json"


def _contract(tmp_path: Path, transport: str = "kettle-serial", **spec_changes: Any) -> Path:
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    spec.update(spec_changes)
    raw = json.dumps(spec).encode()
    (tmp_path / "factory-test-spec.json").write_bytes(raw)
    write_envelope(tmp_path / "factory-test-spec.json", "prodeng", [], tmp_path)
    data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    data["factory"] = {
        "spec": "factory-test-spec.json",
        "spec_sha256": hashlib.sha256(raw).hexdigest(),
        "transport": transport,
    }
    (tmp_path / "firmware").symlink_to(EXAMPLE.parent / "firmware")
    path = tmp_path / "smart-kettle.dash.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def _factory(path: Path) -> tuple[str, str]:
    report = run_gates(path, path.parent / "out")
    check = next(item for item in report.checks if item.id == "factory.spec")
    return check.status, "; ".join(check.evidence) + (check.detail or "")


def test_without_factory_view_is_not_applicable(tmp_path: Path) -> None:
    report = run_gates(EXAMPLE, tmp_path)
    assert next(c for c in report.checks if c.id == "factory.spec").status == "not_applicable"


def test_pinned_uart_spec_on_web_serial_passes(tmp_path: Path) -> None:
    assert _factory(_contract(tmp_path))[0] == "pass"


def test_mcp_factory_generation_reads_provenance_in_selected_workspace(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OPENHANDS_PROJECT_DIR", str(tmp_path))
    is_file = Path.is_file

    def bundle_exists(path: Path) -> bool:
        return path.name == "esbuild" or is_file(path)

    def bundle(args: Sequence[str | Path], **_kwargs: Any) -> CompletedProcess[str]:
        output = next(
            str(arg).removeprefix("--outfile=") for arg in args if str(arg).startswith("--outfile=")
        )
        Path(output).write_text("export {};", encoding="utf-8")
        return CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(Path, "is_file", bundle_exists)
    monkeypatch.setattr(generation.subprocess, "run", bundle)
    selected = tmp_path / "selected"
    selected.mkdir()
    path = _contract(selected)
    spec = selected / "factory-test-spec.json"
    write_envelope(spec, "prodeng", [path], selected)
    installed = selected / "out/smart-kettle/tauri/node_modules/.bin"
    installed.mkdir(parents=True)
    (installed / "vite").symlink_to(tmp_path / "vite")
    payload = mcp_server.dispatch(
        "dashboard_generate", {"workspace": str(selected), "contract_path": path.name}
    )
    assert payload["verdict"] == "pass", payload
    config = selected / "out/smart-kettle/dashboard.config.json"
    assert json.loads(config.read_text(encoding="utf-8"))["factory"]["transport"] == "kettle-serial"
    assert not (tmp_path / "out").exists()


def test_changed_or_missing_spec_fails(tmp_path: Path) -> None:
    path = _contract(tmp_path)
    spec = tmp_path / "factory-test-spec.json"
    spec.write_text(spec.read_text(encoding="utf-8") + " ", encoding="utf-8")
    assert _factory(path)[0] == "fail"
    assert "sha256 mismatch" in _factory(path)[1]
    spec.unlink()
    assert "file not found" in _factory(path)[1]


@pytest.mark.parametrize(
    ("transport", "changes", "problem"),
    [
        ("kettle-ble", {}, "must be a declared web_serial"),
        ("kettle-tauri-serial", {}, "must be a declared web_serial"),
        ("kettle-serial", {"interface": {"transport": "ble", "settings": ""}}, "uart only"),
        (
            "kettle-serial",
            {"interface": {"transport": "uart", "settings": "9600 baud, 8N1"}},
            "spec baud 9600",
        ),
        ("kettle-serial", {"interface": {"transport": "uart", "settings": "8N1"}}, "no baud"),
        ("kettle-serial", {"declared": False}, "declares no factory"),
        ("kettle-serial", {"commands": []}, "lists no commands"),
        ("kettle-serial", {"commands": [{"id": "TC-01", "timeout_ms": 0}]}, "malformed"),
    ],
)
def test_unusable_spec_fails(
    tmp_path: Path, transport: str, changes: dict[str, Any], problem: str
) -> None:
    status, detail = _factory(_contract(tmp_path, transport, **changes))
    assert status == "fail"
    assert problem in detail


@pytest.mark.parametrize(("timeout_ms", "status"), [(-1, "fail"), (0, "fail"), (1, "pass")])
def test_command_timeout_must_be_positive(tmp_path: Path, timeout_ms: int, status: str) -> None:
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    commands = [{**spec["commands"][0], "timeout_ms": timeout_ms}]
    assert _factory(_contract(tmp_path, commands=commands))[0] == status


def test_config_embeds_the_commands_and_generate_refuses_a_broken_spec(tmp_path: Path) -> None:
    path = _contract(tmp_path)
    contract = load_contract(path)
    factory, problems = load_factory(contract, path)
    assert problems == []
    config: dict[str, Any] = build_config(contract, "0" * 64, factory=factory)
    assert config["factory"]["transport"] == "kettle-serial"
    assert [item["id"] for item in config["factory"]["commands"]] == ["TC-01", "TC-02"]
    (tmp_path / "factory-test-spec.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="factory spec unusable"):
        generate(path, tmp_path / "out")


def test_spec_provenance_missing_or_foreign_fails(tmp_path: Path) -> None:
    path = _contract(tmp_path)
    sidecar = sidecar_path(tmp_path / "factory-test-spec.json")
    body = json.loads(sidecar.read_text(encoding="utf-8"))
    sidecar.write_text(json.dumps(body | {"producer": "firmware"}), encoding="utf-8")
    status, detail = _factory(path)
    assert status == "fail" and "provenance fail" in detail
    sidecar.unlink()
    status, detail = _factory(path)
    assert status == "fail" and "provenance unknown" in detail
