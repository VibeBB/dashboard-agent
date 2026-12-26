# Operations

AgentCanvas with OpenHands SDK 1.66 has a 300-second MCP client deadline.
Run gates or solver jobs expected to take longer through the plugin CLI
from the selected workspace. MCP workers have a 240-second execution budget
so timed-out calls leave time for cleanup before the client deadline.

## AgentCanvas MCP workspace binding

Every MCP tool call requires the absolute path of a workspace registered in
`$HOME/.openhands/workspaces.json` by default. Custom deployments can set
`OH_PERSISTENCE_DIR` in the broker process through operator-controlled
configuration; the bundled MCP configuration does not expand it from
conversation secrets. The registry includes registered projects within the
state's `agent-canvas/workspaces` directory.
The launcher rejects missing, unregistered,
parent and symlink paths. The Docker worker binds only that workspace.
This binding is not authenticated per conversation: the model can name any
registered workspace. Do not register workspaces that this agent must not access.

## 2026-12-26 bundled Node dependency deferrals

The npm-vendored copies are now patched in place to tar 7.5.24 and
http-cache-semantics 4.3.0. The affected pre-patch packages were tar
7.5.16 and 7.5.22 in Emscripten SDK 7.0.3 and Node 26.15.1 bundled npm.

tar 7.5.24 is the latest compatible 7.x release. tar 8 is not an in-place
replacement for npm because it removes the callback and Node-stream APIs
that npm and pacote still use, so only the advisory fixed in the 7.x line
(CVE-2026-140242) is cleared by the patch. The v8-only tar advisories in
the bundled Node block remain upstream-owned and expire **2027-01-23**.
Re-scan on an npm/nodejs-wheel/code-server migration to a compatible fixed
bundle or by the expiration date, whichever comes first, and remove the
entries once the findings clear. The http-cache-semantics 4.3.0 patch is a
direct cache-correctness fix and needs no waiver.


## Release process

Set up the `production` environment with at least one required reviewer,
administrator bypass disabled, and exactly one deployment policy: tag
`v*` (no branch policies).

1. Check that `git ls-remote --exit-code --tags origin refs/tags/vX.Y.Z` returns
   status 2 (no matching tag), then merge the version update through a PR.
2. Wait for the main-branch publisher to pass all image gates and attest the
   candidate. Push an unsigned `vX.Y.Z` tag on the verified main commit.
3. After CI and installation smoke pass, approve the `production` deployment.
   Publication rechecks the policy and the exact digest, refuses an existing
   Release (including a draft), and never creates or moves the Git tag.
4. Install from that Git tag as before. The launcher needs GitHub CLI
   (`gh`) with `gh attestation verify` and its `--bundle`, `--source-ref`,
   `--source-digest`, `--signer-workflow`, `--signer-digest`, and
   `--deny-self-hosted-runners` options. It uses network access to verify the
   per-version Release metadata and resolve the immutable `dashboard-tools`
   digest. The development lock is not a
   fallback for tags that require versioned metadata.

Default-branch installs, exact tag checkouts awaiting publication, and
legacy releases can use the checked-in lock
when both assets are absent and the version tag either lacks the verifier
or has no public Release yet. Once a public Release exists for a tag
containing the verifier, both assets are required. An exact tag checkout
also requires the signed source commit to match its local HEAD. A partial upload,
malformed metadata, failed signature, or network error stops execution
rather than falling back. Neither path resolves a mutable `:latest` tag.

Run the plugin launcher's `prewarm` command with Docker, network access, and
a GitHub CLI that provides `gh attestation trusted-root`. It verifies the Release
assets and pulls the immutable digest. Later commands can verify the cached
signed assets with the cached GitHub trust roots and use the local image offline.
Keep `gh` installed. To fetch and verify fresh metadata, remove the version's
archive under `~/.cache/vibebb/verified-releases/VibeBB/dashboard-agent/` and run `prewarm` online. A bad cache fails closed.

The release job publishes the immutable version tag and signed GitHub Release.
A separate protected job verifies the public metadata before moving `:latest`.
If verification or promotion fails, use **Re-run failed jobs** on that run
(or rerun **Verify published Release and promote latest** only). Approve its
`production` deployment if prompted. Do not rerun successful publication:
it refuses to modify the existing Release. A retry will not move `:latest`
back to an older tag once GitHub designates a newer Release as latest.

With a recent `gh` and a local checkout of the published tag, you can also
diagnose verification without changing GitHub or GHCR:

