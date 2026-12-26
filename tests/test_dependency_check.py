from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest
import scripts.check_dependency_updates as check_dependency_updates_module
from scripts.check_dependency_updates import (
    DependencyDeferral,
    DependencyStatus,
    apply_deferrals,
    check_bundled_cross_spawn,
    check_bundled_http_cache_semantics,
    check_bundled_rolldown,
    check_bundled_rolldown_binding,
    check_bundled_tar,
    check_bundled_undici,
    check_bundled_vite,
    check_bundled_ws,
    check_dependency_updates,
    check_git_clones,
    check_python_versions,
    check_workflow_downloads,
    load_deferrals,
    main,
    render_markdown,
)

ROOT = Path(__file__).resolve().parents[1]


def _fetch_json(url: str) -> object:
    if "pypi.org" in url:
        return {"info": {"version": "99.0.0"}}
    if "registry.npmjs.org" in url:
        return {"dist-tags": {"latest": "99.0.0", "next": "99.0.0"}}
    if "crates.io" in url:
        return {"crate": {"max_version": "100.0.0-alpha.1", "max_stable_version": "99.0.0"}}
    if "servo/servo" in url:
        return {"tag_name": "v99.0.0"}
    return {}


def test_checker_covers_required_dependency_surfaces() -> None:
    statuses = check_dependency_updates(
        ROOT,
        fetch_json=_fetch_json,
        list_remote_tags=lambda _url: ["v99.0.0"],
        run_uv=lambda _command, _root: "Update transitive-lib v1.0.0 -> v2.0.0\n",
    )
    surfaces = {status.surface for status in statuses}

    assert {
        "pypi",
        "pypi-lock",
        "uv",
        "npm",
        "tauri-scaffold",
        "github-actions",
        "git-clone",
        "docker-base",
        "servo",
        "workflow-download",
    } <= surfaces
    # docker-npm is conditional: it reports only while a Dockerfile carries an
    # inline `npm install name@x.y.z` pin (none since emsdk 7.0.0 vendored the
    # fixed source-map-js/vite copies); the fixture tests below cover it.
    assert any(status.name == "typescript" and status.surface == "npm" for status in statuses)
    tauri = next(status for status in statuses if status.name == "tauri")
    assert tauri.surface == "tauri-scaffold"
    assert tauri.latest == "99.0.0"
    assert any(status.name == "rust" and status.surface == "tauri-scaffold" for status in statuses)
    assert any(
        status.name == "transitive-lib" and status.surface == "pypi-lock" for status in statuses
    )
    actions = {status.name for status in statuses if status.surface == "github-actions"}
    assert "github/codeql-action/upload-sarif" in actions
    downloads = {status.name for status in statuses if status.surface == "workflow-download"}
    assert {"rhysd/actionlint", "zizmor", "aquasecurity/trivy"} <= downloads


def test_current_dependency_deferrals_have_review_dates() -> None:
    deferrals = load_deferrals(ROOT)

    assert len(deferrals) == 4
    assert {item.review_by for item in deferrals} == {
        date(2027, 1, 3),
        date(2027, 1, 8),
        date(2027, 4, 1),
    }
    assert {item.name for item in deferrals} == {
        "nodejs/node (major)",
        "emscripten/emsdk",
        "node",
        "*",
    }


def test_deferrals_expire_back_into_update_candidates() -> None:
    status = DependencyStatus(
        "npm",
        "@types/node",
        "26.6.2",
        "26.6.3",
        "runtime/package.json",
        True,
    )
    deferral = DependencyDeferral(
        "npm",
        "@types/node",
        "26.6.3",
        date(2026, 10, 7),
        "scheduled review",
    )

    active = apply_deferrals([status], [deferral], date(2026, 10, 1))[0]
    expired = apply_deferrals([status], [deferral], date(2026, 10, 8))[0]

    assert active.deferred and not active.outdated
    assert expired.outdated and not expired.deferred


