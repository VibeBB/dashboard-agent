# Dependency update reports

## 2026-12-26 update (mcp 2.4.1, harden-runner v2.24.1)

mcp `2.3.0` -> `2.4.1`, harden-runner `v2.24.0` -> `v2.24.1`, and Python lockfiles were regenerated with uv 0.14.0, including checker-visible transitive maintenance updates. Heavyweight external artifacts were downloaded and hash-verified before pinning. The dependency checker reports zero non-deferred outdated rows after the sweep. Full changelog review: [dependency sweep 2026-12-26](research/dependency-sweep-2026-12-26.md).
Repo-specific updates: Tauri scaffold Rust `1.100.1` -> `1.101.0` and ws `8.23.3` -> `8.23.4`.

## 2026-12-18 update (sdk 1.73.1, uv 0.14.0, codeql-action v4.39.7)

sdk/tools `==1.67.0` -> `==1.73.1`, uv `==0.13.13` -> `==0.14.0`,
pytest-xdist `3.8.0` -> `3.9.0`, ruff `0.17.6` -> `0.17.8`, and
codeql-action v4.39.6 -> v4.39.7. Python lockfiles were regenerated with
uv 0.14.0, including checker-visible transitive maintenance updates. The
dependency checker now parses uv dry-run update lines from stderr as well as
stdout because uv 0.14.0 emits those lines on stderr; this keeps the
transitive-drift surface exhaustive.
Servo latest-version lookup now uses stable git tags instead of the GitHub
release API.
Full shared changelog review:
[SDK v1.73.1 feature evaluation](research/sdk-v1.73.1-feature-evaluation.md).

Repo-specific updates: Node.js `26.15.0` -> `26.15.1`, mruby `4.1.0` ->
`4.1.1`, ws `8.23.1` -> `8.23.3`, Servo `v0.8.0` -> `v0.9.0`, Tauri
cli/runtime scaffold pins, Playwright `1.65.2` -> `1.66.1`, `@types/node`
`26.6.11` -> `26.6.12`, and TypeScript nightly `7.2.0-dev.20261209.1` ->
`7.2.0-dev.20261217.1`. The Servo binary smoke check still reports headless
and WebDriver support; Tauri crate/API mixed versions were checked for
upstream compatibility.

## 2026-12-06 mruby compiler update

