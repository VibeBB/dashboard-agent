#!/usr/bin/env python3
"""Reject direct writes to generated dashboard applications and reports."""

from __future__ import annotations

import json
import os
import shlex
import sys
from pathlib import Path
from typing import cast

PATH_KEYS = ("path", "file_path", "paths", "target_file", "new_path")
PATCH_PREFIXES = ("*** Update File:", "*** Add File:", "*** Delete File:", "*** Move to:")
WRITE_TOOLS = {"file_editor", "apply_patch"}
READ_ACTIONS = {"view", "read", "undo_edit"}
WRITE_ACTIONS = {"create", "str_replace", "insert", "edit", "write"}


def _strings(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        mapping = cast(dict[str, object], value)
        return [item for child in mapping.values() for item in _strings(child)]
    if isinstance(value, list):
        sequence = cast(list[object], value)
        return [item for child in sequence for item in _strings(child)]
    return []


def _is_tauri_generated_state(parts: list[str]) -> bool:
    if ".." in parts:
        return False
    for out_index, part in enumerate(parts):
        if part != "out":
            continue
        for index in range(out_index + 1, len(parts) - 2):
            if parts[index : index + 3] == ["tauri", "src-tauri", "gen"]:
                return True
    return False


def _owns_liaison_response(value: str, root: Path) -> bool:
    path = Path(value.replace("\\", "/"))
    if path.parent.name != "liaison" or not path.name.endswith(".ux-response.json"):
        return False
    stem = path.name.removesuffix(".ux-response.json")
    for candidate, field in (
        (path.with_name(f"{stem}.ux-request.json"), "target_agent"),
        (path, "responder"),
    ):
        try:
            candidate = (root / candidate).resolve()
            candidate.relative_to(root.resolve())
            envelope: object = json.loads(candidate.read_text(encoding="utf-8"))
        except (OSError, ValueError, RuntimeError):
            continue
        if isinstance(envelope, dict):
            owner = cast(dict[str, object], envelope).get(field)
            if isinstance(owner, str):
                return owner == "dashboard"
    return False


def is_protected(value: str, root: Path | None = None) -> bool:
    normalized = value.replace("\\", "/").lower().split("#", 1)[0]
    parts = [part for part in normalized.split("/") if part not in ("", ".")]
    name = parts[-1] if parts else ""
    root = root or Path.cwd()
    path = Path(os.path.normpath(root / value.replace("\\", "/").split("#", 1)[0]))
    if _owns_liaison_response(value, root):
        return True
    if _is_tauri_generated_state(parts):
        return False
    if (path == root or root in path.parents) and (path / "dash-manifest.json").is_file():
        return True
    dashboard_output = False
    for parent in path.parents:
        if parent != root and root not in parent.parents:
            continue
        try:
            manifest: object = json.loads(
                (parent / "dash-manifest.json").read_text(encoding="utf-8")
            )
        except (OSError, ValueError):
            continue
        if isinstance(manifest, dict):
            files = cast(dict[str, object], manifest).get("files")
            if isinstance(files, dict) and path.relative_to(parent).as_posix() in files:
                dashboard_output = True
                break
    if path.parent.name.endswith(".screens") and name in {
        "desktop.png",
        "mobile.png",
        "servo.png",
        "screens.json",
    }:
        app_name = path.parent.name.removesuffix(".screens")
        dashboard_output |= (path.parent.parent / app_name / "dash-manifest.json").is_file()
    return (
        dashboard_output
        or name == "dashboard.config.json"
        or name == "dash-manifest.json"
        or (name.endswith(".dash-protocol.h") or name.endswith(".dash-protocol.json"))
        or name.endswith(".dash-report.json")
        or name.endswith(".dash-report.md")
        or name.endswith(".dash-webmcp.json")
        or name.endswith(".dash-request.json")
        or name.endswith(".servo-smoke.log")
        or (name.endswith(".jsonl") and parts[-3:-1] == ["observations", "dashboard"])
        or (name == "records-status.json" and parts[-3:-1] == ["observations", "dashboard"])
        or parts[-3:] == ["intake", "attachments", "manifest.jsonl"]
    )


def _paths(tool_input: dict[str, object], tool_name: str) -> list[str]:
    found = [value for key in PATH_KEYS for value in _strings(tool_input.get(key))]
    patch = tool_input.get("patch")
    if tool_name == "apply_patch" and isinstance(patch, str):
        for line in patch.splitlines():
            for prefix in PATCH_PREFIXES:
                if line.startswith(prefix):
                    found.append(line[len(prefix) :].strip())
                    break
    return found


def _terminal_target(command: str, root: Path) -> str | None:
    try:
        tokens = shlex.split(command)
    except ValueError:
        return None
    for index, token in enumerate(tokens[:-1]):
        if token in {">", ">>", "2>", "2>>", "&>"} and is_protected(tokens[index + 1], root):
            return tokens[index + 1]
    for index, token in enumerate(tokens):
        name = token.rsplit("/", 1)[-1]
        if name in {"cp", "mv", "install", "rsync"} and tokens[index + 1 :]:
            target = tokens[-1]
            if is_protected(target, root):
                return target
        if name in {"tee", "touch", "rm", "truncate"}:
            for operand in tokens[index + 1 :]:
                if not operand.startswith("-") and is_protected(operand, root):
                    return operand
    return None


def main() -> int:
    try:
        payload: object = json.load(sys.stdin)
    except (json.JSONDecodeError, OSError) as exc:
        print(f"invalid hook input: {exc}", file=sys.stderr)
        return 2
    if not isinstance(payload, dict):
        return 0
    payload = cast(dict[str, object], payload)
    name = payload.get("tool_name")
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return 0
    tool_input = cast(dict[str, object], tool_input)
    action = tool_input.get("command") or tool_input.get("action")
    if name == "file_editor" and isinstance(action, str) and action in READ_ACTIONS:
        return 0
    root = Path(
        str(payload.get("working_dir") or os.environ.get("OPENHANDS_PROJECT_DIR") or ".")
    ).resolve()
    paths = _paths(tool_input, str(name))
    if (
        name in WRITE_TOOLS
        and any(is_protected(path, root) for path in paths)
        and (
            name == "apply_patch"
            or action in WRITE_ACTIONS
            or any(key in tool_input for key in ("file_text", "new_str", "content", "insert_text"))
        )
    ):
        print(f"generated dashboard artifact is read-only: {paths[0]}", file=sys.stderr)
        return 2
    command = tool_input.get("command")
    if name == "terminal" and isinstance(command, str):
        target = _terminal_target(command, root)
        if target:
            print(f"generated dashboard artifact is read-only: {target}", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
