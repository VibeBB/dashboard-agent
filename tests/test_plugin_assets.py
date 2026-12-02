from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from plugins.dashboard.hooks.scripts.protect_generated import is_protected
from plugins.dashboard.hooks.scripts.safety_rail import evaluate

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/dashboard"


def test_plugin_assets_have_expected_manifest_and_entry_points() -> None:
    manifest = json.loads((PLUGIN / ".plugin/plugin.json").read_text(encoding="utf-8"))
    hooks = json.loads((PLUGIN / "hooks/hooks.json").read_text(encoding="utf-8"))
    mcp = json.loads((PLUGIN / ".mcp.json").read_text(encoding="utf-8"))

    assert manifest["name"] == "dashboard"
    assert set(mcp["mcpServers"]) == {"dashboard"}
    assert set(hooks) == {
        "session_start",
        "user_prompt_submit",
        "pre_tool_use",
        "post_tool_use",
        "stop",
    }
    assert {path.stem for path in (PLUGIN / "agents").glob("*.md")} == {
        "dashboard-architect",
        "dashboard-developer",
        "dashboard-blind-review",
        "dashboard-review",
    }
    assert {path.stem for path in (PLUGIN / "commands").glob("*.md")} == {
        "design",
        "doctor",
        "gates",
        "generate",
        "screenshot",
        "smoke",
    }
    assert {path.parent.name for path in (PLUGIN / "skills").glob("*/SKILL.md")} == {
        "dashboard-contract",
        "dashboard-contract-rules",
        "dashboard-out-rules",
        "dashboard-platform-matrix",
        "dashboard-tauri",
        "dashboard-protocol",
        "dashboard-servo",
        "dashboard-sibling-cooperation",
        "dashboard-transports",
        "dashboard-wasm",
        "dashboard-webmcp",
        "dashboard-workflow",
    }


def test_generated_artifacts_are_protected(tmp_path: Path) -> None:
    app = tmp_path / "examples/smart-kettle/out/smart-kettle"
    app.mkdir(parents=True)
    (app / "dash-manifest.json").write_text('{"files":{"index.html":"hash"}}', encoding="utf-8")
    rendered = tmp_path / "out/smart-kettle"
    rendered.mkdir(parents=True)
    (rendered / "dash-manifest.json").touch()
    liaison = tmp_path / "liaison"
    liaison.mkdir()
    (liaison / "example.ux-request.json").write_text(
        '{"target_agent": "dashboard"}', encoding="utf-8"
    )
    for path in (
        "examples/smart-kettle/out/smart-kettle/index.html",
        "out/smart-kettle.screens/desktop.png",
        "out/dashboard.config.json",
        "examples/kettle/kettle.dash-protocol.h",
        "examples/kettle/kettle.dash-protocol.json",
        "examples/kettle/kettle.dash-report.json",
        "observations/dashboard/image-observations.jsonl",
        "observations/dashboard/vision-tool-events.jsonl",
        "observations/dashboard/decisions.jsonl",
        "observations/dashboard/impressions.jsonl",
        "observations/dashboard/vision-reviews.jsonl",
        "observations/dashboard/records-status.json",
        "liaison/example.ux-response.json",
        "intake/attachments/manifest.jsonl",
    ):
        assert is_protected(path, tmp_path)
    assert not is_protected("examples/smart-kettle/smart-kettle.dash.json")
    assert not is_protected("observations/wire/records-status.json")
    assert not is_protected("other/example.ux-response.json")
    assert not is_protected("out/wire/index.html")
    assert not is_protected("examples/smart-kettle/out/smart-kettle/bom.csv", tmp_path)
    assert not is_protected("out/beacon/beacon.cmf.md")
    assert not is_protected("out/beacon/ux-report.json")
    assert not is_protected("out/circuit/board.kicad_sch")
    assert not is_protected("wire/out/design-report.json")
    assert not is_protected("wire/out/bom.csv")
    mkdir_result = subprocess.run(
        [sys.executable, str(PLUGIN / "hooks/scripts/protect_generated.py")],
        input=json.dumps(
            {"tool_name": "terminal", "tool_input": {"command": "mkdir -p out/beacon"}}
        ),
        text=True,
        capture_output=True,
        check=False,
    )
    assert mkdir_result.returncode == 0


def test_liaison_responses_are_protected_only_in_liaison_directories(tmp_path: Path) -> None:
    for folder in ("liaison", "nested/liaison", "requests"):
        directory = tmp_path / folder
        directory.mkdir(parents=True)
        (directory / "request-id.ux-request.json").write_text(
            '{"target_agent": "dashboard"}', encoding="utf-8"
        )
        assert is_protected(f"{folder}/request-id.ux-response.json", tmp_path) == (
            directory.name == "liaison"
        )


def test_generated_guard_respects_read_only_editor_command_with_optional_fields(
    tmp_path: Path,
) -> None:
    liaison = tmp_path / "liaison"
    liaison.mkdir()
    for owner in ("dashboard", "mech"):
        (liaison / f"beacon-{owner}.ux-request.json").write_text(
            json.dumps({"target_agent": owner}), encoding="utf-8"
        )
    for owner, action, expected in (
        ("dashboard", "view", 0),
        ("dashboard", "undo_edit", 0),
        ("dashboard", "str_replace", 2),
        ("mech", "view", 0),
        ("mech", "read", 0),
        ("mech", "str_replace", 0),
    ):
        result = subprocess.run(
            [sys.executable, str(PLUGIN / "hooks/scripts/protect_generated.py")],
            input=json.dumps(
                {
                    "working_dir": str(tmp_path),
                    "tool_name": "file_editor",
                    "tool_input": {
                        "command": action,
                        "path": f"liaison/beacon-{owner}.ux-response.json",
                        "new_str": None,
                    },
                }
            ),
            text=True,
            capture_output=True,
            check=False,
        )
        assert result.returncode == expected, result.stderr


def test_generated_app_directory_is_protected(tmp_path: Path) -> None:
    app = tmp_path / "out/app"
    app.mkdir(parents=True)
    (app / "dash-manifest.json").write_text('{"files": {}}', encoding="utf-8")
    assert is_protected("out/app", tmp_path)
    assert not is_protected("out/sister", tmp_path)


def test_tauri_generated_platform_projects_are_user_owned(tmp_path: Path) -> None:
    app = tmp_path / "examples/smart-kettle/out/smart-kettle"
    app.mkdir(parents=True)
    (app / "dash-manifest.json").write_text(
        '{"files":{"tauri/src-tauri/Cargo.toml":"hash"}}', encoding="utf-8"
    )
    assert not is_protected(
        "examples/smart-kettle/out/smart-kettle/tauri/src-tauri/gen/android/device_filter.xml",
        tmp_path,
    )
    assert is_protected(
        "examples/smart-kettle/out/smart-kettle/tauri/src-tauri/Cargo.toml", tmp_path
    )
    assert is_protected(
        "examples/smart-kettle/out/smart-kettle/tauri/src-tauri/gen/../Cargo.toml", tmp_path
    )
    assert not is_protected(
        "examples/smart-kettle/out/smart-kettle/tauri/src-tauri/gen/../../Cargo.toml", tmp_path
    )


def test_safety_rail_blocks_destructive_git_operations() -> None:
    assert evaluate("git reset --hard") is not None
    assert evaluate("git add .") is not None
    assert evaluate("git push --force feature") is not None
    assert evaluate("git push origin main") is not None
    assert evaluate("git status --short") is None