```bash
PYTHONPATH=plugins/dashboard/scripts python3 - <<'PY'
import subprocess
from pathlib import Path

from dashboard_release_image import IMAGE, resolve

metadata = resolve(Path("plugins/dashboard/.plugin/plugin.json"))
commit = subprocess.check_output(
    ["git", "rev-parse", "HEAD"], encoding="utf-8"
).strip()
if metadata.commit != commit:
    raise SystemExit("published metadata does not match the checked-out tag")
print(f"{IMAGE}@{metadata.digest}")
PY
```

Compare the printed digest with the candidate recorded by the release job.
If verification still fails or the digest differs, leave that Release
untouched and publish a fix on a new version tag.

## SBOM attestations

`publish-dashboard-images.yml` generates and attests a package-level SPDX-2.3
SBOM for the published tools digest and uploads the full Syft SBOM as a 90-day
workflow-run artifact. The lock stores the returned `sbom_attestation` URL,
which `locked-image-check.yml` verifies when
present; an absent URL warns and continues.
The attested SBOM omits file entries and relationships involving files to
stay below the 16 MiB limit.

## Launcher-side verification

`DASHBOARD_VERIFY_ATTESTATION` accepts `auto` (the default), `require`, or
`off`. Before pulling a lock-provided image, and on every `prewarm`, the
launcher uses `gh attestation verify` with the lock entry and publisher
workflow. `auto` prints one note and skips for an image override, missing
attestation, missing `gh`, or failed `gh auth status`; once verification
starts, failure or timeout prevents the pull. `require` makes skip conditions
errors, while `off` never verifies. Ordinary invocations do not re-verify a
locally present image, and `--warn` doctor paths never verify.

## Author and validate

Contracts are the source of truth. Validate the contract before generating
static projections:

```bash
uv run python -m dashboard validate examples/smart-kettle/smart-kettle.dash.json
uv run python -m dashboard generate examples/smart-kettle/smart-kettle.dash.json
uv run python -m dashboard check examples/smart-kettle/smart-kettle.dash.json
```

The generator writes the application, normalized runtime config, protocol
header and interchange JSON, WebMCP projection, and SHA-256 manifest into
`examples/<name>/out/<name>/`. If the contract declares `shell.tauri`, it
also writes a pinned Tauri v2 project to `out/<name>/tauri/`; otherwise no
Tauri scaffold is generated. The generated README documents prerequisites and
desktop/mobile commands.

## Local verification

Run Python tests, strict static checks, plugin loading, documentation checks,
and the dependency-free runtime tests as documented in [AGENTS.md](../AGENTS.md).
The full gate command additionally requires the generated app, Chromium,
Emscripten, and Servo:

```bash
uv run python -m dashboard gates examples/smart-kettle/smart-kettle.dash.json
```

The launcher accepts `DASHBOARD_LAUNCH_MODE=docker|host` (default `docker`).
Docker mode requires Docker and a resolvable tools image. Install Docker,
configure a dashboard tools image, and run `dashboard_launcher.py prewarm` to
prepare the default runtime. `host` is an explicit developer-only mode that
requires `DASHBOARD_SRC` to point to a source directory containing the
`dashboard` package; there is no automatic host fallback. `prewarm` pulls the
configured image independently of launch mode.

The `dashboard-tools` image pins those tools and runs full gates in an internal
Docker network without Internet egress. Its build downloads and checksum-verifies
Servo and installs Playwright Chromium; the launcher creates or verifies the
internal network before each container run. MCP contract and output paths are
resolved under `OPENHANDS_PROJECT_DIR`; paths outside the workspace or through
symlink components are rejected.

pytest selects subsets directly for a faster local check — `-k <expr>` or a
test path:

```bash
uv run pytest -q tests/test_gates.py
uv run pytest -q -k contract
```

Local `dashboard-tools` builds can reuse the CI-warmed registry buildcache; it
is a public `buildcache` tag, so no GHCR login is needed:

```bash
docker buildx build --load \
  -f docker/dashboard-tools.Dockerfile -t dashboard-tools:local \
  --cache-from type=registry,ref=ghcr.io/vibebb/dashboard-tools:buildcache \
  .
```

## CI and image provenance

## Device and WebMCP safety

Browser transport selection occurs only from an explicit user click. The
runtime does not expose device-selection operations through WebMCP. Hazardous
commands require browser confirmation and ACK-enabled commands wait for the
matching command ID and sequence number. Keep untrusted telemetry visibly
separate from control state.