def test_nightly_deferral_matches_settled_build_series() -> None:
    status = DependencyStatus(
        "npm",
        "typescript",
        "7.1.0-dev.20260923.1",
        "7.1.0-dev.20260930.4",
        "runtime/package.json",
        True,
    )
    deferral = DependencyDeferral(
        "npm",
        "typescript",
        "7.1.0-dev.20260930.*",
        date(2026, 10, 7),
        "scheduled review",
    )

    active = apply_deferrals([status], [deferral], date(2026, 10, 1))[0]

    assert active.deferred and not active.outdated


def test_tauri_deferral_excludes_stable_updates_and_other_packages() -> None:
    deferrals = load_deferrals(ROOT)
    statuses = [
        DependencyStatus(
            "tauri-scaffold",
            "@tauri-apps/api",
            "2.12.0",
            "2.12.1",
            "src/dashboard/generate.py",
            True,
        ),
        DependencyStatus(
            "tauri-scaffold",
            "tauri",
            "2.13.1",
            "3.0.0-alpha.6",
            "src/dashboard/generate.py",
            True,
        ),
        DependencyStatus(
            "tauri-scaffold",
            "vite",
            "7.0.0",
            "8.0.0",
            "src/dashboard/generate.py",
            True,
        ),
    ]

    deferred = apply_deferrals(statuses, deferrals, date(2026, 10, 1))

    assert deferred[0].outdated and not deferred[0].deferred
    assert deferred[1].outdated and not deferred[1].deferred
    assert deferred[2].outdated and not deferred[2].deferred


def test_lynis_clone_pin_parsed() -> None:
    statuses = check_git_clones(ROOT, list_remote_tags=lambda _url: ["3.1.7"])

    lynis = next(status for status in statuses if status.name == "CISOfy/lynis")
    assert lynis.current == "3.1.7"
    assert lynis.latest == "3.1.7"
    assert lynis.outdated is False


def test_git_clones_report_outdated_and_fetch_failed() -> None:
    statuses = check_git_clones(ROOT, list_remote_tags=lambda _url: ["3.1.7", "3.2.0"])

    lynis = next(status for status in statuses if status.name == "CISOfy/lynis")
    assert lynis.latest == "3.2.0"
    assert lynis.outdated is True

    def failed_tags(url: str) -> list[str]:
        raise OSError(url)

    statuses = check_git_clones(ROOT, list_remote_tags=failed_tags)
    lynis = next(status for status in statuses if status.name == "CISOfy/lynis")
    assert lynis.latest == "?"
    assert lynis.fetch_failed is True
    assert lynis.outdated is False


def test_subpath_action_pins_track_the_parent_repo(tmp_path: Path) -> None:
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "lint.yml").write_text(
        "steps:\n"
        "  - uses: github/codeql-action/upload-sarif@"
        "2892aa5e19bbd11bc0cff5427e3b750a04d9e3c2 # v4.38.2\n",
        encoding="utf-8",
    )
    seen: list[str] = []

    def remote_tags(url: str) -> list[str]:
        seen.append(url)
        return ["v4.38.2"]

    statuses = check_dependency_updates_module.check_action_pins(tmp_path, remote_tags)

    pin = next(status for status in statuses if status.name == "github/codeql-action/upload-sarif")
    assert pin.current == "v4.38.2"
    assert pin.latest == "v4.38.2"
    assert not pin.outdated
    assert seen == ["https://github.com/github/codeql-action.git"]


