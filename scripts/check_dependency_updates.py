#!/usr/bin/env python3
"""Report updates across dashboard Python, image, runtime, and scaffold pins.

Surfaces include `git clone --branch` pins inside workflows (e.g. the
pinned CISOfy/lynis checkout in container-audit.yml) and `npm install`
pins vendored inside Dockerfiles (e.g. the source-map-js upgrade layered
onto the vendored emsdk toolchain).
"""

from __future__ import annotations

import argparse
import fnmatch
import io
import json
import re
import subprocess
import sys
import tarfile
import tomllib
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from datetime import date
from pathlib import Path
from typing import Any, cast
from urllib.parse import quote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
HTTP_TIMEOUT_SECONDS = 30
SUBPROCESS_TIMEOUT_SECONDS = 120
DEPENDENCY_SURFACES = {
    "pypi",
    "pypi-lock",
    "uv",
    "npm",
    "tauri-scaffold",
    "github-actions",
    "git-clone",
    "docker-arg",
    "docker-base",
    "docker-npm",
    "servo",
    "workflow-download",
    "python-version",
    "bundled",
}
FetchJson = Callable[[str], Any]
ListRemoteTags = Callable[[str], list[str]]
RunUv = Callable[[list[str], Path], str]


@dataclass(frozen=True)
class DependencyStatus:
    surface: str
    name: str
    current: str
    latest: str
    source: str
    outdated: bool
    note: str = ""
    deferred: bool = False
    fetch_failed: bool = False


@dataclass(frozen=True)
class DependencyDeferral:
    surface: str
    name: str
    latest: str
    review_by: date
    reason: str


def _default_fetch_json(url: str) -> Any:
    request = Request(url, headers={"User-Agent": "dashboard-agent-dependency-check"})
    with urlopen(request, timeout=HTTP_TIMEOUT_SECONDS) as response:
        return json.loads(response.read().decode("utf-8"))


def _default_list_remote_tags(url: str) -> list[str]:
    result = subprocess.run(
        ["git", "ls-remote", "--tags", url],
        capture_output=True,
        text=True,
        check=True,
        timeout=SUBPROCESS_TIMEOUT_SECONDS,
    )
    tags: list[str] = []
    for line in result.stdout.splitlines():
        ref = line.split("\t")[-1]
        if ref.endswith("^{}"):
            continue
        if ref.startswith("refs/tags/"):
            tags.append(ref.removeprefix("refs/tags/"))
    return tags


def _default_run_uv(command: list[str], cwd: Path) -> str:
    result = subprocess.run(
        command,
        cwd=cwd,
        capture_output=True,
        text=True,
        check=True,
        timeout=SUBPROCESS_TIMEOUT_SECONDS,
    )
    return result.stdout + result.stderr