## Container hardening

Three layers were adopted after a comparative evaluation of Lynis,
`docker build --check`, Trivy, Grype, Dockle, and hadolint:

- **Dockerfile lint** (`dockerfile-lint` job in `ci.yml`): hadolint
  v2.15.1 via `hadolint-action` v3.5.0 plus `docker build --check`
  (BuildKit built-in). `.hadolint.yaml` allows only docker.io and
  ghcr.io registries and waives DL3008 (exact deb pins rot when archives
  drop them; downloaded tools are already version+sha256 pinned).
- **Image scan on publish** (`publish-dashboard-images.yml`): Trivy
  v0.75.0 via `trivy-action` v0.36.0 scans the pushed digest for
  CRITICAL/HIGH fixable vulnerabilities, secrets, and misconfiguration,
  gated (`exit-code 1`), with SARIF uploaded to code scanning
  (`category: trivy-dashboard-tools`) and a full JSON report as an
  artifact. The action is SHA-pinned and `version:` is explicit — the
  March 2026 Trivy supply-chain compromise made both non-negotiable.
- **Weekly audit** (`container-audit.yml`, Mondays 03:27 UTC; also on
  pushes to `main` touching the audit workflow, `.trivyignore`,
  `docker/image-digests.json`, `docker/lynis-container.prf`, or
  `scripts/container_hardening_report.py`, and after each sweep merge):
  resolves the pinned digest via the explicit `dashboard_tools` key with
  the same structural validation `locked-image-check.yml` uses, retries
  `docker pull`, restores the Trivy DB from the weekly
  `cache-trivy-<iso-week>` key shared with the publisher,
  re-scans with a fresh vulnerability DB (new CVEs against the frozen
  image) sharing one `TRIVY_CACHE_DIR` across its scans, runs the Docker
  CIS compliance report (its nested `MisconfSummary` totals are read
  recursively; a 0/0 result fails the run instead of masquerading as
  coverage, and an empty report payload retries once), runs an
  informational in-image Lynis audit pinned to the
  3.1.7 commit `2e99f922` (a moved tag fails the checkout), aggregates
  `container-hardening.json` via `scripts/container_hardening_report.py`
  (artifact, also mirrored into the run summary), and edits/creates a
  "Container hardening report" issue.
  The issue closes automatically when fixable HIGH/CRITICAL findings
  reach zero. The Lynis Hardening Index is recorded as a trend metric
  only — its denominator shifts with container-skipped tests, so it
  never gates.

Not adopted, with reasons: `lynis audit dockerfile` (~6 greps, frozen
since 2018, subset of hadolint, hardening index always 1);
Dockle (v0.4.15 stale; its CIS-derived checks are covered by Trivy's
`--compliance docker-cis` report); Grype (equivalent for the SBOM path,
kept as fallback); checkov (redundant third linter); `cisofy/lynis`
Docker image (does not exist — Lynis runs from a pinned git clone);
non-root USER enforcement (`DS-0002`) and HEALTHCHECK enforcement
(`DS-0026`) — CI tools images, deferred policy decisions. The audit
report counts them as accepted policy failures so the unexpected-failure
count reflects only real regressions.

Changelog evaluation for the adopted pins is in the introducing PR.
Suppressions: `.hadolint.yaml` waivers above; `.trivyignore` holds
time-boxed finding IDs — entries must carry an `exp:` date and a
rationale line here when added.

The uv-managed CPython's bundled `pip` payload (vendored urllib3,
msgpack, setuptools — never invoked; dependencies install via `uv` and
the shipped venv is pip-less) is stripped in the `uv python install`
layer, so the publish gate stays clean without `.trivyignore` waivers.

First publish-gate firing (2026-10-03): 58 findings on the pushed
`dashboard-tools` digest. One Debian finding — `libpcre2-8-0`
10.46-1~deb13u2→u3 (CVE-2026-103111) — is fixed by an
`apt-get install --only-upgrade` in the Dockerfile (the pinned base
digest keeps shipping the old deb, so the upgrade has to land inside
the build). The remaining 57 sit inside vendored trees no upstream
release has patched yet: npm's bundled node_modules in emsdk's own
node and in the Node install's bundled npm (where tar 7.5.16 was the
CRITICAL — identical tree from the sha256-verified upstream tarball),
emscripten's eslint/tooling node_modules that `emcc` invokes at
runtime, and emsdk's vendored TypeScript go binary (`tsc`, built with
stdlib v1.26.4). Those carry per-CVE `exp:2027-01-03` waivers in
`.trivyignore` and re-check entries in
`scripts/dependency_update_deferrals.json` (docker-base
`emscripten/emsdk`, `node`).