def test_workflow_download_pins_and_checksums(tmp_path: Path) -> None:
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "lint.yml").write_text(
        'tarball="actionlint_1.7.12_linux_amd64.tar.gz"\n'
        'curl "https://github.com/rhysd/actionlint/releases/download/v1.7.12/$tarball"\n'
        'echo "8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8'
        '  $RUNNER_TEMP/$tarball" | sha256sum -c -\n'
        'wheel="zizmor-1.30.1-py3-none-manylinux_2_28_x86_64.whl"\n'
        'echo "eee12266b793cb87ad4a7e3af2e72404f8a63e3de5eb099b80bf7b1cfd232a8e'
        '  $RUNNER_TEMP/$wheel" | sha256sum -c -\n'
        "      - uses: aquasecurity/trivy-action@ed142fd0673e97e23eac54620cfb913e5ce36c25\n"
        "        with:\n"
        "          version: v0.75.0\n",
        encoding="utf-8",
    )

    statuses = check_workflow_downloads(
        tmp_path,
        fetch_json=_fetch_json,
        list_remote_tags=lambda _url: ["v99.0.0"],
    )

    by_name = {status.name: status for status in statuses}
    assert by_name["rhysd/actionlint"].current == "v1.7.12"
    assert by_name["rhysd/actionlint"].outdated is True
    assert by_name["zizmor"].current == "1.30.1"
    assert by_name["zizmor"].latest == "99.0.0"
    assert by_name["aquasecurity/trivy"].current == "v0.75.0"
    assert by_name["actionlint download checksum"].outdated is False
    assert by_name["zizmor download checksum"].outdated is False


def test_workflow_download_checksum_must_be_sha256(tmp_path: Path) -> None:
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "lint.yml").write_text(
        'tarball="actionlint_1.7.12_linux_amd64.tar.gz"\n'
        'echo "deadbeef  $RUNNER_TEMP/$tarball" | sha256sum -c -\n',
        encoding="utf-8",
    )

    statuses = check_workflow_downloads(
        tmp_path,
        fetch_json=_fetch_json,
        list_remote_tags=lambda _url: [],
    )

    checksum = next(status for status in statuses if status.name.endswith("checksum"))
    assert checksum.outdated is True
    assert checksum.latest == "invalid"


def test_docker_npm_pins_reported(tmp_path: Path) -> None:
    docker = tmp_path / "docker"
    docker.mkdir()
    (docker / "tools.Dockerfile").write_text(
        "RUN npm --prefix /opt/tool install --no-save @scope/lib@2.0.0 \\\n"
        "    && node -p \"require('/opt/tool/package.json').version\"\n"
        "RUN npm install left-pad@1.0.0\n",
        encoding="utf-8",
    )

    statuses = check_dependency_updates_module.check_docker_npm_pins(
        tmp_path, fetch_json=_fetch_json
    )

    by_name = {status.name: status for status in statuses}
    assert set(by_name) == {"@scope/lib", "left-pad"}
    assert by_name["@scope/lib"].current == "2.0.0"
    assert by_name["@scope/lib"].latest == "99.0.0"
    assert by_name["@scope/lib"].outdated is True
    assert by_name["@scope/lib"].source == "docker/tools.Dockerfile"


def test_docker_npm_fetch_failure(tmp_path: Path) -> None:
    docker = tmp_path / "docker"
    docker.mkdir()
    (docker / "tools.Dockerfile").write_text(
        "RUN npm install left-pad@1.0.0\n",
        encoding="utf-8",
    )

    def failed(_url: str) -> object:
        raise OSError("offline")

    statuses = check_dependency_updates_module.check_docker_npm_pins(tmp_path, fetch_json=failed)

    assert len(statuses) == 1
    assert statuses[0].latest == "?"
    assert statuses[0].fetch_failed is True
    assert statuses[0].outdated is False


def test_docker_args_track_upstream_tags(tmp_path: Path) -> None:
    docker = tmp_path / "docker"
    docker.mkdir()
    (docker / "tools.Dockerfile").write_text(
        "ARG NODE_VERSION=26.11.0\nARG NODE_SHA256=db6342d3\n",
        encoding="utf-8",
    )

    statuses = check_dependency_updates_module.check_docker_args(
        tmp_path, list_remote_tags=lambda _url: ["v26.11.0", "v26.12.0", "v27.0.0-alpha.0.4.0"]
    )

    assert len(statuses) == 2
    status = statuses[0]
    assert status.surface == "docker-arg"
    assert status.name == "NODE_VERSION"
    assert status.current == "26.11.0"
    assert status.latest == "v26.12.0"
    assert status.outdated is True