- [mruby 4.1.0](https://github.com/mruby/mruby/blob/4.1.0/NEWS.md):
  use the SHA-256-pinned release archive, which includes Prism. Adopt
  compiler, code-generation and build fixes through the existing
  `mrbc` invocation. The bytecode format is still RITE 0400; keep the
  pinned mruby/c VM and device API unchanged. New host mruby gems,
  language APIs and runtime options are not part of the mruby/c target.

## 2026-12-06 Tauri scaffold update

- [Tauri](https://github.com/tauri-apps/tauri/releases/tag/tauri-v2.13.0):
  update the API, CLI, core, and runtimes from 2.12.1 to 2.13.0, and
  build and macros from 2.7.1 to 2.8.0. The intermediate 2.12.x and
  2.7.x releases and the target releases bring webview, desktop/mobile
  packaging, resource linking, and dependency fixes. Keep the existing
  single-window bridge, permissions, and `targets: "all"` packaging
  configuration (now includes Pacman on Linux). Omit Pacman when the
  product name contains a dollar sign: its generated PKGBUILD expands
  variables in the source archive name. No
  tray, profile isolation, sidecar path, asset-media or mobile lifecycle
  APIs are needed. Resolve crates against the stable registry version so
  a 3.0 alpha cannot hide a later 2.x update.
- [BLE plugin 0.19.0](https://github.com/MnlPhlp/tauri-plugin-blec/releases/tag/v0.19.0)
  and [0.20.0](https://github.com/MnlPhlp/tauri-plugin-blec/releases/tag/v0.20.0):
  update Rust and JavaScript together. Adopt scan, connect, and MTU fixes;
  retain explicit characteristic/service routing and the existing single
  connection interface rather than exposing the new connection object.
- [Serial plugin 3.0.8–4.2.6](https://github.com/s00d/tauri-plugin-serialplugin/releases):
  update the Rust and JavaScript pair. Use the returned map key for the
  port path, and retain the binary watch/write interface. Adopt the
  upstream read, disconnect, and watch cleanup fixes without enabling
  remote serial paths, modem commands, multiplexing, or new permissions.
- [Rust 1.99.0–1.100.1](https://github.com/rust-lang/rust/blob/1.100.1/RELEASES.md):
  update the scaffold toolchain for the compiler, Cargo and standard
  library fixes. Keep the existing Rust edition and generated source
  syntax; no new language or tooling features are required.

## 2026-12-06 tooling update

- [TypeScript 7.2 nightly](https://github.com/microsoft/TypeScript/compare/6327ae16673fe527482c24c37814a5b55162395d...7141cc0b494f07bdb0171029644c51ac451e267f):
  retain the existing nightly channel. Adopt module resolution, flow analysis,
  declaration emit, and compiler performance fixes through the existing
  typecheck. No language service, declaration API, or configuration changes.

- [Emscripten SDK 7.0.2–7.0.3](https://github.com/emscripten-core/emsdk/compare/7.0.1...7.0.3):
  adopt the SDK path fixes and rebuild with the pinned compiler. The removed
  SCons integration, WebGL changes, and new host support do not affect the
  current WASM build commands. The vendored npm and Emscripten dependencies
  still need the same-major updates below.

- [Playwright 1.65.2](https://github.com/microsoft/playwright/releases/tag/v1.65.2):
  adopt the advisory-driven dependency fixes. The patch does not require
  changes to browser tests or their launch options.

- [Node.js 26.14.0](https://github.com/nodejs/node/releases/tag/v26.14.0):
  adopt the runtime, npm and test-runner fixes. No new filesystem or HTTP
  APIs are needed by the browser runtime. Bundled npm 11.21.3 still ships tar
  7.5.22 and undici 6.29.1; the bundled undici replacement remains necessary.

- [uv 0.13.11](https://github.com/astral-sh/uv/releases/tag/0.13.11),
  [0.13.12](https://github.com/astral-sh/uv/releases/tag/0.13.12), and
  [0.13.13](https://github.com/astral-sh/uv/releases/tag/0.13.13): adopt
  credential selection/redaction, archive extraction, and resolver fixes
  through the existing required version. Keep preview indexes and lockfile
  features disabled; no package-index migration or Pyodide build is needed.
  The managed Python refresh does not change the selected Python minor.
- [Harden-Runner v2.24.0](https://github.com/step-security/harden-runner/releases/tag/v2.24.0):
  adopt the network attribution, DNS, and cache-mode fixes without changing
  network policy or enabling the enterprise Secure Registry.
- [setup-uv v10.4.1](https://github.com/astral-sh/setup-uv/releases/tag/v10.4.1)
  and [v10.4.2](https://github.com/astral-sh/setup-uv/releases/tag/v10.4.2):
  adopt the checksum refresh and version-manifest mirror fix. Keep the current
  mirror policy and resolve the version from the project pin where configured.

- [Trivy 0.77.0](https://github.com/aquasecurity/trivy/compare/v0.76.2...v0.77.0):
  adopt containerd image export, Node lockfile parsing, and secret detection
  fixes through the binary update. Keep existing scanners, severities, and
  exception handling; the new crypto scanner is not enabled.
- [setup-node 7.2.0](https://github.com/actions/setup-node/releases/tag/v7.2.0):
  adopt the Node manifest and token handling fixes. The workflow keeps an
  stable Node 26 release line and does not opt into alpha releases.
- [OpenHands SDK and tools 1.67.0](https://github.com/OpenHands/software-agent-sdk/releases/tag/v1.67.0):
  adopt the pause and condensation fixes for SDK conversations, URL-safe
  Fernet derivation, and fail-closed settings reads in server builds. Existing
  encrypted tokens retain the same key bytes. Keep the configured models and
  gateway metadata behavior; this update does not deploy the remote server.

- [undici 6.29.2](https://github.com/nodejs/undici/compare/v6.29.1...v6.29.2):
  adopt proxy credential, redirect, and connection handling fixes in bundled
  npm without changing its vendored major.
- [cross-spawn 7.1.2](https://github.com/moxystudio/node-cross-spawn/compare/v7.1.0...v7.1.2):
  adopt the 7.1.1 Windows quoting and 7.1.2 batch resolution fixes. Do not
  replace the bundled CommonJS API with the upstream 8.x ESM API.
- [ws 8.23.1](https://github.com/websockets/ws/compare/8.22.0...8.23.1):
  adopt the cap on automatically queued pongs, stricter handshake parsing,
  and redirect error fixes in the Emscripten runtime with the existing ws API.

The weekly `Dependency update check` workflow writes a Markdown and JSON report
to the `dependency-updates` tracking issue. It does not modify dependency pins.
Review candidates in their source manifests and update the related
`THIRD_PARTY_NOTICES.md` entries when tool versions change.

Workflow reports are written under the runner's temporary directory and
include the run URL in both the issue and step summary. The workflow exposes
outdated and unknown counts; an issue remains open while either count is
nonzero. Dependabot applies a seven-day cooldown to all ecosystems and groups
GitHub Actions updates.

The checker covers:

- Direct Python package pins, transitive drift from `uv lock --upgrade
  --dry-run`, and the `uv` required-version in `pyproject.toml`.
- Digest-pinned `FROM` references, version `ARG`s tracked against upstream
  tag feeds (`NODE_VERSION` -> nodejs/node), and checksum `ARG`s such as
  `SERVO_SHA256` in `docker/*.Dockerfile`.
- Inline `npm install name@x.y.z` pins in `docker/*.Dockerfile` — vendored
  packages that `runtime/package.json` and `uv.lock` never see (no live pins
  today; e.g. `source-map-js` until emsdk 7.0.0 vendored the fix).
- Exact dependencies in `runtime/package.json`.
- npm and Rust crate pins emitted by `src/dashboard/generate.py` for Tauri
  scaffolds.
- SHA-pinned GitHub Actions in `.github/workflows/`.
- `git clone --branch` pins in `.github/workflows/` (e.g. the pinned
  CISOfy/lynis checkout in `container-audit.yml`) against the upstream
  repository's highest semver tag.

Short-lived reviewed exceptions are recorded in
`scripts/dependency_update_deferrals.json`. Each exception has a review date;
expired entries stop suppressing candidates automatically. Current deferrals
cover the Tauri scaffold's pre-release-only 3.0.0-alpha.* line (stable
2.x pins applied; recheck 2027-01-08), the Python floor pins on `pyproject.toml`
and the `ci.yml` required legs (3.12/3.13 floor with 3.14+ covered by canary
legs; recheck 2027-01-08), and the digest-pinned `emscripten/emsdk` and `node`
base images awaiting re-scan on their next releases (2027-01-03).

To generate a report locally:

```bash
uv run python scripts/check_dependency_updates.py \
  --markdown report.md --json report.json
```

Review the complete upstream changelog before accepting a version update.

## 2026-11-30 update (sdk 1.65.0)

sdk/tools `==1.64.1` -> `==1.65.0`. Python lockfiles were regenerated
with current compatible transitive versions. No GitHub Actions, uv, zizmor,
or workflow pins moved in this round. Full changelog review:
[SDK v1.65.0 feature evaluation](research/sdk-v1.65.0-feature-evaluation.md).

## 2026-11-29 update (sdk 1.64.1, uv 0.13.10, zizmor 1.33.1, codeql v4.39.5)

sdk/tools `==1.63.1` -> `==1.64.1`, uv `==0.13.9` -> `==0.13.10`,
zizmor `1.32.0` -> `1.33.1`, codeql-action v4.39.4 -> v4.39.5,
anchore/sbom-action v0.24.3 -> v0.24.4 where used. Python lockfiles were
regenerated with current transitive versions. Repo-specific updates: npm @types/node 26.6.6 -> 26.6.11; TypeScript nightly 7.1.0-dev.20261120.1 -> 7.1.0-dev.20261129.1.
Full changelog review:
[SDK v1.64.1 feature evaluation](research/sdk-v1.64.1-feature-evaluation.md).

## 2026-11-21 update (sdk 1.63.1, uv 0.13.9, actions v5.0.1/v2.6.0/v4.39.4/v2.23.0/v10.4.0)

| Component | From -> to | Changelog review decision |
| --- | --- | --- |
| openhands-sdk / openhands-tools | 1.62.0 -> 1.63.1 | All PRs in `v1.62.0..v1.63.1` reviewed ([evaluation](research/sdk-v1.63.1-feature-evaluation.md)). Plugin-hook dedupe on double load, disabled-plugin cleanup on resume, parent secret sources into task sub-agents, image-loss rejection, MCP auto-negotiation, and the litellm 1.108.3 import fix adopted implicitly. Experimental-features/reactions/factories flags not adopted (no agent-server wiring). |
| uv | 0.13.8 -> 0.13.9 | Adopted across `required-version`, Dockerfile ARG+digest, setup-uv `version:` input, THIRD_PARTY_NOTICES. |
| GitHub Actions | harden-runner v2.23.0, setup-uv v10.4.0, codeql-action v4.39.4, dependency-review-action v5.0.1, scorecard-action v2.6.0 | Adopted as pin bumps; `EXPECTED` in `check_shared_workflows.py` refreshed from the canonical files. setup-uv `require-checksums` and scorecard `fail_on_publish_error` evaluated, not adopted. |
| filelock override | `filelock>=4.2.1` -> dropped | litellm 1.108.3 (SDK constraint-dependencies pin) allows filelock<5; lock resolves 4.2.12. |
| pydantic / ruff / transitive drift | -> 2.14.4 / 0.17.5-0.17.6 | Lock drift via `uv lock --upgrade`. |
| typescript (dev) / uv base image | -> 7.1.0-dev.20261120.1 / uv 0.13.9 digest | Adopted; `tsc -p .` and `node --test` are the gate. |

## 2026-11-22 update (emsdk 7.0.1)

`emscripten/emsdk` `7.0.0` -> `7.0.1` (patch; tag + digest re-pinned).
Upstream changelog reviewed: JS tools rebundled with rolldown, embind
link-time invokers, `struct_info.json` cDefines exposed as const JS
symbols, zlib port 1.3.2 -> 1.4, Safari pthreads `emscripten_get_now`
fix, JSPI minimum-browser defaults — no removal touching the emcc legs.

Vendored-toolchain re-scan (Trivy 0.76.2, CRITICAL/HIGH,
`emscripten/emsdk:7.0.1` scanned directly): identical vendored trees to
7.0.0 — node 24.19.0 npm 11.17.0 still ships brace-expansion 5.0.6, tar
7.5.16 (CRITICAL), ip-address, picomatch and undici 6.26.0; the tsgo
binary is still Go 1.26.4; the closure jar still shades guava 33.4.6-jre.
Every `.trivyignore` waiver carries over unchanged; the undici 6.29.1
in-place patch stays (clears the two new undici CVE IDs as well).

## 2026-11-17 update (emsdk 7.0.0)

`emscripten/emsdk` `6.0.13` -> `7.0.0` (major). The checker only verifies the
docker-base digest pin, so this was driven manually per the deferral's
re-scan-on-release rule.

Changelog review (6.0.13 -> 7.0.0, emscripten ChangeLog): the breaking items
do not touch this repo's emcc usage — the codec parity leg and the mrubyc
emscripten HAL are C sources built with `-O2 --no-entry -sMODULARIZE=1
-sEXPORT_ES6=1 -sALLOW_MEMORY_GROWTH=1`, so the `EMCC_ONLY_FORCED_STDLIBS`
removal, `libclang_rt` split (`-nostdlib` now needs `-lemcc`), libc++ 23
transitive-include removal, 64 KiB pipe capacity, auxiliary output renaming,
WasmFS OPFS handle change, `--whole-archive`/SIDE_MODULE restore, automatic
JS `__deps`, and the raised minimum browser versions (Chrome 93 / Firefox 92 /
Safari 15.4) all apply to features we do not use. No source changes; adoption
rests on the in-build `emcc --version` check, codec parity run, and the
image's Emscripten E2E gates. mimalloc 3.6.1 rides along upstream.

Vendored-toolchain re-scan (Trivy 0.76.2, CRITICAL/HIGH, fixable only,
`emscripten/emsdk:7.0.0` scanned directly, as done for 6.0.12): 32 unique
CVEs. 28 still match existing `.trivyignore` waivers (node 24.19.0 npm tree
incl. tar 7.5.16 CRITICAL, tsgo on Go 1.26.4 stdlib, google-closure jar,
brace-expansion, ip-address, picomatch). 4 unwaived — three undici 6.26.0
findings covered by the existing in-place undici 6.29.1 patch, and an apt
2.8.3 finding on the emsdk stage that is never copied into the final image
(`COPY --from=emscripten /emsdk` only). 16 earlier waivers are stale under
7.0.0 (upstream revendored fixed copies) and were dropped.

Dockerfile audit on the new base: vendored `source-map-js` is already 1.2.2
and vendored `vite` 8.3.5 is already the CVE-2026-112942 fix version, so both
forced-install patch RUNs were removed; the undici in-place patch (6.26.0 <
6.29.1) remains. The emsdk stage still vendors node 24.19.0, unchanged from
6.0.13. `src/dashboard/doctor.py` now derives the emcc expectation from the
Dockerfile `FROM` line instead of a second hardcoded copy.

## 2026-11-17 update (typescript 7.1.0-dev.20261116.1)

`typescript` `7.1.0-dev.20261113.1` -> `7.1.0-dev.20261116.1` — the only
candidate the weekly checker surfaced across every covered surface. The
dev channel publishes daily snapshots of the Go-native compiler without a
release changelog, so adoption rested on the pinned-suite verification:
`npx tsc -p .` clean, `node --test test/` 32/32, `npx playwright test`
14/14 (both example contracts regenerated first). Deferrals unchanged.

## 2026-11-14 update (sdk 1.62.0, mcp 2.x, playwright 1.65.1, node 26.13.1)

sdk `==1.59.0` -> `==1.62.0` (sdk + tools), uv `0.13.6` -> `0.13.8`, ruff
`0.17.3` -> `0.17.5`, pydantic -> 2.14.3 (lock), `mcp>=1.29,<2` ->
`mcp>=2` + `jsonschema>=4` (new runtime dep; the SDK's fastmcp 4
migration pins `mcp>=2`, so `mcp_server.py` moved to the mcp 2.x lowlevel
API and a jsonschema shim restores the dropped request-layer input
validation), Node.js `26.13.0` -> `26.13.1` (sha256 tarball re-verified),
`@playwright/test` `1.64.1` -> `1.65.1`, `typescript` dev ->
`7.1.0-dev.20261113.1`, vite `8.3.5` -> `8.3.8` (emsdk stage vendor
pin), Servo `v0.7.0` -> `v0.8.0` (archive + sha256 re-pinned), zizmor
`1.31.1` -> `1.32.0`, trivy `v0.76.1` -> `v0.76.2`, harden-runner
v2.22.4, docker/login-action v4.8.0, codeql-action v4.39.3. Full
changelog review:
[SDK v1.62.0 feature evaluation](research/sdk-v1.62.0-feature-evaluation.md).

Playwright 1.65.1's bundled Chromium 159 renamed the WebMCP surface:
`document.modelContext` now requires `--enable-features=WebMCP`
(`WebMCPTesting` alone no longer exposes it) and `executeTool` rejects
with `OperationError`; `runtime/playwright.config.ts` and
`runtime/e2e/webmcp.spec.ts` updated accordingly, including a
deterministic wait for the telemetry widget before `read_telemetry`.
`@mnlphlp/plugin-blec` 0.20.0 stays deferred (paired `tauri-plugin-blec`
crate held at 0.18.0 under the Tauri 3.x deferral); Node 27 alpha stays
deferred. The `PLUGIN_ROOT` env candidate was added after each repo's
explicit `*_PLUGIN_ROOT` override in plugin files (SDK #6542 exports it
to hook commands).

## 2026-10-29 update (sdk 1.59.0, uv 0.13.6, node 26.13.0, emsdk 6.0.13)

sdk `==1.55.1` -> `==1.59.0` (sdk + tools), uv `==0.13.1` -> `==0.13.6`,
pytest `9.1.1` -> `9.2.0`, ruff `0.17.x` -> `0.17.3` (lock), trivy
`v0.76.0` -> `v0.76.1`, codeql-action v4.39.0 -> v4.39.1, harden-runner
v2.22.1 -> v2.22.3, setup-uv v10.3.0 -> v10.3.3, docker/login-action
v4.6.0 -> v4.7.0. Full changelog review:
[SDK v1.59.0 feature evaluation](research/sdk-v1.59.0-feature-evaluation.md).
Deferrals unchanged (mcp 2.x, Python 3.15 default, Tauri 3.0.0-alpha where
applicable); the mcp deferral reason now cites SDK 1.59.0.

Node.js `26.12.0` -> `26.13.0` (sha256-pinned tarball re-verified),
Emscripten SDK `6.0.12` -> `6.0.13`, uv base image `0.13.1` -> `0.13.6`,
`debian:13-slim` digest re-pinned, npm `typescript`
`7.1.0-dev.20261018.1` -> `7.1.0-dev.20261029.1`, `@types/node` `26.6.5`
-> `26.6.6`, `@types/web-bluetooth` `0.0.21` -> `0.0.22`. Servo `v0.7.0`
remains the latest release (checker fetch failure verified manually).

## 2026-10-18 update (sdk 1.55.1, uv 0.13.1, node 26.12.0, playwright 1.64.1, blec 0.18.0)

sdk `==1.54.0` -> `==1.55.1` (sdk + tools), uv `==0.13.0` -> `==0.13.1`,
zizmor `1.30.1` -> `1.31.1`, trivy `v0.75.0` -> `v0.76.0`, codeql-action
v4.38.3 -> v4.39.0. Full changelog review:
[SDK v1.55.1 feature evaluation](research/sdk-v1.55.1-feature-evaluation.md).
Deferrals unchanged (mcp 2.x, Python 3.15 default, Tauri 3.0.0-alpha where
applicable); reasons refreshed to cite SDK 1.55.1.

Node.js `26.11.1` -> `26.12.0`, `@playwright/test` `1.64.0` -> `1.64.1`, `typescript` dev -> `7.1.0-dev.20261018.1`, blec npm+cargo `0.17.0` -> `0.18.0` (paired pins), ci.yml `setup-uv` `0.13.0` -> `0.13.1`.

## 2026-10-12 update (sdk 1.54.0 pin, uv 0.13.0, typescript/playwright, emsdk 6.0.12, tsgo waivers)

| Component | From -> to | Changelog review decision |
| --- | --- | --- |
| openhands-sdk / openhands-tools | 1.53.0 -> 1.54.0 | Repo pins caught up to the 1.54.0 decision recorded on 2026-10-07. See docs/research/sdk-v1.54.0-feature-evaluation.md. |
| uv | 0.12.23 -> 0.13.0 | Breaking-change review in docs/research/sdk-v1.54.0-feature-evaluation.md; `[tool.uv] required-version`, Dockerfile ARG, and `ci.yml` `version:` inputs updated together. |
| typescript | 7.1.0-dev.20261007.1 -> 7.1.0-dev.20261012.1 | Nightly channel (`next` dist-tag), no release notes by design; `npx tsc -p .` and `node --test test/` re-run in CI. |
| @playwright/test | 1.63.0 -> 1.64.0 | Test-runner bump for browser tests; suite re-runs in CI. |
| @types/node | 26.6.4 -> 26.6.5 | Type-only patch. |
| actions/setup-node | v7.0.0 -> v7.1.0 | Pin SHA refreshed; input surface unchanged. |
| emscripten/emsdk | 6.0.10 -> 6.0.12 | Adopted the newest emsdk stage. Verified by scanning `emscripten/emsdk:6.0.12` directly: the vendored tsgo binary is still built with Go 1.26.4 and node is still 24.19.0, so the existing vendored-dependency waivers all carry over; the publish gate's refreshed DB additionally flagged CVE-2026-78667/78669/97031 (Go 1.26.9 stdlib line), which get `exp:2027-01-12` waivers. |
| python-version (all surfaces) | deferred | Latest stable is 3.15, but the sdk-check group's openhands-sdk->litellm->fastuuid chain pins fastuuid 0.14.0 (sdist only, no cp315 wheel) and its bundled PyO3 fails to build on 3.15. pydantic-core has shipped cp315 wheels as of 2.50.1, so fastuuid is the sole blocker - re-check when fastuuid publishes a 3.15-capable release (`review_by` 2027-01-08). |

## 2026-10-08 update (actions, tauri 2.12.x, typescript dev)

| Component | From -> to | Changelog review decision |
| --- | --- | --- |
| step-security/harden-runner | v2.21.1 -> v2.22.1 | v2.22.0 adds Linux ARM64 (community tier), GHES self-hosted VM support, and macOS/Windows runner deny lists (both enterprise tier); v2.22.1 fixes security-rule initialization and GHES connectivity in block mode. All new items target tiers/runners this repo does not use — audit-mode egress on `ubuntu-26.04` is unchanged. Adopted as sha+comment swap across 16 workflows; canon EXPECTED hashes refreshed. |
| actions/upload-artifact | v7.0.1 -> v7.0.2 | `@actions/artifact` 6.3.1 improves download retries on HTTP 429 with valid `Retry-After` handling; adopted implicitly — benefits diagnostics report uploads in publish/locked-image/ci/mutation/container-audit/scorecard. |
| actions/download-artifact | v8.0.1 -> v8.0.2 | Same `@actions/artifact` 6.3.1 retry improvement plus a readme update; only `scorecard.yml` consumes it. |
| Tauri scaffold pins | `@tauri-apps/api`/`cli` 2.11.x -> 2.12.1; `tauri`/`tauri-runtime`/`tauri-runtime-wry` 2.11.x -> 2.12.1; `tauri-macros`/`tauri-build` 2.6.3 -> 2.7.1 | Expired deferral resolved to the named stable lines. Reviewed 2.12.0/2.12.1 notes: new `app.exit()` API, `setFullscreenOnMonitor`, `noRedirectionBitmap`, `limitNavigationsToAppBoundDomains`, `appDirectoriesOverride`, wry permission-handler API, Liquid Glass effects, `macos-private-api` no longer needed for transparency/fullscreen, WebView2Loader.dll GNU-target copy fix, Android Gradle Kotlin `compilerOptions` migration (min Gradle 8.13 on `tauri android init`). Nothing the generated minimal scaffold must adopt — pins only, no API surface used. Deferral refreshed (`review_by` 2027-01-08) since newest upstream is pre-release-only 3.0.0-alpha.*. |
| typescript | 7.1.0-dev.20261003.1 -> 7.1.0-dev.20261007.1 | Nightly channel (`next` dist-tag), no release notes by design. The new `lib.dom.d.ts` now ships the full Web Serial API plus `BluetoothServiceUUID`: `@types/w3c-web-serial` is superseded and dropped (built-in types are spec-generated and richer), and `@types/web-bluetooth`'s identical `BluetoothServiceUUID` alias is resolved via `skipLibCheck` (only node_modules/lib .d.ts diagnostics relaxed; repo `.ts` stays strict). `tsc -p .` and `node --test test/` pass. |
| Python floor rows | new deferrals | `python-version` rows for `pyproject.toml` and the `ci.yml` 3.12/3.13 legs deferred to 2027-01-08: the floor and canary continue; the fastuuid 0.14.0 PyO3 build failure is the sole 3.15 blocker (see the 2026-10-12 section); 3.14+ is exercised by the canary legs. |
| openhands-sdk/tools 1.54.0, Servo v0.7.0 | already current | Stale report rows — both landed on main in #149 (2026-10-07 update section below). |

## 2026-10-08 update (node 26.11.1)

| Component | From -> to | Changelog review decision |
| --- | --- | --- |
| Node.js tarball | `26.11.0` -> `26.11.1` (`NODE_VERSION` + `NODE_SHA256`) | Adopted. The 26.11.1 release (Current line, 2026-10-07) contains only three reverts of documentation build tooling (`build: toggle doc-kit verbosity based on V`, `build, doc: move to redesign`, `tools: bump the doc group in /tools/doc`) — no runtime, API, or security changes. Bundled npm stays 11.20.0, so the `node` docker-base deferral (npm's vendored brace-expansion/undici Trivy waivers) still applies; re-scan on the next bump as recorded. Nothing to adopt. |

## 2026-10-07 update (node install method)

| Component | From -> to | Changelog review decision |
| --- | --- | --- |
| Node.js install | `node:26-trixie-slim` base (image ships Node 26.10.0) -> `debian:13-slim` + sha256-verified Node 26.11.0 tarball | Adopted — same migration as UX-creator-agent #120. The measured diff between the node image and `debian:13-slim` is `adduser` (unused uid 1000), `libatomic1` (required by the x64 binary — added to the apt list), and the Node install itself, so `debian:13-slim` + tarball is functionally equivalent while making the Node version an auditable `NODE_VERSION` ARG verified by `NODE_SHA256`. The 26.10.0 -> 26.11.0 changelog (Current line, 2026-10-07) was reviewed in full: semver-minor additions (buffer `isLatin1`/`stringLength`, http header validators, perf_hooks histogram helpers, sqlite API renames, `--process-timeout`) plus fixes; none are used by the dependency-free runtime build, `node --test`, or Playwright — nothing to adopt, no breaking change for our usage. |
| dep-checker | - -> `docker-arg` surface | Adopted. `check_docker_args` maps `NODE_VERSION` to the `nodejs/node` tag feed via `_DOCKER_ARG_UPSTREAMS` (sibling convention); new entries join by adding a mapping. |
| `node` docker-base deferral | reason refreshed | Kept under the same `docker-base`/`node` key (it only records the waiver re-scan note for container-audit; suppression of the FROM line was never effective). Reason now cites the tarball's bundled npm and the next `NODE_VERSION` bump. |

## 2026-10-07 update (sdk 1.54.0, servo 0.7.0, node base)

| Component | From -> to | Changelog review decision |
| --- | --- | --- |
| openhands-sdk / openhands-tools | 1.52.0 -> 1.54.0 | All 6 PRs in `v1.52.0..v1.54.0` reviewed (release notes plus source diff of both tags). The installed-packages skills-scan fix adopted implicitly; plugin skills and `Plugin.load` unaffected. Not adopted / not applicable: canvas-extension SVG icon serving (VibeBB plugins are AgentCanvas plugins, not canvas extensions), TypeScript-client/release-CI pins, AGENTS.md refresh, test sweep. Dependency constraint surface identical to 1.52.0 except `version`. |
| Servo | v0.6.0 -> v0.7.0 | All ~150 PRs reviewed via the v0.7.0 release notes. WebDriver-facing items (webdriver 0.54, server-shipped webdriver, popup sandboxing, CSS/text module scripts, WebGL default feature, `getComposedRanges`, icu4x 2.1, Stylo 2026-07-31) need no `src/dashboard/servo.py` API change; tarball SHA-256 verified and layout/NEEDED-library set identical to v0.6.0, so no new apt packages. `SERVO_URL`/`SERVO_SHA256`, doctor expected string, and the userAgent fixture updated; publisher-managed locks left untouched. |
| mcp | stays <2 (latest 2.3.0) | Still deferred: openhands-sdk 1.54.0 still requires `fastmcp>=3.2.0,<4`, which caps `mcp<2.0`. Deferral reason refreshed to cite 1.54.0, `review_by` kept at 2027-04-01. |
| `node:26-trixie-slim` base digest | `sha256:ec7758ee` -> `sha256:930557a2` | Node.js rebuild of the tag (Docker Hub last_pushed 2026-10-06); adopted as the pinned base in `docker/dashboard-tools.Dockerfile` and THIRD_PARTY_NOTICES. The `docker-base` node deferral entry is unchanged: it covers Trivy waivers on npm's vendored deps, re-scanned by container-audit on this bump. (Correction: the pinned image was later verified to ship Node 26.10.0, not 26.11.0 — the opaque tag drift that motivated the tarball migration above.) |

## 2026-10-05 update (sdk 1.52.0)

| Component | From -> to | Changelog review decision |
| --- | --- | --- |
| openhands-sdk / openhands-tools | 1.51.0 -> 1.52.0 | All 19 commits in `v1.51.0..v1.52.0` reviewed. Bug fixes (ask_agent in-flight tool-call context, client create-retry dedupe, server-side conversation create/fork dedupe, tmux socket isolation, terminal run permits, loopback-only workspace ports) adopted implicitly by the bump; plugin-load check passes unchanged. Not adopted / not applicable: automation observability propagation (no automation sessions), agent-server BashCommand stop endpoint (no agent-server wiring), uvicorn/posthog/python-frontmatter bumps (agent-server deps, absent from this lockfile), TypeScript-client/CI housekeeping. |
| mcp | stays <2 (latest 2.3.0) | Still deferred: openhands-sdk 1.52.0 still requires `fastmcp>=3.2.0,<4`, which caps `mcp<2.0`. Deferral reason refreshed to cite 1.52.0, `review_by` kept at 2027-04-01. |

## 2026-10-04 update (GitHub Actions latest state, Python 3.14, 3.15 canary)

| Component | From -> to | Changelog review decision |
| --- | --- | --- |
| uv | 0.12.22 -> 0.13.0 | Adopted. `required-version`, Dockerfile `ARG UV_VERSION`/`UV_DIGEST`, setup-uv `version:` input, THIRD_PARTY_NOTICES updated. |
| Python pins | 3.12 -> 3.14 | Adopted. Image `uv python install`/`python3.x` paths, `.python-version`, scalar workflow pins, and a new ci.yml matrix leg. |
| Python 3.15 | - -> canary leg | Adopted as experimental matrix leg (step-level `continue-on-error` + `::warning::` report). Deferred as default: `openhands-sdk` -> `fastuuid==0.14.0` -> PyO3 0.26 caps interpreters at 3.14; the leg detects when upstream wheels land. |
| dep-checker | narrow -> broad | `python-version` surface now covers every workflow pin, `.python-version`, and Dockerfile interpreter installs; new `check_workflow_tool_versions` monitors setup-uv `version:` and `node-version:` inputs. |

## 2026-10-03 update (sdk 1.51.0, uv 0.12.22, runtime pins)

| Component | From -> to | Changelog review decision |
| --- | --- | --- |
| openhands-sdk / openhands-tools | 1.50.1 -> 1.51.0 | All 18 commits in `v1.50.1..v1.51.0` reviewed. Bug fixes (prompt_cache_key via real provider, `/switch_llm` provider resolution, direct-routing classifier messages, `find_dotenv` assertion, `ACPAgentSettings.llm` deprecation) adopted automatically by the bump; plugin-load check passes unchanged. Not adopted: agent-profiles "tools-only control / persona replacement / resolve-and-finalize launch" (the plugin ships hooks and markdown agents, no agent-profiles wiring), tool-supplied system-prompt guidance (plugin registers only default SDK tools), OpenRouter verified provider (LLM profiles stay user-configured). SDK's pydantic bump lands transitively. |
| uv | 0.12.21 -> 0.12.22 | Adopted; relock hash-verification fix benefits `uv sync --locked` in CI. Not adopted: `UV_PYTHON_ARCH` (unused), `uv audit` preview flags (not wired into workflows), workspace-member lockfile recording (not a workspace repo). CPython 3.12.15 is available for future managed installs; no pin change. |
| ruff | 0.16.10 (unchanged) | Already resolved at 0.16.10 in the previous lock; zero diagnostics on this codebase. |
| anchore/sbom-action | v0.24.3 (unchanged) | Already pinned at the v0.24.3 commit since #54; verified, no change needed. |
| `@types/node` | 26.6.3 -> 26.6.4 | Types-only patch on the 26.x line; `tsc -p .` passes. |
| typescript | 7.1.0-dev.20261001.1 -> 7.1.0-dev.20261003.1 | Nightly channel (`next` dist-tag), no release notes by design; `tsc -p .` and `node --test test/` pass. |
| mcp | stays <2 (latest 2.3.0) | Still deferred: openhands-sdk 1.51.0 requires `fastmcp>=3.2.0,<4`, which caps `mcp<2.0`. Deferral entry refreshed, `review_by` kept at 2027-04-01. |
| transitive drift | various | `uv lock --upgrade` within constraints: boto3/botocore 1.43.108, cyclopts 5.1.1, fakeredis 2.39.0, filelock 4.0.9, google-auth-httplib2 0.4.4, litellm 1.103.2, markupsafe 3.0.4, openapi-pydantic 0.6.0, posthog 7.62.1, python-dotenv 1.2.4. No cap widenings required. |
