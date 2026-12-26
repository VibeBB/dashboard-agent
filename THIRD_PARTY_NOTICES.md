# Third-party notices

This project is distributed under BSD-3-Clause. The dashboard-tools container
includes or invokes the following third-party software:

| Component | Pin or source | License / use |
| --- | --- | --- |
| Debian 13 (`debian:13-slim`) | `sha256:a29215f6a35e51e22adffa17f89e9d2ef06214e64a2bad10d765c46aea49f11f` | Debian packages; see Debian copyright files |
| Node.js | 26.15.1 upstream tarball (`node-v26.15.1-linux-x64.tar.xz`), sha256-verified at build (`NODE_VERSION`/`NODE_SHA256` args) | MIT |
| CPython | 3.14, installed by pinned uv | PSF-2.0 |
| uv | 0.14.0, index digest `sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f` | MIT / Apache-2.0 |
| Pydantic | `pydantic>=2` | MIT |
| MCP Python SDK | `mcp>=2` | MIT |
| jsonschema | `jsonschema>=4` | MIT |
| OpenHands SDK and tools | 1.73.1 (default sdk-check group) | MIT |
| TypeScript | 7.2.0-dev.20261217.1 | Apache-2.0 |
| esbuild | 0.28.2 | MIT |
| Playwright | 1.66.1 | Apache-2.0 |
| Chromium | Playwright 1.66.1 browser build | BSD-3-Clause and bundled notices |
| `@types/node` | 26.6.12 | MIT |
| `@types/web-bluetooth` | 0.0.22 | MIT |
| `@types/w3c-web-usb` | 1.0.14 | MIT |
| Emscripten SDK | 7.0.3, image digest `sha256:703408bd4840c3e2be1a774b7887bd2f70371e4be59c797a3de04e5e09144a11` | MIT / UIUC |
| `cross-spawn` | 7.1.2 (in-place swap of emsdk/npm copies, `CROSS_SPAWN_VERSION`/`CROSS_SPAWN_SHA256`) | MIT |
| tar | 7.5.24 (in-place swap of npm copies, `TAR_VERSION`/`TAR_SHA256`) | BlueOak-1.0.0 |
| http-cache-semantics | 4.3.0 (in-place swap of npm copies, `HTTP_CACHE_SEMANTICS_VERSION`/`HTTP_CACHE_SEMANTICS_SHA256`) | BSD-2-Clause |
| ws | 8.23.4 (in-place swap of the emsdk-vendored copy, `WS_VERSION`/`WS_SHA256`) | MIT |
| vite | 8.3.8 (in-place swap of the emsdk-vendored copy, `VITE_VERSION`/`VITE_SHA256`) | MIT |
| rolldown | 1.2.19 with `@rolldown/binding-linux-x64-gnu` 1.2.19 (in-place swap, `ROLLDOWN_VERSION`/`ROLLDOWN_SHA256`/`ROLLDOWN_BINDING_SHA256`) | MIT |
| mruby | 4.1.1 release tarball with bundled Prism, sha256-verified at build (`MRUBY_VERSION`/`MRUBY_SHA256` args; provides `mrbc`) | MIT |
| mruby/c | master `2dec4802b09be1fc12f388d3c9267ffd9dc6c404` tarball, sha256-verified at build (`MRUBYC_REF`/`MRUBYC_SHA256` args; the release4.0.0 tag predates the emscripten HAL) | BSD-3-Clause |
| Servo | v0.9.0, SHA-256 `c4426acafa27794883e852bda70a68abf04e26dbe1ffe8d8099571bba3bac9ab` | MPL-2.0; unmodified binary invoked as a subprocess |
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
| `@tauri-apps/api` | 2.13.0 | Apache-2.0 OR MIT; generated scaffold only |
| `@tauri-apps/cli` | 2.13.1 | Apache-2.0 OR MIT; generated scaffold only |
| `esbuild` | 0.28.2 | MIT; generated scaffold only |
| `@mnlphlp/plugin-blec` | 0.20.0 | MIT OR Apache-2.0; generated scaffold only, BLE |
| `tauri-plugin-serialplugin-api` | 4.2.6 | Apache-2.0 OR MIT; generated scaffold only, serial |
| Rust crate `tauri` | 2.13.1 | Apache-2.0 OR MIT; generated scaffold only |
| Rust crate `tauri-runtime` | 2.13.1 | Apache-2.0 OR MIT; generated scaffold only |
| Rust crate `tauri-runtime-wry` | 2.14.0 | Apache-2.0 OR MIT; generated scaffold only |
| Rust crate `tauri-macros` | 2.8.1 | Apache-2.0 OR MIT; generated scaffold only |
| Rust crate `tauri-build` | 2.8.1 | Apache-2.0 OR MIT; generated scaffold only |
| Rust crate `tauri-plugin-blec` | 0.20.0 | MIT OR Apache-2.0; generated scaffold only, BLE |
| Rust crate `tauri-plugin-serialplugin` | 4.2.6 | Apache-2.0 OR MIT; generated scaffold only, serial |

## Workflow security lint tools

- zizmor 1.33.1: MIT; downloaded as the pinned PyPI wheel by workflow lint and
  run unmodified against `.github/workflows`.
- actionlint 1.7.12: MIT; downloaded as the pinned release tarball by workflow
  lint and run unmodified against `.github/workflows`.