def test_docker_args_track_mruby(tmp_path: Path) -> None:
    docker = tmp_path / "docker"
    docker.mkdir()
    (docker / "tools.Dockerfile").write_text("ARG MRUBY_VERSION=4.0.0\n", encoding="utf-8")
    statuses = check_dependency_updates_module.check_docker_args(
        tmp_path, list_remote_tags=lambda url: ["4.1.0", "4.2.0-rc"] if "mruby/mruby" in url else []
    )
    status = next(item for item in statuses if item.name == "MRUBY_VERSION")
    assert (status.current, status.latest, status.outdated) == ("4.0.0", "4.1.0", True)


def test_docker_args_missing_arg_reported(tmp_path: Path) -> None:
    docker = tmp_path / "docker"
    docker.mkdir()
    (docker / "tools.Dockerfile").write_text("FROM debian:13-slim\n", encoding="utf-8")

    statuses = check_dependency_updates_module.check_docker_args(
        tmp_path, list_remote_tags=lambda _url: ["v26.11.0"]
    )

    assert len(statuses) == 2
    assert statuses[0].name == "NODE_VERSION"
    assert statuses[0].current == "-"
    assert statuses[0].note == "ARG missing"


def test_markdown_report_includes_surface_and_status() -> None:
    report = render_markdown(
        [
            DependencyStatus(
                "npm",
                "playwright",
                "1.63.0",
                "1.64.0",
                "runtime/package.json",
                True,
            )
        ]
    )

    assert "## npm" in report
    assert "playwright" in report
    assert "update available" in report


def test_json_report_counts_fetch_failures(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def failed_fetch(_root: Path) -> list[DependencyStatus]:
        return [
            DependencyStatus(
                "pypi",
                "example",
                "1.0.0",
                "?",
                "pyproject.toml",
                False,
                fetch_failed=True,
            )
        ]

    def no_deferrals(_root: Path) -> list[DependencyDeferral]:
        return []

    monkeypatch.setattr(check_dependency_updates_module, "check_dependency_updates", failed_fetch)
    monkeypatch.setattr(check_dependency_updates_module, "load_deferrals", no_deferrals)
    report = tmp_path / "report.json"

    assert main(["--repo-root", str(tmp_path), "--json", str(report)]) == 0
    assert json.loads(report.read_text(encoding="utf-8"))["unknown_count"] == 1


def test_python_versions_skip_older_legs_when_source_covers_latest(
    tmp_path: Path,
) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nrequires-python = ">=3.12"\n', encoding="utf-8"
    )
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "ci.yml").write_text(
        "jobs:\n  verify:\n    strategy:\n      matrix:\n"
        '        python-version: ["3.12", "3.13", "3.14", "3.15"]\n',
        encoding="utf-8",
    )
    statuses = check_python_versions(
        tmp_path, list_remote_tags=lambda url: ["v3.12.0", "v3.13.0", "v3.14.0", "v3.15.0"]
    )
    ci_statuses = [status for status in statuses if status.source.endswith("ci.yml")]
    assert ci_statuses
    assert all(not status.outdated for status in ci_statuses)


def test_python_versions_still_flag_source_without_latest(
    tmp_path: Path,
) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nrequires-python = ">=3.12"\n', encoding="utf-8"
    )
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "ci.yml").write_text(
        "jobs:\n  verify:\n    steps:\n      - uses: actions/setup-python@x\n"
        '        with:\n          python-version: "3.12"\n',
        encoding="utf-8",
    )
    statuses = check_python_versions(
        tmp_path, list_remote_tags=lambda url: ["v3.12.0", "v3.13.0", "v3.14.0", "v3.15.0"]
    )
    ci_statuses = [status for status in statuses if status.source.endswith("ci.yml")]
    assert ci_statuses
    assert all(status.outdated for status in ci_statuses)


def _npm_tarball(undici_version: str) -> bytes:
    import io
    import tarfile

    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        payload = json.dumps({"version": undici_version}).encode("utf-8")
        info = tarfile.TarInfo("package/node_modules/undici/package.json")
        info.size = len(payload)
        archive.addfile(info, io.BytesIO(payload))
    return buffer.getvalue()


