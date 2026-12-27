FROM ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f AS uv

FROM emscripten/emsdk:7.0.5@sha256:b65cf3fb6a6737d45401458342164e1e5a1f20b5917bc4dc6c445bae6a0f10c1 AS emscripten

# mruby/mrubyc build stage: mrbc compiles UX .rb sources into bytecode
# that the Emscripten leg links into the mruby/c WASM VM. Mirrors the
# pins in firmware-agent (mruby 4.1.1, mrubyc master for the
# emscripten HAL).
FROM debian:13-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS mruby

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

ARG MRUBY_VERSION=4.1.1
ARG MRUBY_SHA256=6cda5e4653568443f92006a0e46febd746098bd789ebac1feafa2498b953f299
ARG MRUBYC_REF=2dec4802b09be1fc12f388d3c9267ffd9dc6c404
ARG MRUBYC_SHA256=0860de6a2b4e8adf682e14f3e0f1df7114abdb8749be23ea39cf0133f5b16b84

RUN apt-get -o Acquire::Retries=5 update \
    && apt-get -o Acquire::Retries=5 install --no-install-recommends -y \
        bison \
        build-essential \
        ca-certificates \
        curl \
        ruby \
    && rm -rf /var/lib/apt/lists/*

RUN curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/mruby.tar.gz \
        "https://github.com/mruby/mruby/releases/download/${MRUBY_VERSION}/mruby-${MRUBY_VERSION}.tar.gz" \
    && echo "${MRUBY_SHA256}  /tmp/mruby.tar.gz" | sha256sum --check \
    && mkdir -p /opt/mruby-src /opt/mruby/bin \
    && tar -xzf /tmp/mruby.tar.gz -C /opt/mruby-src --strip-components=1 \
    && curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/mrubyc.tar.gz \
        "https://github.com/mrubyc/mrubyc/archive/${MRUBYC_REF}.tar.gz" \
    && echo "${MRUBYC_SHA256}  /tmp/mrubyc.tar.gz" | sha256sum --check \
    && mkdir -p /opt/mrubyc \
    && tar -xzf /tmp/mrubyc.tar.gz -C /opt/mrubyc --strip-components=1 \
    && rm /tmp/mruby.tar.gz /tmp/mrubyc.tar.gz

WORKDIR /opt/mruby-src
RUN ruby ./minirake -j"$(nproc)" && cp build/host/bin/mrbc /opt/mruby/bin/mrbc \
    && PATH=/opt/mruby/bin:$PATH CFLAGS="-DMRBC_SUPPORT_OP_EXT=1" make -C /opt/mrubyc

FROM debian:13-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979

ARG IMAGE_REVISION=unknown
ARG NODE_VERSION=26.15.1
# sha256 of https://nodejs.org/dist/v26.15.1/node-v26.15.1-linux-x64.tar.xz
ARG NODE_SHA256=382e7f8a496c242fcfa2063d23d7904cb5b0629a6cb059e26548f047511e41ae
# Patch the host and emsdk npm copies from a sha256-verified registry tarball.
ARG UNDICI_VERSION=6.29.2
# sha256 of https://registry.npmjs.org/undici/-/undici-6.29.2.tgz
ARG UNDICI_SHA256=34fa0efc6d579df3d7519bdcd17ada0d9f5dfe5f655b76481a2bd5c9e43e76fb
# Emscripten tooling (and any bundled npm copy) vendors cross-spawn 7.0.6
# (CVE-2026-137199); patched in place below from a sha256-verified registry
# tarball.
ARG CROSS_SPAWN_VERSION=7.1.2
# sha256 of https://registry.npmjs.org/cross-spawn/-/cross-spawn-7.1.2.tgz
ARG CROSS_SPAWN_SHA256=0410553aef3843250cad63603c4d808217ac1ed9f16381879b8617696f64c101
# npm's vendored tar 7.x line remains ABI/API-compatible with the npm trees
# here; tar 8 removes the callback/Node-stream API npm and pacote use.
ARG TAR_VERSION=7.5.24
# sha256 of https://registry.npmjs.org/tar/-/tar-7.5.24.tgz
ARG TAR_SHA256=c6720e7bb10839d1bc01261741b12ec0e5f46d16f15f5e5691ce6bae561d85f6
ARG HTTP_CACHE_SEMANTICS_VERSION=4.3.0
# sha256 of https://registry.npmjs.org/http-cache-semantics/-/http-cache-semantics-4.3.0.tgz
ARG HTTP_CACHE_SEMANTICS_SHA256=d75e1e6a11587954da5e2f0e2b5c4b397a16d28cc2f7bdf64e9027fc2fe593ee
ARG WS_VERSION=8.23.4
ARG WS_SHA256=59990f8b4b3109a7ad3ce00796bf5bfc59a87e2897e9d104b799e0517339ac76
# The emsdk stage still vendors vite 8.3.5 (CVE-2026-140097). Patch vite and
# the rolldown package/binding it requires in place from sha256-verified
# registry tarballs until the emsdk stage rebases.
ARG VITE_VERSION=8.3.8
ARG VITE_SHA256=96b14ea41f889b70b1ccf74dd5861e365816fce8632c5073ce8d70c90509738b
ARG ROLLDOWN_VERSION=1.2.19
ARG ROLLDOWN_SHA256=f9a8f5065c938c361c9cc5cabc8da4e378fdd13d36bd63c56892a0fa2da9d43c
ARG ROLLDOWN_BINDING_SHA256=0e190f8d423a92ec707b65712372556f6740db159491e2df1da89d012f71d83e
ARG SERVO_URL=https://github.com/servo/servo/releases/download/v0.9.0/servo-x86_64-linux-gnu.tar.gz
ARG SERVO_SHA256=c4426acafa27794883e852bda70a68abf04e26dbe1ffe8d8099571bba3bac9ab

# Fail the build when the left side of a verification pipe (curl|sha256sum)
# breaks instead of silently passing the right side.
SHELL ["/bin/bash", "-o", "pipefail", "-c"]

ENV EMSDK=/emsdk \
    EM_CACHE=/opt/emscripten-cache \
    HOME=/tmp \
    PATH="/opt/dashboard/.venv/bin:/opt/servo/servo:/opt/mruby/bin:/emsdk:/emsdk/upstream/emscripten:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" \
    DASHBOARD_MRUBYC_DIR=/opt/mrubyc \
    SERVO_BIN=/opt/servo/servo/servoshell \
    PYTHONPYCACHEPREFIX=/tmp/dashboard-pycache \
    PLAYWRIGHT_BROWSERS_PATH=/opt/playwright \
    UV_PYTHON_INSTALL_DIR=/opt/uv-python

LABEL org.opencontainers.image.source="https://github.com/VibeBB/dashboard-agent" \
      org.opencontainers.image.licenses="BSD-3-Clause" \
      org.opencontainers.image.revision="${IMAGE_REVISION}" \
      dashboard.node.version="${NODE_VERSION}"

COPY --from=uv /uv /uvx /usr/local/bin/
COPY --from=emscripten /emsdk /emsdk
COPY --from=mruby /opt/mruby /opt/mruby
COPY --from=mruby /opt/mrubyc /opt/mrubyc

# Apply every Debian security fix available at build time so the publish
# Trivy gate cannot trip on fixable advisories released after the base
# digest was pinned (apt always pulls the latest published fix).
RUN for attempt in 1 2 3 4 5; do \
        apt-get -o Acquire::Retries=5 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 update \
        && apt-get -o Acquire::Retries=5 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 install --no-install-recommends -y \
            ca-certificates \
            curl \
            git \
            # Ships in the digest-pinned base image; listed so apt upgrades it to
            # the security build (CVE-2026-136270, fixed in 2.41-12+deb13u6).
            libc-bin \
            libc6 \
            python3 \
            python3-venv \
            libdbus-1-3 \
            libegl1 \
            libgl1-mesa-dri \
            libgstreamer1.0-0 \
            libgstreamer-gl1.0-0 \
            libgstreamer-plugins-bad1.0-0 \
            libgstreamer-plugins-base1.0-0 \
            libgtk-3-0 \
            libwayland-client0 \
            libx11-6 \
            libxcomposite1 \
            libxdamage1 \
            libxext6 \
            libxfixes3 \
            libxkbcommon0 \
            libxrandr2 \
            libxrender1 \
            fonts-dejavu-core \
            xz-utils \
            libatomic1 \
        && apt-get -o Acquire::Retries=5 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 upgrade -y --no-install-recommends \
        && rm -rf /var/lib/apt/lists/* \
        && break; \
        [ "$attempt" = 5 ] && exit 1; \
        echo "::warning::apt update+install attempt ${attempt} failed; retrying"; \
        sleep $((attempt * 30)); \
    done

# Node.js official tarball — the same sha256-verified external-download
# pattern as the other tools in this image (and the ux-tools migration).
# Provides /usr/local/bin/{node,nodejs,npm,npx} with npm bundled; libatomic1
# above is required by the x64 node binary. The openssl archs prune mirrors
# the upstream image's ~34MB header cleanup.
RUN curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/node.tar.xz \
        "https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-x64.tar.xz" \
    && echo "${NODE_SHA256}  /tmp/node.tar.xz" | sha256sum --check \
    && tar -xJf /tmp/node.tar.xz -C /usr/local --strip-components=1 --no-same-owner \
    && rm -f /tmp/node.tar.xz \
    && ln -s /usr/local/bin/node /usr/local/bin/nodejs \
    && find /usr/local/include/node/openssl/archs -mindepth 1 -maxdepth 1 \
        ! -name "linux-x86_64" -exec rm -rf {} + \
    && ldd /usr/local/bin/node | tee /tmp/node-ldd.txt \
    && ! grep -F "not found" /tmp/node-ldd.txt \
    && node --version | grep -Fx "v${NODE_VERSION}" \
    && npm --version \
    && mkdir -p /usr/share/doc/node \
    && printf '%s\n' \
        "source=https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-x64.tar.xz" \
        "version=v${NODE_VERSION}" \
        > /usr/share/doc/node/SOURCE

# Patch undici inside both bundled npm trees in place — the host
# /usr/local npm and the emsdk stage's own node 24.19.0 npm — following
# npm's vendored tree (patch-level bump within its vendored major), not
# upstream latest. Drop this once the bundled npms vendor the fix.
RUN for npm_root in /usr/local/lib/node_modules/npm/node_modules \
        /emsdk/node/*/lib/node_modules/npm/node_modules; do \
        test -d "$npm_root/undici" \
        && curl --fail --location --silent --show-error \
            --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
            --output /tmp/undici.tgz \
            "https://registry.npmjs.org/undici/-/undici-${UNDICI_VERSION}.tgz" \
        && echo "${UNDICI_SHA256}  /tmp/undici.tgz" | sha256sum --check \
        && rm -rf "${npm_root}/undici" \
        && mkdir -p "${npm_root}/undici" \
        && tar -xzf /tmp/undici.tgz -C "${npm_root}/undici" --strip-components=1 \
        && rm -f /tmp/undici.tgz \
        && grep -F "\"version\": \"${UNDICI_VERSION}\"" "${npm_root}/undici/package.json"; \
    done \
    && curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/cross-spawn.tgz \
        "https://registry.npmjs.org/cross-spawn/-/cross-spawn-${CROSS_SPAWN_VERSION}.tgz" \
    && echo "${CROSS_SPAWN_SHA256}  /tmp/cross-spawn.tgz" | sha256sum --check \
    && find /usr/local/lib/node_modules/npm/node_modules /emsdk -type d -name cross-spawn > /tmp/cross-spawn.list \
    && test -s /tmp/cross-spawn.list \
    && failed=0 \
    && while IFS= read -r target; do \
        rm -rf "${target}" \
        && mkdir -p "${target}" \
        && tar -xzf /tmp/cross-spawn.tgz -C "${target}" --strip-components=1 \
        && grep -F "\"version\": \"${CROSS_SPAWN_VERSION}\"" "${target}/package.json" \
        || failed=1; \
    done < /tmp/cross-spawn.list \
    && test "${failed}" -eq 0 \
    && rm -f /tmp/cross-spawn.tgz /tmp/cross-spawn.list \
    && curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/node-tar.tgz "https://registry.npmjs.org/tar/-/tar-${TAR_VERSION}.tgz" \
    && echo "${TAR_SHA256}  /tmp/node-tar.tgz" | sha256sum --check \
    && find /usr/local/lib/node_modules/npm/node_modules /emsdk -type d -path '*/npm/node_modules/tar' > /tmp/node-tar.list \
    && test -s /tmp/node-tar.list \
    && failed=0 \
    && while IFS= read -r target; do \
        rm -rf "${target}" \
        && mkdir -p "${target}" \
        && tar -xzf /tmp/node-tar.tgz -C "${target}" --strip-components=1 \
        && grep -F "\"version\": \"${TAR_VERSION}\"" "${target}/package.json" \
        || failed=1; \
    done < /tmp/node-tar.list \
    && test "${failed}" -eq 0 \
    && rm -f /tmp/node-tar.tgz /tmp/node-tar.list \
    && curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/http-cache-semantics.tgz \
        "https://registry.npmjs.org/http-cache-semantics/-/http-cache-semantics-${HTTP_CACHE_SEMANTICS_VERSION}.tgz" \
    && echo "${HTTP_CACHE_SEMANTICS_SHA256}  /tmp/http-cache-semantics.tgz" | sha256sum --check \
    && find /usr/local/lib/node_modules/npm/node_modules /emsdk -type d -path '*/npm/node_modules/http-cache-semantics' > /tmp/http-cache-semantics.list \
    && test -s /tmp/http-cache-semantics.list \
    && failed=0 \
    && while IFS= read -r target; do \
        rm -rf "${target}" \
        && mkdir -p "${target}" \
        && tar -xzf /tmp/http-cache-semantics.tgz -C "${target}" --strip-components=1 \
        && grep -F "\"version\": \"${HTTP_CACHE_SEMANTICS_VERSION}\"" "${target}/package.json" \
        || failed=1; \
    done < /tmp/http-cache-semantics.list \
    && test "${failed}" -eq 0 \
    && rm -f /tmp/http-cache-semantics.tgz /tmp/http-cache-semantics.list \
    && curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/ws.tgz "https://registry.npmjs.org/ws/-/ws-${WS_VERSION}.tgz" \
    && echo "${WS_SHA256}  /tmp/ws.tgz" | sha256sum --check \
    && target=/emsdk/upstream/emscripten/node_modules/ws \
    && test -f "${target}/package.json" \
    && rm -rf "${target}" \
    && mkdir -p "${target}" \
    && tar -xzf /tmp/ws.tgz -C "${target}" --strip-components=1 \
    && grep -F "\"version\": \"${WS_VERSION}\"" "${target}/package.json" \
    && rm -f /tmp/ws.tgz