def _dict(value: Any, message: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(message)
    return cast(dict[str, Any], value)


def _normalize_name(value: str) -> str:
    return re.sub(r"[-_.]+", "-", value).lower()


def _latest_json_value(fetch_json: FetchJson, url: str, *path: str) -> str | None:
    try:
        value: Any = fetch_json(url)
        for key in path:
            if not isinstance(value, dict):
                return None
            value = cast(dict[str, Any], value).get(key)
        return value if isinstance(value, str) and value else None
    except (OSError, ValueError):
        return None


def _project_data(root: Path) -> dict[str, Any]:
    with (root / "pyproject.toml").open("rb") as stream:
        return _dict(tomllib.load(stream), "pyproject.toml is not an object")


def _lock_versions(root: Path) -> dict[str, str]:
    with (root / "uv.lock").open("rb") as stream:
        payload = _dict(tomllib.load(stream), "uv.lock is not an object")
    packages = payload.get("package")
    if not isinstance(packages, list):
        raise ValueError("uv.lock has no package entries")
    versions: dict[str, str] = {}
    for item in cast(list[Any], packages):
        package = _dict(item, "uv.lock package entry is malformed")
        name = package.get("name")
        version = package.get("version")
        if isinstance(name, str) and isinstance(version, str):
            versions[_normalize_name(name)] = version
    return versions


def _direct_python_names(data: dict[str, Any]) -> list[str]:
    project = _dict(data.get("project"), "pyproject.toml has no [project]")
    raw_dependencies: list[Any] = []
    dependencies = project.get("dependencies", [])
    if isinstance(dependencies, list):
        raw_dependencies.extend(cast(list[Any], dependencies))
    optional = project.get("optional-dependencies", {})
    if isinstance(optional, dict):
        for group in cast(dict[str, Any], optional).values():
            if isinstance(group, list):
                raw_dependencies.extend(cast(list[Any], group))
    groups = data.get("dependency-groups", {})
    if isinstance(groups, dict):
        for group in cast(dict[str, Any], groups).values():
            if isinstance(group, list):
                raw_dependencies.extend(cast(list[Any], group))
    names: list[str] = []
    for raw in raw_dependencies:
        if not isinstance(raw, str):
            continue
        match = re.match(r"^([A-Za-z0-9_.-]+)", raw.strip())
        if match is not None:
            name = _normalize_name(match.group(1))
            if name not in names:
                names.append(name)
    return names


def _pypi_statuses(root: Path, fetch_json: FetchJson) -> list[DependencyStatus]:
    project = _project_data(root)
    versions = _lock_versions(root)
    tool = project.get("tool", {})
    tool_data = cast(dict[str, Any], tool) if isinstance(tool, dict) else {}
    uv_config = tool_data.get("uv", {})
    uv_data = cast(dict[str, Any], uv_config) if isinstance(uv_config, dict) else {}
    source_map = uv_data.get("sources", {})
    source_names: set[str] = set()
    if isinstance(source_map, dict):
        source_names = {_normalize_name(name) for name in cast(dict[str, Any], source_map)}
    statuses: list[DependencyStatus] = []
    for name in _direct_python_names(project):
        if name in source_names:
            continue
        current = versions.get(name, "?")
        latest = _latest_json_value(
            fetch_json, f"https://pypi.org/pypi/{name}/json", "info", "version"
        )
        statuses.append(
            DependencyStatus(
                "pypi",
                name,
                current,
                latest or "?",
                "pyproject.toml / uv.lock",
                latest is not None and current != latest,
                "" if latest is not None else "fetch failed",
                fetch_failed=latest is None,
            )
        )
    required = uv_data.get("required-version")
    if isinstance(required, str):
        current = required.removeprefix("==").removeprefix("v")
        latest = _latest_json_value(fetch_json, "https://pypi.org/pypi/uv/json", "info", "version")
        statuses.append(
            DependencyStatus(
                "uv",
                "uv",
                current,
                latest or "?",
                "pyproject.toml tool.uv.required-version",
                latest is not None and current != latest,
                "" if latest is not None else "fetch failed",
                fetch_failed=latest is None,
            )
        )
    return statuses


_YANKED_RE = re.compile(
    r"([A-Za-z0-9][A-Za-z0-9_.-]*)\s*"
    r"(?:==\s*([A-Za-z0-9_.+-]+)|([<>!=~]+[^\s,<>!=~)]+(?:,[<>!=~]+[^\s,<>!=~)]+)*))"
    r"\s+(?:was|were)\s+yanked"
)


def _yanked_lock_statuses(
    exc: BaseException,
    fetch_json: FetchJson,
) -> list[DependencyStatus]:
    """Return outdated rows when `uv lock --upgrade` fails due to a yanked package."""
    text = "\n".join(
        part
        for part in (
            str(exc),
            str(getattr(exc, "stdout", "") or ""),
            str(getattr(exc, "stderr", "") or ""),
        )
        if part
    )
    seen: set[tuple[str, str]] = set()
    statuses: list[DependencyStatus] = []
    for match in _YANKED_RE.finditer(text):
        pkg = match.group(1)
        yanked_ver = (match.group(2) or match.group(3) or "").strip()
        key = (pkg.lower(), yanked_ver)
        if key in seen:
            continue
        seen.add(key)
        latest = "?"
        try:
            payload: Any = fetch_json(f"https://pypi.org/pypi/{pkg}/json")
            info: Any = payload["info"]
            candidate: Any = info["version"]
            is_yanked = bool(info.get("yanked"))
            if (
                isinstance(candidate, str)
                and candidate
                and not is_yanked
                and candidate != yanked_ver
            ):
                latest = candidate
        except Exception:
            latest = "?"
        has_replacement = latest != "?"
        note = (
            "yanked on PyPI (uv lock); check constraints to unblock"
            if has_replacement
            else "yanked on PyPI (uv lock); no non-yanked release found"
        )
        statuses.append(
            DependencyStatus(
                "pypi-lock",
                pkg,
                yanked_ver,
                latest,
                "uv.lock",
                has_replacement,
                note,
                fetch_failed=not has_replacement,
            )
        )
    return statuses


def _uv_lock_statuses(
    root: Path,
    direct_names: set[str],
    run_uv: RunUv,
    fetch_json: FetchJson = _default_fetch_json,
) -> list[DependencyStatus]:
    try:
        output = run_uv(["uv", "lock", "--upgrade", "--dry-run"], root)
    except (RuntimeError, subprocess.CalledProcessError) as exc:
        yanked = _yanked_lock_statuses(exc, fetch_json)
        if yanked:
            return yanked
        raise
    patterns = (
        (re.compile(r"^Update (\S+) v(\S+) -> v(\S+)$"), "update"),
        (re.compile(r"^Add (\S+) v(\S+)$"), "add"),
        (re.compile(r"^Remove (\S+) v(\S+)$"), "remove"),
    )
    statuses: list[DependencyStatus] = []
    for line in output.splitlines():
        line = line.strip()
        for pattern, kind in patterns:
            match = pattern.fullmatch(line)
            if match is None:
                continue
            name, first, *rest = match.groups()
            if _normalize_name(name) in direct_names:
                break
            if kind == "update":
                current, latest, note = first, rest[0], ""
            elif kind == "add":
                current, latest, note = "-", first, "would be added"
            else:
                current, latest, note = first, "-", "would be removed"
            statuses.append(
                DependencyStatus(
                    "pypi-lock",
                    name,
                    current,
                    latest,
                    "uv.lock",
                    True,
                    note,
                )
            )
            break
    return statuses


def _npm_latest(fetch_json: FetchJson, name: str, current: str) -> str | None:
    encoded = quote(name, safe="@")
    try:
        payload = _dict(
            fetch_json(f"https://registry.npmjs.org/{encoded}"),
            f"npm registry response for {name} is malformed",
        )
        dist_tags = payload.get("dist-tags")
        if not isinstance(dist_tags, dict):
            return None
        tags = cast(dict[str, Any], dist_tags)
        next_tag = tags.get("next")
        preferred = "next" if "-" in current and isinstance(next_tag, str) else "latest"
        version = tags.get(preferred)
        return version if isinstance(version, str) and version else None
    except (OSError, ValueError):
        return None


def _exact_npm_pins(root: Path, rel: str) -> dict[str, str]:
    payload: Any = json.loads((root / rel).read_text(encoding="utf-8"))
    data = _dict(payload, f"{rel} is not an object")
    packages: dict[str, str] = {}
    for field in ("dependencies", "devDependencies"):
        section = data.get(field, {})
        if not isinstance(section, dict):
            continue
        for name, version in cast(dict[object, object], section).items():
            if isinstance(name, str) and isinstance(version, str):
                packages[name] = version
    return packages


def _npm_statuses(
    root: Path,
    rel: str,
    *,
    surface: str,
    fetch_json: FetchJson,
) -> list[DependencyStatus]:
    statuses: list[DependencyStatus] = []
    for name, current in sorted(_exact_npm_pins(root, rel).items()):
        exact = re.fullmatch(r"\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?", current) is not None
        latest = _npm_latest(fetch_json, name, current)
        if not exact:
            latest = latest or "?"
        statuses.append(
            DependencyStatus(
                surface,
                name,
                current,
                latest or "?",
                rel,
                (not exact) or (latest is not None and current != latest),
                "pin is not an exact version" if not exact else ("" if latest else "fetch failed"),
                fetch_failed=latest is None and exact,
            )
        )
    return statuses


def _tauri_statuses(
    root: Path, fetch_json: FetchJson, list_remote_tags: ListRemoteTags
) -> list[DependencyStatus]:
    source = (root / "src/dashboard/generate.py").read_text(encoding="utf-8")
    start = source.index("def build_tauri_scaffold")
    end = source.find("\ndef ", start + 1)
    section = source[start : end if end >= 0 else len(source)]
    npm_pins = dict(
        re.findall(r'"((?:@[A-Za-z0-9_.-]+/)?[A-Za-z0-9_.-]+)"\s*:\s*"(\d+\.\d+\.\d+)"', section)
    )
    npm_pins.update(
        re.findall(
            r'dependencies\["((?:@[A-Za-z0-9_.-]+/)?[A-Za-z0-9_.-]+)"\]\s*=\s*"(\d+\.\d+\.\d+)"',
            section,
        )
    )
    statuses: list[DependencyStatus] = []
    for name, current in sorted(npm_pins.items()):
        latest = _npm_latest(fetch_json, name, current)
        statuses.append(
            DependencyStatus(
                "tauri-scaffold",
                name,
                current,
                latest or "?",
                "src/dashboard/generate.py (generated package.json)",
                latest is not None and current != latest,
                "" if latest is not None else "fetch failed",
                fetch_failed=latest is None,
            )
        )
    crate_pins = dict(
        re.findall(
            r'([A-Za-z0-9_-]+)\s*=\s*\{\s*version\s*=\s*"=(\d+\.\d+\.\d+)"',
            section,
        )
    )
    for name, current in sorted(crate_pins.items()):
        latest = _latest_json_value(
            fetch_json,
            f"https://crates.io/api/v1/crates/{quote(name, safe='')}",
            "crate",
            "max_stable_version",
        )
        statuses.append(
            DependencyStatus(
                "tauri-scaffold",
                name,
                current,
                latest or "?",
                "src/dashboard/generate.py (generated Cargo.toml)",
                latest is not None and current != latest,
                "" if latest is not None else "fetch failed",
                fetch_failed=latest is None,
            )
        )
    rust_pin = re.search(r'channel = "(\d+\.\d+\.\d+)"', section)
    if rust_pin:
        current = rust_pin[1]
        latest_rust = _github_latest_tag("rust-lang/rust", list_remote_tags, stable_only=True)
        statuses.append(
            DependencyStatus(
                "tauri-scaffold",
                "rust",
                current,
                latest_rust or "?",
                "src/dashboard/generate.py (generated rust-toolchain.toml)",
                bool(latest_rust) and current != latest_rust,
                "" if latest_rust else "fetch failed",
                fetch_failed=not latest_rust,
            )
        )
    return statuses


_ACTION = re.compile(r"uses:\s*([\w.-]+/[\w.-]+(?:/[\w.-]+)*)@([0-9a-f]{40})(?:\s*#\s*(v[\w.-]+))?")
_GIT_CLONE = re.compile(
    r"git\s+clone[\s\S]{0,200}?--branch\s+(\S+)\s*(?:\\\s*\n\s*)?"
    r"\s*(https://github\.com/([\w.-]+/[\w.-]+))"
)


def _version_key(value: str) -> tuple[int, ...] | None:
    match = re.fullmatch(r"v?(\d+(?:\.\d+){0,3})(?:[-+].*)?", value)
    if match is None:
        return None
    return tuple(int(part) for part in match.group(1).split("."))


def _workflow_files(root: Path) -> list[Path]:
    workflows = sorted((root / ".github/workflows").glob("*.yml"))
    workflows.extend(sorted((root / ".github/workflows").glob("*.yaml")))
    return workflows


def _github_latest_tag(
    repo: str, list_remote_tags: ListRemoteTags, *, stable_only: bool = False
) -> str:
    try:
        tags = list_remote_tags(f"https://github.com/{repo}.git")
    except (OSError, subprocess.SubprocessError):
        return ""
    stable = [
        tag
        for tag in tags
        if _version_key(tag) is not None and (not stable_only or "-" not in tag.split("+", 1)[0])
    ]
    return max(stable, key=lambda tag: _version_key(tag) or (), default="")


def check_action_pins(root: Path, list_remote_tags: ListRemoteTags) -> list[DependencyStatus]:
    pins: dict[str, tuple[str, str | None]] = {}
    for workflow in _workflow_files(root):
        text = workflow.read_text(encoding="utf-8")
        for action, sha, version in _ACTION.findall(text):
            pins.setdefault(action, (sha, version or None))
    statuses: list[DependencyStatus] = []
    for action, (sha, current_tag) in sorted(pins.items()):
        # Subpath actions (github/codeql-action/upload-sarif) share the
        # version history of their parent repository.
        repo = "/".join(action.split("/")[:2])
        latest = _github_latest_tag(repo, list_remote_tags)
        current_key = _version_key(current_tag or "")
        latest_key = _version_key(latest)
        statuses.append(
            DependencyStatus(
                "github-actions",
                action,
                current_tag or sha,
                latest or "?",
                ".github/workflows",
                bool(current_key and latest_key and latest_key > current_key),
                "version tag comment missing"
                if latest and not current_tag
                else ("" if latest else "fetch failed"),
                fetch_failed=not latest,
            )
        )
    return statuses


def check_git_clones(
    root: Path, *, list_remote_tags: ListRemoteTags = _default_list_remote_tags
) -> list[DependencyStatus]:
    """`git clone --branch <ref> <github-url>` pins inside workflows
    (e.g. the pinned Lynis checkout in container-audit.yml)."""
    statuses: list[DependencyStatus] = []
    seen: set[tuple[str, str]] = set()
    for workflow in _workflow_files(root):
        for ref, _url, repo in _GIT_CLONE.findall(workflow.read_text(encoding="utf-8")):
            if (repo, ref) in seen:
                continue
            seen.add((repo, ref))
            latest = _github_latest_tag(repo, list_remote_tags)
            statuses.append(
                DependencyStatus(
                    "git-clone",
                    repo,
                    ref,
                    latest or "?",
                    workflow.name,
                    bool(latest) and latest != ref,
                    "" if latest else "fetch failed",
                    fetch_failed=not latest,
                )
            )
    return statuses


_GH_RELEASE_DOWNLOAD = re.compile(
    r"https://github\.com/([\w.-]+/[\w.-]+)/releases/download/(v\d+(?:\.\d+)+)/"
)
_WHEEL_PIN = re.compile(r"([\w.-]+?)-(\d+(?:\.\d+)+)-py3-none-[\w_]+\.whl")
_CHECKSUM_ECHO = re.compile(r'echo\s+"([0-9a-zA-Z]{8,128})\s+\$RUNNER_TEMP/\$([A-Za-z_]+)"')
_SHELL_VAR = re.compile(r'^\s*([A-Za-z_]+)=("[^"]*"|[^\s"]+)', re.MULTILINE)
_TRIVY_VERSION_INPUT = re.compile(r"^\s*version:\s*[\"']?(v\d+\.\d+\.\d+)", re.MULTILINE)


def _download_name(artifact: str) -> str:
    base = artifact.rsplit("/", 1)[-1]
    stem = re.sub(r"[-_]\d+(?:\.\d+)+.*$", "", base)
    return f"{stem or base} download checksum"


def check_workflow_downloads(
    root: Path,
    *,
    fetch_json: FetchJson = _default_fetch_json,
    list_remote_tags: ListRemoteTags = _default_list_remote_tags,
) -> list[DependencyStatus]:
    """Direct-download pins inside workflows: GitHub release tarballs
    (actionlint), sha256-verified PyPI wheels (zizmor), and `version:` tool
    inputs on aquasecurity actions."""
    statuses: list[DependencyStatus] = []
    gh_downloads: dict[str, str] = {}
    wheels: dict[str, str] = {}
    checksums: dict[str, str] = {}
    trivy_versions: dict[str, str] = {}
    for workflow in _workflow_files(root):
        text = workflow.read_text(encoding="utf-8")
        source = workflow.relative_to(root).as_posix()
        for repo, tag in _GH_RELEASE_DOWNLOAD.findall(text):
            gh_downloads.setdefault(repo, tag)
        for package, version in _WHEEL_PIN.findall(text):
            wheels.setdefault(package, version)
        variables = dict(_SHELL_VAR.findall(text))
        for checksum, var in _CHECKSUM_ECHO.findall(text):
            artifact = variables.get(var, var).strip('"')
            checksums.setdefault(artifact, checksum)
        if "aquasecurity/" in text:
            for version in _TRIVY_VERSION_INPUT.findall(text):
                trivy_versions.setdefault(version, source)
    for repo, current in sorted(gh_downloads.items()):
        latest = _github_latest_tag(repo, list_remote_tags)
        current_key = _version_key(current)
        latest_key = _version_key(latest)
        statuses.append(
            DependencyStatus(
                "workflow-download",
                repo,
                current,
                latest or "?",
                ".github/workflows (release download URL)",
                bool(current_key and latest_key and latest_key > current_key),
                "" if latest else "fetch failed",
                fetch_failed=not latest,
            )
        )
    for package, current in sorted(wheels.items()):
        latest = _latest_json_value(
            fetch_json, f"https://pypi.org/pypi/{package}/json", "info", "version"
        )
        current_key = _version_key(current)
        latest_key = _version_key(latest or "")
        statuses.append(
            DependencyStatus(
                "workflow-download",
                package,
                current,
                latest or "?",
                ".github/workflows (sha256-verified wheel)",
                bool(current_key and latest_key and latest_key > current_key),
                "" if latest else "fetch failed",
                fetch_failed=latest is None,
            )
        )
    for artifact, checksum in sorted(checksums.items()):
        valid = _SHA256.fullmatch(checksum) is not None
        statuses.append(
            DependencyStatus(
                "workflow-download",
                _download_name(artifact),
                checksum,
                "sha256 pinned" if valid else "invalid",
                ".github/workflows (sha256sum -c echo)",
                not valid,
                "" if valid else "expected 64 lowercase hex characters",
            )
        )
    for version, source in sorted(trivy_versions.items()):
        latest = _github_latest_tag("aquasecurity/trivy", list_remote_tags)
        current_key = _version_key(version)
        latest_key = _version_key(latest)
        statuses.append(
            DependencyStatus(
                "workflow-download",
                "aquasecurity/trivy",
                version,
                latest or "?",
                f"{source} (version: input)",
                bool(current_key and latest_key and latest_key > current_key),
                "" if latest else "fetch failed",
                fetch_failed=not latest,
            )
        )
    return statuses


_SETUP_UV_USES = re.compile(r"uses:\s*astral-sh/setup-uv@[0-9a-f]{40}")
_UV_VERSION_INPUT = re.compile(r"^\s*version:\s*[\"']?(\d+\.\d+\.\d+)", re.MULTILINE)
_NODE_VERSION_INPUT = re.compile(r"^\s*node-version:\s*[\"']?(\d+)", re.MULTILINE)
_STEP_BOUNDARY = re.compile(r"^\s*- (?:name|uses|run):", re.MULTILINE)
_CPYTHON_TAG = re.compile(r"v?(\d+)\.(\d+)\.\d+")


def _version_inputs(
    text: str, uses_pattern: re.Pattern[str], input_pattern: re.Pattern[str]
) -> list[str]:
    """`with:`-block inputs scoped to the step between `uses:` and the next
    step boundary (same shape as the trivy version-input scan)."""
    pins: list[str] = []
    for match in uses_pattern.finditer(text):
        boundary = _STEP_BOUNDARY.search(text, match.end())
        window = text[match.end() : boundary.start() if boundary else None]
        value = input_pattern.search(window)
        if value is not None:
            pins.append(value.group(1))
    return pins


def check_workflow_tool_versions(
    root: Path,
    *,
    list_remote_tags: ListRemoteTags = _default_list_remote_tags,
) -> list[DependencyStatus]:
    """`version:`/`node-version:` tool inputs on pinned actions that no
    `uses:` SHA tracks: astral-sh/setup-uv's uv installer version and
    actions/setup-node's Node major."""
    statuses: list[DependencyStatus] = []
    uv_versions: dict[str, str] = {}
    node_majors: dict[str, str] = {}
    for workflow in _workflow_files(root):
        text = workflow.read_text(encoding="utf-8")
        source = workflow.relative_to(root).as_posix()
        for version in _version_inputs(text, _SETUP_UV_USES, _UV_VERSION_INPUT):
            uv_versions.setdefault(version, source)
        if "setup-node" in text:
            for major in _NODE_VERSION_INPUT.findall(text):
                node_majors.setdefault(major, source)
    for version, source in sorted(uv_versions.items()):
        latest = _github_latest_tag("astral-sh/uv", list_remote_tags)
        statuses.append(
            DependencyStatus(
                "workflow-download",
                "astral-sh/uv",
                version,
                latest or "?",
                f"{source} (version: input)",
                bool(latest) and latest.lstrip("v") != version,
                "" if latest else "fetch failed",
                fetch_failed=not latest,
            )
        )
    for major, source in sorted(node_majors.items()):
        latest_tag = _github_latest_tag("nodejs/node", list_remote_tags)
        latest_major = latest_tag.lstrip("v").split(".")[0] if latest_tag else ""
        statuses.append(
            DependencyStatus(
                "workflow-download",
                "nodejs/node (major)",
                major,
                latest_tag or "?",
                f"{source} (node-version: input)",
                bool(latest_major) and latest_major != major,
                "" if latest_tag else "fetch failed",
                fetch_failed=not latest_tag,
            )
        )
    return statuses


def check_python_versions(
    root: Path,
    *,
    list_remote_tags: ListRemoteTags = _default_list_remote_tags,
) -> list[DependencyStatus]:
    """Compare the repo's Python minor pins against the latest stable
    CPython minor: pyproject requires-python, .python-version, workflow
    `python-version:` inputs/quoted strings, and Dockerfile interpreter
    installs."""
    values: list[tuple[str, str]] = []
    project = _dict(_project_data(root).get("project"), "pyproject.toml project is invalid")
    requires_python = project.get("requires-python")
    if not isinstance(requires_python, str):
        raise ValueError("pyproject.toml has no requires-python")
    requires_match = re.search(r"(\d+)\.(\d+)", requires_python)
    if requires_match is None:
        raise ValueError(f"invalid requires-python: {requires_python}")
    values.append((f"{requires_match.group(1)}.{requires_match.group(2)}", "pyproject.toml"))
    dotfile = root / ".python-version"
    if dotfile.is_file():
        match = re.search(r"(\d+\.\d+)", dotfile.read_text(encoding="utf-8"))
        if match is not None:
            values.append((match.group(1), ".python-version"))
    for workflow in _workflow_files(root):
        text = workflow.read_text(encoding="utf-8")
        minors = {f"3.{minor}" for minor in re.findall(r'"3\.(\d+)"', text)}
        minors.update(re.findall(r"python-version:\s*(\d+\.\d+)", text))
        for minor in sorted(minors):
            values.append((minor, workflow.relative_to(root).as_posix()))
    for dockerfile in sorted((root / "docker").glob("*.Dockerfile")):
        text = dockerfile.read_text(encoding="utf-8")
        for minor in re.findall(r"uv\s+python\s+install\s+(\d+\.\d+)", text):
            values.append((minor, dockerfile.name))
        for minor in re.findall(r"uv\s+venv\s+--python\s+(\d+\.\d+)", text):
            values.append((minor, dockerfile.name))
        for minor in re.findall(r"python3\.(\d+)", text):
            values.append((f"3.{minor}", dockerfile.name))
    tags = list_remote_tags("https://github.com/python/cpython")
    stable_minors = sorted(
        {
            (int(match.group(1)), int(match.group(2)))
            for tag in tags
            if (match := _CPYTHON_TAG.fullmatch(tag))
        }
    )
    if not stable_minors:
        raise ValueError("no stable CPython minor series found")
    latest_minor = stable_minors[-1]
    latest = ".".join(str(part) for part in latest_minor)
    # A source that already pins the latest minor (a CI matrix spanning
    # 3.12-3.15 alongside it) needs no update for its older legs.
    sources_at_latest = {
        source
        for value, source in values
        if (int(value.split(".")[0]), int(value.split(".")[1])) >= latest_minor
    }
    statuses: list[DependencyStatus] = []
    seen: set[tuple[str, str]] = set()
    for value, source in values:
        if (value, source) in seen:
            continue
        seen.add((value, source))
        parts = value.split(".")
        current_minor = (int(parts[0]), int(parts[1]))
        statuses.append(
            DependencyStatus(
                "python-version",
                f"Python version ({source})",
                value,
                latest,
                source,
                current_minor < latest_minor and source not in sources_at_latest,
            )
        )
    return statuses


_FROM = re.compile(r"^\s*FROM\s+(?:--platform=\S+\s+)?(\S+)", re.MULTILINE)
_ARG = re.compile(r"^ARG\s+([A-Z_]+)=([^\s#]+)", re.MULTILINE)
_SERVO_VERSION = re.compile(r"/download/(v[\d.]+)/")
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")

_DOCKER_ARG_UPSTREAMS = {
    # ARG name -> (github repo, tag prefix stripped before compare)
    "NODE_VERSION": ("nodejs/node", "v"),
    "MRUBY_VERSION": ("mruby/mruby", ""),
}


def docker_arg_pins(root: Path) -> dict[str, str]:
    """ARG name -> default value across docker/*.Dockerfile."""
    values: dict[str, str] = {}
    for dockerfile in sorted((root / "docker").glob("*.Dockerfile")):
        values.update(dict(_ARG.findall(dockerfile.read_text(encoding="utf-8"))))
    return values


def check_docker_args(
    root: Path, *, list_remote_tags: ListRemoteTags = _default_list_remote_tags
) -> list[DependencyStatus]:
    """Version ARGs in docker/*.Dockerfile against the mapped upstream tag
    feed (same convention as the sibling agents' docker-arg surface)."""
    statuses: list[DependencyStatus] = []
    values = docker_arg_pins(root)
    for arg, (repo, strip) in _DOCKER_ARG_UPSTREAMS.items():
        current = values.get(arg)
        if current is None:
            statuses.append(
                DependencyStatus(
                    "docker-arg", arg, "-", "?", "docker/*.Dockerfile", False, "ARG missing"
                )
            )
            continue
        latest = _github_latest_tag(
            repo, list_remote_tags, stable_only=arg in {"MRUBY_VERSION", "NODE_VERSION"}
        )
        latest_cmp = latest.removeprefix(strip)
        current_cmp = current.removeprefix(strip)
        outdated = bool(latest_cmp) and latest_cmp != current_cmp
        statuses.append(
            DependencyStatus(
                "docker-arg",
                arg,
                current,
                latest or "?",
                "docker/*.Dockerfile",
                outdated,
                "" if latest_cmp else "fetch failed",
                fetch_failed=not latest_cmp,
            )
        )
    return statuses


def _docker_statuses(root: Path, list_remote_tags: ListRemoteTags) -> list[DependencyStatus]:
    statuses: list[DependencyStatus] = []
    for dockerfile in sorted((root / "docker").glob("*.Dockerfile")):
        text = dockerfile.read_text(encoding="utf-8")
        for reference in _FROM.findall(text):
            image, separator, digest = reference.partition("@")
            statuses.append(
                DependencyStatus(
                    "docker-base",
                    image,
                    reference,
                    "digest-pinned"
                    if separator and _SHA256.fullmatch(digest.removeprefix("sha256:"))
                    else "unpinned",
                    dockerfile.relative_to(root).as_posix(),
                    not (separator and _SHA256.fullmatch(digest.removeprefix("sha256:"))),
                    "" if separator else "base image must use an immutable sha256 digest",
                )
            )
        args = dict(_ARG.findall(text))
        servo_url = args.get("SERVO_URL")
        servo_sha = args.get("SERVO_SHA256")
        if servo_url:
            version_match = _SERVO_VERSION.search(servo_url)
            current = version_match.group(1) if version_match else "?"
            latest_tag = _github_latest_tag("servo/servo", list_remote_tags, stable_only=True)
            latest = latest_tag or None
            statuses.append(
                DependencyStatus(
                    "servo",
                    "Servo release",
                    current,
                    latest or "?",
                    dockerfile.relative_to(root).as_posix() + " ARG SERVO_URL",
                    latest is not None and current != latest,
                    "" if latest else "fetch failed",
                    fetch_failed=latest is None,
                )
            )
        if servo_sha:
            valid = _SHA256.fullmatch(servo_sha) is not None
            statuses.append(
                DependencyStatus(
                    "servo",
                    "Servo archive SHA-256",
                    servo_sha,
                    "sha256 pinned" if valid else "invalid",
                    dockerfile.relative_to(root).as_posix() + " ARG SERVO_SHA256",
                    not valid,
                    "" if valid else "expected 64 lowercase hex characters",
                )
            )
    return statuses


_DOCKER_NPM_INSTALL = re.compile(r"\bnpm\s+(?:[^\n\\]|\\[^\n])*?\binstall\b")
_DOCKER_NPM_PIN = re.compile(
    r"(?<![\w./-])(@?[\w]+(?:[\w.-]*[\w])?(?:/[\w.-]+)?)@(\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?)"
)
_DOCKER_NPM_PIN_END = re.compile(r"[&;|\\\n]")


def check_docker_npm_pins(root: Path, fetch_json: FetchJson) -> list[DependencyStatus]:
    """Inline `npm install name@x.y.z` pins inside Dockerfiles — vendored
    packages that package.json and uv.lock never see (e.g. source-map-js
    layered onto the vendored emsdk toolchain)."""
    statuses: list[DependencyStatus] = []
    seen: set[tuple[str, str]] = set()
    for dockerfile in sorted((root / "docker").glob("*.Dockerfile")):
        text = dockerfile.read_text(encoding="utf-8")
        source = dockerfile.relative_to(root).as_posix()
        for match in _DOCKER_NPM_INSTALL.finditer(text):
            tail = text[match.end() :]
            args = _DOCKER_NPM_PIN_END.split(tail, maxsplit=1)[0]
            for name, current in _DOCKER_NPM_PIN.findall(args):
                if (name, current) in seen:
                    continue
                seen.add((name, current))
                latest = _npm_latest(fetch_json, name, current)
                statuses.append(
                    DependencyStatus(
                        "docker-npm",
                        name,
                        current,
                        latest or "?",
                        source,
                        latest is not None and latest != current,
                        "" if latest else "fetch failed",
                        fetch_failed=latest is None,
                    )
                )
    return statuses


def load_deferrals(root: Path) -> list[DependencyDeferral]:
    path = root / "scripts/dependency_update_deferrals.json"
    payload: Any = json.loads(path.read_text(encoding="utf-8"))
    data = _dict(payload, "dependency deferrals must be an object")
    if set(data) != {"deferrals"} or not isinstance(data.get("deferrals"), list):
        raise ValueError("dependency deferrals must contain a deferrals array")
    results: list[DependencyDeferral] = []
    expected = {"surface", "name", "latest", "review_by", "reason"}
    for raw in cast(list[Any], data["deferrals"]):
        item = _dict(raw, "dependency deferral is not an object")
        if set(item) != expected:
            raise ValueError("dependency deferral has unknown or missing keys")
        surface, name, latest, review_by, reason = (
            item.get("surface"),
            item.get("name"),
            item.get("latest"),
            item.get("review_by"),
            item.get("reason"),
        )
        if (
            not isinstance(surface, str)
            or surface not in DEPENDENCY_SURFACES
            or not isinstance(name, str)
            or not name
            or not isinstance(latest, str)
            or not latest
            or not isinstance(review_by, str)
            or not isinstance(reason, str)
            or not reason
        ):
            raise ValueError("dependency deferral has an invalid field")
        results.append(
            DependencyDeferral(surface, name, latest, date.fromisoformat(review_by), reason)
        )
    return results


def apply_deferrals(
    statuses: list[DependencyStatus],
    deferrals: list[DependencyDeferral],
    today: date,
) -> list[DependencyStatus]:
    results: list[DependencyStatus] = []
    for status in statuses:
        replacement = status
        if status.outdated:
            for deferral in deferrals:
                if (
                    deferral.surface == status.surface
                    and fnmatch.fnmatchcase(status.name, deferral.name)
                    and fnmatch.fnmatchcase(status.latest, deferral.latest)
                    and deferral.review_by >= today
                ):
                    note = f"deferred until {deferral.review_by.isoformat()}: {deferral.reason}"
                    replacement = replace(status, outdated=False, deferred=True, note=note)
                    break
        results.append(replacement)
    return results


def _default_fetch_bytes(url: str) -> bytes:
    request = Request(url, headers={"User-Agent": "vibebb-dependency-check"})
    with urlopen(request, timeout=HTTP_TIMEOUT_SECONDS) as response:
        return response.read()


_NPM_LATEST_URL = "https://registry.npmjs.org/npm/latest"
_NODE_INDEX_URL = "https://nodejs.org/dist/index.json"
_NODE_ARG = re.compile(r"^ARG\s+NODE_VERSION=(\S+)", re.M)
_UNDICI_PACKUMENT_URL = "https://registry.npmjs.org/undici"
_UNDICI_ARG = re.compile(r"^ARG\s+UNDICI_VERSION=(\S+)", re.M)
_CROSS_SPAWN_ARG = re.compile(r"^ARG\s+CROSS_SPAWN_VERSION=(\S+)", re.M)
_TAR_ARG = re.compile(r"^ARG\s+TAR_VERSION=(\S+)", re.M)
_HTTP_CACHE_SEMANTICS_ARG = re.compile(r"^ARG\s+HTTP_CACHE_SEMANTICS_VERSION=(\S+)", re.M)
_WS_ARG = re.compile(r"^ARG\s+WS_VERSION=(\S+)", re.M)
_VITE_ARG = re.compile(r"^ARG\s+VITE_VERSION=(\S+)", re.M)
_ROLLDOWN_ARG = re.compile(r"^ARG\s+ROLLDOWN_VERSION=(\S+)", re.M)
_ROLLDOWN_BINDING_ARG = re.compile(r"^ARG\s+ROLLDOWN_VERSION=(\S+)", re.M)


def _dict_get(payload: object, key: str) -> Any:
    if not isinstance(payload, dict):
        return None
    return cast("dict[str, Any]", payload).get(key)


def _bundled_undici_version(tarball: bytes) -> str:
    """undici version vendored inside an npm release tarball."""
    with tarfile.open(fileobj=io.BytesIO(tarball), mode="r:gz") as archive:
        member = archive.extractfile("package/node_modules/undici/package.json")
        if member is None:
            raise ValueError("npm tarball has no bundled undici/package.json")
        data = json.loads(member.read().decode("utf-8"))
    version = data.get("version")
    if not isinstance(version, str) or not version:
        raise ValueError("bundled undici package.json has no version")
    return version


def _latest_in_major(packument: dict[str, Any], major: str) -> str:
    versions: list[str] = [
        v
        for v in packument.get("versions", {})
        if isinstance(v, str)
        and v.startswith(f"{major}.")
        and all(part.isdigit() for part in v.split("."))
    ]
    versions.sort(key=lambda v: [int(p) for p in v.split(".")])
    return versions[-1] if versions else ""


def check_bundled_undici(
    repo_root: Path,
    *,
    fetch_json: FetchJson = _default_fetch_json,
    fetch_bytes: Callable[[str], bytes] = _default_fetch_bytes,
) -> list[DependencyStatus]:
    """npm's vendored undici vs. the Dockerfile's UNDICI_VERSION swap pin.

    The tools image swaps npm's bundled undici tarball for a fixed release
    (UNDICI_VERSION + UNDICI_SHA256). The swapped npm is the one bundled
    inside the pinned Node tarball, so the npm under test is resolved from
    NODE_VERSION via the nodejs.org release index (falling back to the
    latest npm release when no NODE_VERSION ARG exists). When that npm
    vendors a version >= the pin, the swap is removable.
    """
    statuses: list[DependencyStatus] = []
    source = "docker/"
    pin = ""
    node_version = ""
    for dockerfile in sorted((repo_root / "docker").glob("*.Dockerfile")):
        text = dockerfile.read_text(encoding="utf-8")
        match = _UNDICI_ARG.search(text)
        if match is not None:
            pin = match.group(1)
            node_match = _NODE_ARG.search(text)
            node_version = node_match.group(1) if node_match is not None else ""
            source = str(dockerfile.relative_to(repo_root))
            break
    if not pin:
        return statuses

    bundled = ""
    npm_version = ""
    try:
        if node_version:
            index_obj: object = fetch_json(_NODE_INDEX_URL)
            releases = cast("list[Any]", index_obj) if isinstance(index_obj, list) else []
            for release in releases:
                if not isinstance(release, dict):
                    continue
                rel = cast("dict[str, Any]", release)
                if rel.get("version") == f"v{node_version}":
                    npm_version = str(rel.get("npm") or "")
                    break
            if not npm_version:
                raise ValueError("npm not found for NODE_VERSION in Node index")
        else:
            latest_npm = fetch_json(_NPM_LATEST_URL)
            npm_version = str(_dict_get(latest_npm, "version"))
        tarball = fetch_bytes(f"https://registry.npmjs.org/npm/-/npm-{npm_version}.tgz")
        bundled = _bundled_undici_version(tarball)
    except (OSError, ValueError, KeyError, tarfile.TarError):
        bundled = ""
    removable = bool(bundled) and _pkg_version_tuple(bundled) >= _pkg_version_tuple(pin)
    statuses.append(
        DependencyStatus(
            "bundled",
            "npm-bundled-undici",
            pin,
            (
                f"{bundled} (node v{node_version} npm {npm_version})"
                if bundled and node_version
                else f"{bundled} (npm {npm_version})"
                if bundled
                else "?"
            ),
            source,
            removable,
            (
                "npm now vendors a fixed undici - the UNDICI_VERSION tarball "
                "swap is removable (drop the swap and UNDICI_SHA256)"
                if removable
                else "swap still required while npm vendors an older undici"
                if bundled
                else "fetch failed"
            ),
            fetch_failed=not bundled,
        )
    )

    latest = ""
    try:
        packument = fetch_json(_UNDICI_PACKUMENT_URL)
        latest = _latest_in_major(packument, pin.split(".")[0])
    except (OSError, ValueError, AttributeError):
        latest = ""
    statuses.append(
        DependencyStatus(
            "bundled",
            "undici",
            pin,
            latest or "?",
            "npmjs.com",
            bool(latest) and latest != pin,
            ("" if latest else "fetch failed"),
            fetch_failed=not latest,
        )
    )
    return statuses


def check_bundled_cross_spawn(
    repo_root: Path,
    *,
    fetch_json: FetchJson = _default_fetch_json,
) -> list[DependencyStatus]:
    return _check_bundled_package(repo_root, "cross-spawn", _CROSS_SPAWN_ARG, fetch_json)


def check_bundled_tar(
    repo_root: Path,
    *,
    fetch_json: FetchJson = _default_fetch_json,
) -> list[DependencyStatus]:
    return _check_bundled_package(repo_root, "tar", _TAR_ARG, fetch_json)


def check_bundled_http_cache_semantics(
    repo_root: Path,
    *,
    fetch_json: FetchJson = _default_fetch_json,
) -> list[DependencyStatus]:
    return _check_bundled_package(
        repo_root,
        "http-cache-semantics",
        _HTTP_CACHE_SEMANTICS_ARG,
        fetch_json,
    )


def check_bundled_ws(
    repo_root: Path,
    *,
    fetch_json: FetchJson = _default_fetch_json,
) -> list[DependencyStatus]:
    return _check_bundled_package(repo_root, "ws", _WS_ARG, fetch_json)


def check_bundled_vite(
    repo_root: Path,
    *,
    fetch_json: FetchJson = _default_fetch_json,
) -> list[DependencyStatus]:
    return _check_bundled_package(repo_root, "vite", _VITE_ARG, fetch_json, patch_line=True)


def check_bundled_rolldown(
    repo_root: Path,
    *,
    fetch_json: FetchJson = _default_fetch_json,
) -> list[DependencyStatus]:
    return _check_bundled_package(repo_root, "rolldown", _ROLLDOWN_ARG, fetch_json, patch_line=True)


def check_bundled_rolldown_binding(
    repo_root: Path,
    *,
    fetch_json: FetchJson = _default_fetch_json,
) -> list[DependencyStatus]:
    return _check_bundled_package(
        repo_root,
        "@rolldown/binding-linux-x64-gnu",
        _ROLLDOWN_BINDING_ARG,
        fetch_json,
        patch_line=True,
    )


def _check_bundled_package(
    repo_root: Path,
    name: str,
    version_arg: re.Pattern[str],
    fetch_json: FetchJson,
    *,
    patch_line: bool = False,
) -> list[DependencyStatus]:
    source = "docker/"
    pin = ""
    for dockerfile in sorted((repo_root / "docker").glob("*.Dockerfile")):
        match = version_arg.search(dockerfile.read_text(encoding="utf-8"))
        if match is not None:
            pin = match.group(1)
            source = str(dockerfile.relative_to(repo_root))
            break
    if not pin:
        return []

    latest = ""
    try:
        packument = fetch_json(f"https://registry.npmjs.org/{name}")
        latest = (
            _latest_in_minor(packument, pin)
            if patch_line
            else _latest_in_major(packument, pin.split(".")[0])
        )
    except (OSError, ValueError, AttributeError):
        latest = ""
    return [
        DependencyStatus(
            "bundled",
            name,
            pin,
            latest or "?",
            source,
            bool(latest) and latest != pin,
            ("" if latest else "fetch failed"),
            fetch_failed=not latest,
        )
    ]


def _latest_in_minor(packument: dict[str, Any], version: str) -> str:
    parts = version.split(".")
    if len(parts) < 2:
        return ""
    prefix = ".".join(parts[:2]) + "."
    versions: list[str] = [
        v
        for v in packument.get("versions", {})
        if isinstance(v, str)
        and v.startswith(prefix)
        and all(part.isdigit() for part in v.split("."))
    ]
    versions.sort(key=lambda v: [int(p) for p in v.split(".")])
    return versions[-1] if versions else ""


def _pkg_version_tuple(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def check_dependency_updates(
    root: Path,
    *,
    fetch_json: FetchJson = _default_fetch_json,
    list_remote_tags: ListRemoteTags = _default_list_remote_tags,
    run_uv: RunUv = _default_run_uv,
) -> list[DependencyStatus]:
    tag_cache: dict[str, list[str]] = {}

    def cached_tags(url: str) -> list[str]:
        if url not in tag_cache:
            tag_cache[url] = list_remote_tags(url)
        return tag_cache[url]

    pypi = _pypi_statuses(root, fetch_json)
    return [
        *pypi,
        *_uv_lock_statuses(root, {status.name for status in pypi}, run_uv),
        *_npm_statuses(
            root,
            "runtime/package.json",
            surface="npm",
            fetch_json=fetch_json,
        ),
        *_tauri_statuses(root, fetch_json, cached_tags),
        *check_action_pins(root, cached_tags),
        *check_git_clones(root, list_remote_tags=cached_tags),
        *check_workflow_downloads(root, fetch_json=fetch_json, list_remote_tags=cached_tags),
        *check_workflow_tool_versions(root, list_remote_tags=cached_tags),
        *check_python_versions(root, list_remote_tags=cached_tags),
        *_docker_statuses(root, cached_tags),
        *check_docker_args(root, list_remote_tags=cached_tags),
        *check_docker_npm_pins(root, fetch_json),
        *check_bundled_undici(root, fetch_json=fetch_json),
        *check_bundled_cross_spawn(root, fetch_json=fetch_json),
        *check_bundled_tar(root, fetch_json=fetch_json),
        *check_bundled_http_cache_semantics(root, fetch_json=fetch_json),
        *check_bundled_ws(root, fetch_json=fetch_json),
        *check_bundled_vite(root, fetch_json=fetch_json),
        *check_bundled_rolldown(root, fetch_json=fetch_json),
        *check_bundled_rolldown_binding(root, fetch_json=fetch_json),
    ]


def render_markdown(statuses: list[DependencyStatus]) -> str:
    labels = {
        "git-clone": "Workflow git clones",
        "workflow-download": "Workflow direct-download pins",
        "python-version": "Python version",
        "docker-arg": "Docker ARG",
        "docker-npm": "Dockerfile vendored npm pins",
        "bundled": "Bundled payloads (vendored in upstream artifacts)",
    }
    lines = ["# Dependency update check report", ""]
    for surface in sorted(DEPENDENCY_SURFACES):
        entries = [status for status in statuses if status.surface == surface]
        lines.extend([f"## {labels.get(surface, surface)}", ""])
        if not entries:
            lines.extend(["Nothing to check", ""])
            continue
        lines.extend(
            [
                "| dependency | current | latest | state | source |",
                "| --- | --- | --- | --- | --- |",
            ]
        )
        for status in entries:
            state = (
                "deferred"
                if status.deferred
                else "update available"
                if status.outdated
                else "unknown"
                if status.fetch_failed
                else "up to date"
            )
            note = f" ({status.note})" if status.note else ""
            row = (
                f"| {status.name} | {status.current} | {status.latest}{note} | "
                f"{state} | {status.source} |"
            )
            lines.append(row)
        lines.append("")
    outdated = sum(status.outdated for status in statuses)
    deferred = sum(status.deferred for status in statuses)
    lines.append(f"update candidates: {outdated}")
    lines.append(f"deferred: {deferred}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=ROOT)
    parser.add_argument("--markdown", type=Path)
    parser.add_argument("--json", dest="json_path", type=Path)
    args = parser.parse_args(argv)
    try:
        root = args.repo_root.resolve()
        statuses = apply_deferrals(
            check_dependency_updates(root),
            load_deferrals(root),
            date.today(),
        )
        markdown = render_markdown(statuses)
        if args.markdown is not None:
            args.markdown.write_text(markdown, encoding="utf-8")
        if args.json_path is not None:
            args.json_path.write_text(
                json.dumps(
                    {
                        "statuses": [asdict(status) for status in statuses],
                        "outdated_count": sum(status.outdated for status in statuses),
                        "deferred_count": sum(status.deferred for status in statuses),
                        "unknown_count": sum(status.fetch_failed for status in statuses),
                    },
                    ensure_ascii=False,
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
        print(markdown, end="")
    except (
        OSError,
        ValueError,
        subprocess.SubprocessError,
    ) as exc:
        print(f"dependency update check failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