def test_check_bundled_undici_flags_removable_swap(tmp_path: Path):
    (tmp_path / "docker").mkdir()
    (tmp_path / "docker" / "tools.Dockerfile").write_text(
        "FROM scratch\nARG UNDICI_VERSION=6.29.1\n", encoding="utf-8"
    )
    payloads: dict[str, dict[str, Any]] = {
        "https://registry.npmjs.org/npm/latest": {"version": "12.3.0"},
        "https://registry.npmjs.org/undici": {
            "versions": {"6.29.0": {}, "6.29.1": {}, "6.30.0": {}, "7.0.0": {}}
        },
    }

    def fetch_json(url: str) -> dict[str, Any]:
        return payloads[url]

    def fetch_bytes(url: str) -> bytes:
        assert url == "https://registry.npmjs.org/npm/-/npm-12.3.0.tgz"
        return _npm_tarball("6.30.0")

    statuses = check_bundled_undici(tmp_path, fetch_json=fetch_json, fetch_bytes=fetch_bytes)
    by_name = {status.name: status for status in statuses}
    bundled = by_name["npm-bundled-undici"]
    assert bundled.outdated
    assert "removable" in bundled.note
    undici = by_name["undici"]
    assert undici.latest == "6.30.0"
    assert undici.outdated


def test_check_bundled_undici_reports_required_swap(tmp_path: Path):
    (tmp_path / "docker").mkdir()
    (tmp_path / "docker" / "tools.Dockerfile").write_text(
        "FROM scratch\nARG UNDICI_VERSION=6.29.1\n", encoding="utf-8"
    )
    payloads: dict[str, dict[str, Any]] = {
        "https://registry.npmjs.org/npm/latest": {"version": "12.2.1"},
        "https://registry.npmjs.org/undici": {"versions": {"6.29.1": {}}},
    }

    statuses = check_bundled_undici(
        tmp_path,
        fetch_json=lambda url: payloads[url],
        fetch_bytes=lambda url: _npm_tarball("6.29.0"),
    )
    by_name = {status.name: status for status in statuses}
    bundled = by_name["npm-bundled-undici"]
    assert not bundled.outdated
    assert "still required" in bundled.note
    assert not by_name["undici"].outdated


def test_check_bundled_ws_tracks_pin(tmp_path: Path):
    (tmp_path / "docker").mkdir()
    (tmp_path / "docker" / "tools.Dockerfile").write_text(
        "FROM scratch\nARG WS_VERSION=8.22.0\n", encoding="utf-8"
    )
    [status] = check_bundled_ws(
        tmp_path, fetch_json=lambda _url: {"versions": {"8.22.0": {}, "8.23.1": {}}}
    )
    assert (status.name, status.current, status.latest) == ("ws", "8.22.0", "8.23.1")
    assert status.outdated


def test_check_bundled_cross_spawn_tracks_pin(tmp_path: Path):
    (tmp_path / "docker").mkdir()
    (tmp_path / "docker" / "tools.Dockerfile").write_text(
        "FROM scratch\nARG CROSS_SPAWN_VERSION=7.1.0\n", encoding="utf-8"
    )
    statuses = check_bundled_cross_spawn(
        tmp_path,
        fetch_json=lambda _url: {"versions": {"7.0.6": {}, "7.1.0": {}, "7.2.0": {}, "8.0.0": {}}},
    )
    assert len(statuses) == 1
    assert statuses[0].name == "cross-spawn"
    assert statuses[0].current == "7.1.0"
    assert statuses[0].latest == "7.2.0"
    assert statuses[0].outdated