# vite 8.3.8 carries the CVE-2026-140097 fix and requires rolldown 1.2.19.
# Preserve vite's nested dependency closure (notably its picomatch 4.x copy)
# while replacing the sha256-verified package payloads in the vendored tree.
RUN curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/vite.tgz "https://registry.npmjs.org/vite/-/vite-${VITE_VERSION}.tgz" \
    && curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/rolldown.tgz "https://registry.npmjs.org/rolldown/-/rolldown-${ROLLDOWN_VERSION}.tgz" \
    && curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/rolldown-binding.tgz "https://registry.npmjs.org/@rolldown/binding-linux-x64-gnu/-/binding-linux-x64-gnu-${ROLLDOWN_VERSION}.tgz" \
    && echo "${VITE_SHA256}  /tmp/vite.tgz" | sha256sum --check \
    && echo "${ROLLDOWN_SHA256}  /tmp/rolldown.tgz" | sha256sum --check \
    && echo "${ROLLDOWN_BINDING_SHA256}  /tmp/rolldown-binding.tgz" | sha256sum --check \
    && root=/emsdk/upstream/emscripten/node_modules \
    && target="${root}/vite" \
    && test -f "${target}/package.json" \
    && if [ -d "${target}/node_modules" ]; then cp -a "${target}/node_modules" /tmp/vite-node_modules; fi \
    && rm -rf "${target}" \
    && mkdir -p "${target}" \
    && tar -xzf /tmp/vite.tgz -C "${target}" --strip-components=1 \
    && if [ -d /tmp/vite-node_modules ]; then mv /tmp/vite-node_modules "${target}/node_modules"; fi \
    && grep -F "\"version\": \"${VITE_VERSION}\"" "${target}/package.json" \
    && target="${root}/rolldown" \
    && test -f "${target}/package.json" \
    && rm -rf "${target}" \
    && mkdir -p "${target}" \
    && tar -xzf /tmp/rolldown.tgz -C "${target}" --strip-components=1 \
    && grep -F "\"version\": \"${ROLLDOWN_VERSION}\"" "${target}/package.json" \
    && target="${root}/@rolldown/binding-linux-x64-gnu" \
    && test -f "${target}/package.json" \
    && rm -rf "${target}" \
    && mkdir -p "${target}" \
    && tar -xzf /tmp/rolldown-binding.tgz -C "${target}" --strip-components=1 \
    && grep -F "\"version\": \"${ROLLDOWN_VERSION}\"" "${target}/package.json" \
    && rm -f /tmp/vite.tgz /tmp/rolldown.tgz /tmp/rolldown-binding.tgz

