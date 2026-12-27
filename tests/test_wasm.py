"""Unit and MC/DC tests for dashboard.wasm."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from dashboard import wasm


def test_run_success_failure_and_exceptions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fake_which(name: str) -> str:
        return f"/usr/bin/{name}"

    monkeypatch.setattr(wasm.shutil, "which", fake_which)

    def ok_run(*_args: object, **_kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(["ok"], 0, stdout="passed\n", stderr="")

    monkeypatch.setattr(wasm.subprocess, "run", ok_run)
    res = wasm.build_codec_parity(tmp_path, tmp_path / "ok")
    assert res == wasm.WasmResult(ok=True, detail="passed")

    def empty_fail(*_args: object, **_kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(["fail"], 3, stdout="", stderr="")

    monkeypatch.setattr(wasm.subprocess, "run", empty_fail)
    res = wasm.build_codec_parity(tmp_path, tmp_path / "fail")
    assert res == wasm.WasmResult(ok=False, detail="exit code 3")

    def raise_oserror(*_args: object, **_kwargs: object) -> subprocess.CompletedProcess[str]:
        raise OSError("boom")

    monkeypatch.setattr(wasm.subprocess, "run", raise_oserror)
    res = wasm.build_codec_parity(tmp_path, tmp_path / "err")
    assert not res.ok and "boom" in res.detail

    def raise_timeout(*_args: object, **_kwargs: object) -> subprocess.CompletedProcess[str]:
        raise subprocess.TimeoutExpired(["slow"], 5)

    monkeypatch.setattr(wasm.subprocess, "run", raise_timeout)
    res = wasm.build_codec_parity(tmp_path, tmp_path / "timeout")
    assert not res.ok and "timed out" in res.detail


@pytest.mark.parametrize(
    ("emcc", "node", "expected"),
    [
        (None, "/usr/bin/node", "emcc"),
        ("/usr/bin/emcc", None, "node"),
        (None, None, "emcc, node"),
    ],
)
def test_build_missing_tools(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    emcc: str | None,
    node: str | None,
    expected: str,
) -> None:
    def fake_which(name: str) -> str | None:
        return emcc if name == "emcc" else node

    monkeypatch.setattr(wasm.shutil, "which", fake_which)
    r1 = wasm.build_codec_parity(tmp_path, tmp_path / "out1")
    r2 = wasm.build_module(tmp_path, tmp_path / "out2", [tmp_path / "a.c"], ["fn"])
    assert not r1.ok and expected in r1.detail
    assert not r2.ok and expected in r2.detail


def test_build_codec_parity_and_module_paths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fake_which(name: str) -> str:
        return f"/usr/bin/{name}"

    monkeypatch.setattr(wasm.shutil, "which", fake_which)

    calls: list[list[str]] = []

    def fail_first(command: list[str], cwd: Path, timeout: int = 300) -> wasm.WasmResult:
        calls.append(command)
        return wasm.WasmResult(ok=False, detail="compile error")

    monkeypatch.setattr(wasm, "_run", fail_first)
    assert not wasm.build_codec_parity(tmp_path, tmp_path / "c1").ok
    assert not wasm.build_module(tmp_path, tmp_path / "m1", [tmp_path / "a.c"], ["foo"]).ok
    assert len(calls) == 2

    calls.clear()

    def succeed_all(command: list[str], cwd: Path, timeout: int = 300) -> wasm.WasmResult:
        calls.append(command)
        return wasm.WasmResult(ok=True, detail="ok")

    monkeypatch.setattr(wasm, "_run", succeed_all)
    assert wasm.build_codec_parity(tmp_path, tmp_path / "c2").ok
    assert wasm.build_module(tmp_path, tmp_path / "m2", [tmp_path / "a.c"], ["foo", "bar"]).ok
    assert len(calls) == 4
    assert any("runtime/test/wasm-parity.mjs" in c for c in calls)
    assert any("runtime/test/wasm-module-exports.mjs" in c for c in calls)