def test_check_bundled_undici_resolves_npm_via_node_index(tmp_path: Path):
    (tmp_path / "docker").mkdir()
    (tmp_path / "docker" / "tools.Dockerfile").write_text(
        "FROM scratch\nARG NODE_VERSION=9.9.9\nARG UNDICI_VERSION=6.29.1\n",
        encoding="utf-8",
    )

    def fetch_json(url: str) -> Any:
        if url == "https://nodejs.org/dist/index.json":
            return [{"version": "v9.9.8", "npm": "1.0.0"}, {"version": "v9.9.9", "npm": "1.2.3"}]
        if url == "https://registry.npmjs.org/undici":
            return {"versions": {"6.29.1": {}}}
        raise AssertionError(url)

    def fetch_bytes(url: str) -> bytes:
        assert url == "https://registry.npmjs.org/npm/-/npm-1.2.3.tgz"
        return _npm_tarball("6.29.0")

    statuses = check_bundled_undici(tmp_path, fetch_json=fetch_json, fetch_bytes=fetch_bytes)
    bundled = {s.name: s for s in statuses}["npm-bundled-undici"]
    assert bundled.latest == "6.29.0 (node v9.9.9 npm 1.2.3)"
    assert not bundled.outdated
    assert "still required" in bundled.note


def test_check_bundled_tar_and_http_cache_semantics_track_pins(tmp_path: Path):
    (tmp_path / "docker").mkdir()
    (tmp_path / "docker" / "tools.Dockerfile").write_text(
        "FROM scratch\nARG TAR_VERSION=7.5.23\nARG HTTP_CACHE_SEMANTICS_VERSION=4.2.0\n",
        encoding="utf-8",
    )
    payloads: dict[str, Any] = {
        "https://registry.npmjs.org/tar": {"versions": {"7.5.23": {}, "7.5.24": {}, "8.0.2": {}}},
        "https://registry.npmjs.org/http-cache-semantics": {
            "versions": {"4.2.0": {}, "4.3.0": {}, "5.0.0": {}}
        },
    }
    statuses = [
        *check_bundled_tar(tmp_path, fetch_json=lambda url: payloads[url]),
        *check_bundled_http_cache_semantics(tmp_path, fetch_json=lambda url: payloads[url]),
    ]
    actual = [(status.name, status.current, status.latest, status.outdated) for status in statuses]
    assert actual == [
        ("tar", "7.5.23", "7.5.24", True),
        ("http-cache-semantics", "4.2.0", "4.3.0", True),
    ]


def test_default_run_uv_reads_update_lines_from_stderr(tmp_path: Path) -> None:
    fake_uv = tmp_path / "fake-uv"
    fake_uv.write_text(
        "#!/bin/sh\necho 'Update transitive-dep v1.0.0 -> v1.1.0' >&2\n",
        encoding="utf-8",
    )
    fake_uv.chmod(0o755)
    output = check_dependency_updates_module._default_run_uv(  # pyright: ignore[reportPrivateUsage]
        [str(fake_uv)], tmp_path
    )
    assert "Update transitive-dep v1.0.0 -> v1.1.0" in output


def test_check_bundled_vite_rolldown_track_pins(tmp_path: Path):
    (tmp_path / "docker").mkdir()
    (tmp_path / "docker" / "tools.Dockerfile").write_text(
        "FROM scratch\nARG VITE_VERSION=8.3.7\nARG ROLLDOWN_VERSION=1.2.18\n",
        encoding="utf-8",
    )
    payloads: dict[str, Any] = {
        "https://registry.npmjs.org/vite": {"versions": {"8.3.7": {}, "8.3.9": {}, "8.4.4": {}}},
        "https://registry.npmjs.org/rolldown": {
            "versions": {"1.2.18": {}, "1.2.20": {}, "1.5.1": {}}
        },
        "https://registry.npmjs.org/@rolldown/binding-linux-x64-gnu": {
            "versions": {"1.2.18": {}, "1.2.20": {}, "1.5.1": {}}
        },
    }
    statuses = [
        *check_bundled_vite(tmp_path, fetch_json=lambda url: payloads[url]),
        *check_bundled_rolldown(tmp_path, fetch_json=lambda url: payloads[url]),
        *check_bundled_rolldown_binding(tmp_path, fetch_json=lambda url: payloads[url]),
    ]
    assert [status.name for status in statuses] == [
        "vite",
        "rolldown",
        "@rolldown/binding-linux-x64-gnu",
    ]
    assert [status.latest for status in statuses] == ["8.3.9", "1.2.20", "1.2.20"]
    assert all(status.outdated for status in statuses)
