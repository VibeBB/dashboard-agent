# Third-party notices

This project is distributed under BSD-3-Clause. The dashboard-tools container
includes or invokes the following third-party software:

| Component | Pin or source | License / use |
| --- | --- | --- |
| Debian 13 (`debian:13-slim`) | `sha256:a29215f6a35e51e22adffa17f89e9d2ef06214e64a2bad10d765c46aea49f11f` | Debian packages; see Debian copyright files |
| Node.js | 26.14.0 upstream tarball (`node-v26.14.0-linux-x64.tar.xz`), sha256-verified at build (`NODE_VERSION`/`NODE_SHA256` args) | MIT |
| CPython | 3.14, installed by pinned uv | PSF-2.0 |
| uv | 0.13.10, index digest `sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f` | MIT / Apache-2.0 |
| Pydantic | `pydantic>=2` | MIT |
| MCP Python SDK | `mcp>=2` | MIT |
| jsonschema | `jsonschema>=4` | MIT |
| OpenHands SDK and tools | 1.65.0 (default sdk-check group) | MIT |
| TypeScript | 7.1.0-dev.20261129.1 | Apache-2.0 |
| esbuild | 0.28.2 | MIT |
| Playwright | 1.65.2 | Apache-2.0 |
| Chromium | Playwright 1.65.2 browser build | BSD-3-Clause and bundled notices |
| `@types/node` | 26.6.11 | MIT |
| `@types/web-bluetooth` | 0.0.22 | MIT |
| `@types/w3c-web-usb` | 1.0.14 | MIT |
| Emscripten SDK | 7.0.1, image digest `sha256:73aece2e0ab748487945ad117b79fc4d277e9f656e54fc800a9b1a0a6562715b` | MIT / UIUC |
| `cross-spawn` | 7.1.2 (in-place swap of emsdk/npm copies, `CROSS_SPAWN_VERSION`/`CROSS_SPAWN_SHA256`) | MIT |
| ws | 8.23.1 (in-place swap of the emsdk-vendored copy, `WS_VERSION`/`WS_SHA256`) | MIT |
| mruby | 4.1.0 release tarball with bundled Prism, sha256-verified at build (`MRUBY_VERSION`/`MRUBY_SHA256` args; provides `mrbc`) | MIT |
| mruby/c | master `2dec4802b09be1fc12f388d3c9267ffd9dc6c404` tarball, sha256-verified at build (`MRUBYC_REF`/`MRUBYC_SHA256` args; the release4.0.0 tag predates the emscripten HAL) | BSD-3-Clause |
| Servo | v0.8.0, SHA-256 `02a78892746e69bc39d471da2bb012fd8ce228e464cda5a017334d0e88c61de1` | MPL-2.0; unmodified binary invoked as a subprocess |
| GStreamer runtime packages | Debian 13 | LGPL-2.1-or-later |

Container package copyright and license texts are provided by Debian under
`/usr/share/doc`. Chromium's licenses are installed with the Playwright browser
cache.

## Optional generated Tauri scaffold dependencies

These packages are emitted only in a generated `out/<name>/tauri/` project;
they are not bundled in this repository. BLE and serial packages are included
only when the matching transport is declared.

| Component | Pin | License / use |
| --- | --- | --- |
| `@tauri-apps/api` | 2.12.1 | Apache-2.0 OR MIT; generated scaffold only |
| `@tauri-apps/cli` | 2.12.1 | Apache-2.0 OR MIT; generated scaffold only |
| `esbuild` | 0.28.2 | MIT; generated scaffold only |
| `@mnlphlp/plugin-blec` | 0.18.0 | MIT OR Apache-2.0; generated scaffold only, BLE |
| `tauri-plugin-serialplugin-api` | 3.0.7 | Apache-2.0 OR MIT; generated scaffold only, serial |
| Rust crate `tauri` | 2.12.1 | Apache-2.0 OR MIT; generated scaffold only |
| Rust crate `tauri-runtime` | 2.12.1 | Apache-2.0 OR MIT; generated scaffold only |
| Rust crate `tauri-runtime-wry` | 2.12.1 | Apache-2.0 OR MIT; generated scaffold only |
| Rust crate `tauri-macros` | 2.7.1 | Apache-2.0 OR MIT; generated scaffold only |
| Rust crate `tauri-build` | 2.7.1 | Apache-2.0 OR MIT; generated scaffold only |
| Rust crate `tauri-plugin-blec` | 0.18.0 | MIT OR Apache-2.0; generated scaffold only, BLE |
| Rust crate `tauri-plugin-serialplugin` | 3.0.7 | Apache-2.0 OR MIT; generated scaffold only, serial |

## Workflow security lint tools

- zizmor 1.33.1: MIT; downloaded as the pinned PyPI wheel by workflow lint and
  run unmodified against `.github/workflows`.
- actionlint 1.7.12: MIT; downloaded as the pinned release tarball by workflow
  lint and run unmodified against `.github/workflows`.