RUN curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/servo.tar.gz "${SERVO_URL}" \
    && echo "${SERVO_SHA256}  /tmp/servo.tar.gz" | sha256sum --check \
    && mkdir -p /opt/servo \
    && tar -xzf /tmp/servo.tar.gz -C /opt/servo \
    && rm /tmp/servo.tar.gz \
    && test -x /opt/servo/servo/servoshell \
    && echo "${SERVO_URL}" | sed -n 's#.*/download/v\([^/]*\)/.*#\1#p' > /opt/servo/VERSION \
    && test -s /opt/servo/VERSION \
    && ldd /opt/servo/servo/servoshell | tee /tmp/servo-ldd.txt \
    && ! grep -F "not found" /tmp/servo-ldd.txt

WORKDIR /opt/dashboard
COPY pyproject.toml uv.lock .python-version README.md LICENSE ./
COPY src ./src
COPY runtime ./runtime
COPY examples ./examples
COPY scripts ./scripts
COPY docker/dashboard-tools-entrypoint.sh /usr/local/bin/dashboard-entrypoint
# The uv-managed CPython bundles pip with vendored copies of urllib3,
# msgpack, and setuptools that nothing in the image invokes — dependencies
# install via uv and the shipped venv is pip-less — so strip the payload
# instead of shipping unused vulnerable vendored packages.
RUN uv python install 3.14 \
    && rm -rf /opt/uv-python/bin/pip* \
              /opt/uv-python/cpython-*/bin/pip* \
              /opt/uv-python/cpython-*/lib/python3.*/site-packages/pip \
              /opt/uv-python/cpython-*/lib/python3.*/site-packages/pip-*.dist-info \
              /opt/uv-python/cpython-*/lib/python3.*/ensurepip \
              /root/.cache/uv \
    && uv sync --locked --no-dev --no-group sdk-check