2026-10-12: the publish gate's refreshed Trivy DB surfaced three new
stdlib IDs on the same tsgo binary (CVE-2026-78667/78669/97031, the Go
1.26.9 fix line). emsdk was bumped to 6.0.12 in this change, but 6.0.12
still vendors the same Go 1.26.4 tsgo — so the new IDs carry
`exp:2027-01-12` waivers and re-verify on each emsdk stage bump.

2026-10-18: the refreshed Trivy DB surfaced one more x/text HIGH on the
same vendored tsgo (CVE-2026-56851, `golang.org/x/text` v0.38.0 → fixed
in v0.41.0). Upstream cannot be rebuilt in-repo — the fix lands only when
emscripten revendors tsgo — so the ID joins the vendored-tsgo waiver
block with the block's `exp:2027-01-03` date.

2026-10-29: the refreshed Trivy DB surfaced undici CVE-2026-109383,
CVE-2026-109869 and CVE-2026-87018 in both bundled npm trees (the host
Node 26.13.0 npm and the emsdk stage's node 24.19.0 npm), plus vite
CVE-2026-112942 inside emsdk's vendored emscripten node_modules.
undici is patched in place to 6.29.1 in both trees (sha256-verified
registry tarball; npm 12.2.1 still vendors 6.29.0) and vite upgraded to
8.3.5 via `npm --prefix`, following the existing source-map-js patch
pattern. The jar-shaded guava inside
`google-closure-compiler-java/compiler.jar` (CVE-2026-102554) and one
new vendored-tsgo stdlib ID (CVE-2026-111943) cannot be fixed in-repo —
both join the waiver set with `exp:2027-01-28` dates and re-verify on
the next emsdk stage bump.

The weekly audit runs Lynis as container root (`--user 0`) with the
committed `docker/lynis-container.prf` profile, which skips tests that
are inapplicable inside a container (kernel/systemd/mounts/storage/
network/PAM/accounting are governed by the runtime flags below, not the
image fs). The profile keeps the Hardening Index meaningful as an
image-actionable metric instead of counting host-side state the image
cannot control; remaining suggestions are fixed in the Dockerfile
(`UMASK 027` in login.defs) or silenced only with a documented reason.

`dashboard_launcher.py` applies the runtime-hardening flags the
container profile defers to: `--network` on an internal
(no-egress) Docker network, `--user uid:gid`, `--cap-drop ALL`,
`--security-opt no-new-privileges`. A `--read-only` root filesystem
stays an optional hardening for callers that supply tmpfs for tools
that need scratch space.

### CIS baseline

The Trivy CIS compliance scan reports `DS-0002` (image runs as root) and
`DS-0026` (no `HEALTHCHECK`) on every tools image. Both are waived with
`exp:` entries in `.trivyignore`: these are CI build/tool containers, not
deployed services — workflows that need a non-root UID already run the
image with `docker run --user`, and batch tooling has no health endpoint
to probe. The waivers renew or get re-fixed by Dockerfile changes when
they lapse.

## CI runner network auditing

The publisher gates the candidate digest without modifying the development
lock. The tag workflow verifies the candidate again before promotion.

SPDX generation prefers the GHCR registry source, writes temporary data under
the runner's temporary directory, and disables file metadata. The publisher
removes file entries and relationships involving files to produce the
package-level SPDX-2.3 SBOM. A guard reports disk space and the attested SBOM
size after transformation and fails above 16 MiB; the full Syft SBOM is
uploaded as a 90-day workflow-run artifact.

## Repository settings

These checks depend on settings outside the workflow files:

## Python canary promotion policy

The `3.15` canary leg in `ci.yml` is advisory: step-level
`continue-on-error` converts its failure into a `::warning::` signal so a
forward-incompatible interpreter never blocks the gate chain. Promote it
to a required matrix leg only when all of these hold:

1. The interpreter is a stable release — release candidates and earlier
   pre-releases stay advisory.
2. Every required dependency publishes wheels carrying the new ABI tag.
   The blockers seen so far are `cadquery-ocp-novtk` (no `cp315` wheels)
   and PyO3-based transitive pins such as `fastuuid` via the OpenHands
   SDK. The leg detects the landing itself: it goes green once wheels
   exist.
3. Three consecutive green runs on main — weekly or push-triggered runs
   with no canary `::warning::` in their logs.

Promotion moves `3.15` into the required version list and drops the
`continue-on-error`/`::warning::` reporting step; record the adoption in
`docs/dependency-updates.md` where that file exists, otherwise in this
section. A regression after promotion is handled like any main CI
failure — the leg does not silently revert to advisory.

## Settings-level posture (recorded decisions)

The following live in repository Settings rather than code; they are
intentional for the solo-maintainer bot-merge workflow and are recorded
here so audits do not re-flag them:

## Dependency update sweep procedure

When sweeping dependencies to latest releases:

1. Refresh `EXPECTED` hashes from the repo's actual canonical files
   (`sha256sum`); never copy a value from another repo.
2. Regenerate every lockfile (`uv.lock` plus language-specific locks such
   as `runtime/package-lock.json` where present).
3. Grep the whole repo for the previous version literals to catch a
   second hardcoded copy outside the checker's covered files.
4. Verify heavyweight pins end-to-end (download the artifact and run it);
   "latest" is not always adoptable.
5. Newly fixable Debian CVEs can land between PR CI and the publish
   gate; done means post-merge publish and CI runs are green, not just
   the PR checks.

- 2026-10-29: Added a `pull_request` dry-run rehearsal
  to `publish-dashboard-images.yml` and `scripts/trivy_gate_triage.py`.
  Extended the dependency checker with a "bundled" surface tracking the
  undici version vendored inside the latest npm tarball (flags when the
  UNDICI_VERSION swap becomes removable) and newer undici releases.
- 2026-10-29: Added `scripts/lint_workflows_local.sh`, which runs
  the same pinned actionlint + zizmor checks as workflow-lint.yml locally
  before pushing workflow edits.

- 2026-11-29: Dependency sweep. sdk/tools `==1.63.1` -> `==1.64.1`, uv `==0.13.9`
  -> `==0.13.10`, zizmor `1.32.0` -> `1.33.1`, codeql-action v4.39.5,
  anchore/sbom-action v0.24.4 where used. Repo-specific updates: npm @types/node 26.6.6 -> 26.6.11; TypeScript nightly 7.1.0-dev.20261120.1 -> 7.1.0-dev.20261129.1.
  Full changelog review:
  [SDK v1.64.1 feature evaluation](research/sdk-v1.64.1-feature-evaluation.md).

- 2026-11-30: Dependency sweep. sdk/tools `==1.64.1` -> `==1.65.0`;
  Python lockfiles regenerated with current compatible transitive versions.
  Full changelog review:
  [SDK v1.65.0 feature evaluation](research/sdk-v1.65.0-feature-evaluation.md).

- 2026-12-10: Dependency sweep. sdk/tools `==1.66.0` -> `==1.67.0`,
  codeql-action v4.39.5 -> v4.39.6; Python lockfiles regenerated without a
  broad transitive upgrade. Repo-specific update: TypeScript dev snapshot 7.2.0-dev.20261206.1 -> 7.2.0-dev.20261209.1.
  Full changelog review:
  [SDK v1.67.0 feature evaluation](research/sdk-v1.67.0-feature-evaluation.md).

- 2026-12-26: Dependency sweep. mcp `2.3.0` -> `2.4.1`, harden-runner `v2.24.0` -> `v2.24.1`, and Python lockfiles were regenerated with uv 0.14.0, including checker-visible transitive maintenance updates. Heavyweight external artifacts were downloaded and hash-verified before pinning. The dependency checker reports zero non-deferred outdated rows after the sweep. Full changelog review: [dependency sweep 2026-12-26](research/dependency-sweep-2026-12-26.md).
  Repo-specific updates: Tauri scaffold Rust `1.100.1` -> `1.101.0`, ws `8.23.3` -> `8.23.4`, npm-vendored tar `7.5.24`, and http-cache-semantics `4.3.0`.

- 2026-12-18: Dependency sweep. sdk/tools `==1.67.0` -> `==1.73.1`,
  uv `==0.13.13` -> `==0.14.0`, pytest-xdist `3.8.0` -> `3.9.0`,
  ruff `0.17.6` -> `0.17.8`, and codeql-action v4.39.6 -> v4.39.7.
  Python lockfiles were regenerated with uv 0.14.0, including checker-visible
  transitive maintenance updates.
  The dependency checkers now parse uv dry-run update lines from stderr as well
  as stdout because uv 0.14.0 emits those lines on stderr; this keeps the
  transitive-drift surface exhaustive.
  Servo latest-version lookup now uses git tags instead of the GitHub release API,
  avoiding rate-limit-induced unknowns while retaining stable-tag filtering.
  Full shared changelog review:
  [SDK v1.73.1 feature evaluation](research/sdk-v1.73.1-feature-evaluation.md).
  Repo-specific updates: mruby `4.1.0` -> `4.1.1` (security-only fixes, no
  bytecode/API change); ws `8.23.1` -> `8.23.3` (remote DoS fixes plus
  extension/handshake correctness, adopted through the vendored npm patch);
  Node.js `26.15.0` -> `26.15.1`; Servo `v0.8.0` -> `v0.9.0`;
  Tauri stable scaffold crates/CLI; and Playwright `1.65.2` -> `1.66.1`. The complete Servo v0.9.0 notes were
  reviewed: WebDriver navigation/window reliability, popover/form/focus,
  layout, performance, and stability fixes are adopted implicitly; experimental
  WebGL2/entries/execCommand/font/vertical-writing features remain disabled.
  `servoshell --headless` and `--webdriver` remain supported in the extracted
  0.9.0 binary. The doctor now derives its Servo expectation from the
  Dockerfile pin, with `/opt/servo/VERSION` as the in-image fallback. Tauri 2.13.1/2.14.0/2.8.1 bring tray, deadlock, Windows
  command-registration, MSI registry, and Linux bundler fixes. The
  tauri-runtime-wry main-thread closure dispatch is a public Rust API break,
  but the generated scaffold uses the stock runtime and does not implement
  that API; no scaffold architecture change is adopted. Playwright 1.66.0
  retry/project-web-server/visible-locator/profile-connection/MP4/background
  page/lock APIs are available but not needed by the current runtime tests;
  its breaking async `waitForFunction`, aria-snapshot, and cookie-default-path
  changes do not affect the current tests (none use those surfaces). v1.66.1
  is a browser-roll/locale patch. Node 26.15.1 keeps npm 11.21.3 with tar
  7.5.22 and undici 6.29.1, so the vendored npm patching remains necessary.
  `@types/node` is a types-only patch and the TypeScript pin is a moving upstream nightly without a stable changelog;
  adoption is limited to compiler/type fixes, with no compiler-option change.

2026-12-18 publish-gate follow-up: the refreshed Trivy DB reports
CVE-2026-140097 in the emsdk-vendored vite 8.3.5. The image now patches
the vendored package closure to vite 8.3.8 plus rolldown and its Linux x64
binding 1.2.19 from sha256-verified npm tarballs; vite 8.3.6 through 8.3.8
and rolldown 1.2.17 through 1.2.19 changelogs were reviewed and contain no
API adoption needed by the Emscripten tooling. The checker tracks the
compatible vite 8.3.x and rolldown 1.2.x patch lines for these
upstream-internal emsdk packages. The feature-bearing vite 8.4.x and
rolldown 1.5.x lines are not adopted here; they belong to a future emsdk
rebase or a full vendored-closure review rather than a hidden deferral.
CVE-2026-97044/97047/97048/97049/97053
remain in the vendored tsgo Go runtime. The pinned emsdk stage is
already the current 7.0.3 release and these payload binaries cannot be rebuilt
safely in-repo without changing upstream's node_modules closure, so the IDs are
waived to 2027-03-18 and re-verified on the next emsdk stage bump.

2026-12-18 publish-cache hardening: the tools-image publish build now passes a
per-run `SECURITY_UPDATE_CACHE_BUSTER` build argument and the Dockerfile uses it
in the final apt security-refresh layer. This preserves cache reuse for heavy
toolchain/dependency layers while preventing a stale cached apt layer from
hiding security fixes that were published after the pinned base digest. Local
builds keep the deterministic `local` default.

2026-12-18 locked-image compatibility: doctor treats a legacy tools image
with a Servo payload but no `/opt/servo/VERSION` record as image-managed. Such
images predate the VERSION record, so doctor requires a working `servoshell
--version` rather than comparing the immutable old payload with the newer
checkout's next build pin.

2026-12-18 dependency-checker hardening: bundled npm package latest-version
selection now ignores prerelease versions instead of failing the whole lookup,
so a beta in a later major cannot hide stable patch drift in the pinned major.