WORKDIR /opt/dashboard/runtime
RUN npm ci \
    && npx playwright install --with-deps chromium \
    && npx tsc -p . \
    && node --test test/

WORKDIR /opt/dashboard
RUN python -m dashboard generate examples/smart-kettle/smart-kettle.dash.json \
    && python -m dashboard generate examples/bench-meter/bench-meter.dash.json \
    && emcc --version \
    && node --version \
    && /opt/servo/servo/servoshell --version

RUN python - <<'PY'
import shutil
import tempfile
from pathlib import Path

from dashboard.wasm import build_codec_parity

output = Path(tempfile.mkdtemp(prefix="dashboard-wasm-cache-", dir="/tmp"))
try:
    result = build_codec_parity(Path("/opt/dashboard"), output)
    if not result.ok:
        raise SystemExit(result.detail)
finally:
    shutil.rmtree(output, ignore_errors=True)
PY


# Refresh apt security fixes after the heavy dependency layers. The publish
# workflow passes a per-run cache buster so this intentionally cheap layer
# cannot reuse a stale cached apt archive state.
ARG SECURITY_UPDATE_CACHE_BUSTER=local
RUN : "${SECURITY_UPDATE_CACHE_BUSTER}" \
    && for attempt in 1 2 3 4 5; do \
        apt-get -o Acquire::Retries=5 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 update \
        && apt-get -o Acquire::Retries=5 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 upgrade -y --no-install-recommends \
        && rm -rf /var/lib/apt/lists/* \
        && break; \
        [ "$attempt" = 5 ] && exit 1; \
        echo "::warning::apt security-refresh attempt ${attempt} failed; retrying"; \
        sleep $((attempt * 30)); \
    done

# Tighten the login.defs umask to 027 (Lynis AUTH-9328): the image has no
# interactive users, so files created at runtime stay group-readable only.
RUN printf 'UMASK 027\n' >> /etc/login.defs

RUN chmod -R a+rX \
        /emsdk \
        /opt/dashboard \
        /opt/mruby \
        /opt/mrubyc \
        /opt/emscripten-cache \
        /opt/playwright \
        /opt/servo \
        /opt/uv-python \
    && chmod a+rx /usr/local/bin/dashboard-entrypoint

# CIS Docker DS-0026: the image is a batch CLI, not a long-running service —
# mark the absence of a probe explicitly instead of leaving it undefined.
HEALTHCHECK NONE

ENTRYPOINT ["/usr/local/bin/dashboard-entrypoint"]
