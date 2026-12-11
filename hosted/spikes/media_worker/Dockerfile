FROM --platform=linux/arm64 node@sha256:e9f565d32859f0cbfb52125eafe8be39390f24dac302dc3cdf566e8ba3ab21ee AS node
FROM --platform=linux/arm64 python@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df

# Only the tar produced by prepare_context.py is a supported build context.
ENV DEBIAN_FRONTEND=noninteractive PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && mkdir -p /opt/provenance /opt/worker /opt/engine /opt/models /input /job
COPY worker/ /opt/worker/
RUN python /opt/worker/provision.py apt-sources \
    && apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates chromium ffmpeg fonts-dejavu-core libgomp1 \
    && python /opt/worker/provision.py apt-record \
    && rm -rf /var/lib/apt/lists/*
COPY plugins/ /opt/engine/plugins/
COPY context-manifest.json /opt/provenance/context-manifest.json
RUN python /opt/worker/provision.py asr-requirements
RUN python -m pip install --require-hashes --no-build-isolation --no-cache-dir \
      --report /opt/provenance/pip-install.json \
      -r /tmp/requirements-asr.txt
WORKDIR /opt/engine/plugins/ai-editor/remotion
RUN npm ci --ignore-scripts --no-audit --no-fund \
    && ln -s /opt/engine/plugins/ai-editor/remotion/node_modules /opt/worker/node_modules \
    && python /opt/worker/provision.py assets \
    && chmod -R a-w /opt/engine /opt/worker /opt/models /opt/provenance
# Runtime contract: pass --user <uid>:<gid> (never root) and mount the private job
# directory at /work, plus /input/raw.mp4 and /job/config.json read-only for asr.
# Without a non-root user and read-only /work the worker fails closed (E_SANDBOX).
WORKDIR /opt/worker
ENTRYPOINT ["python", "/opt/worker/worker.py"]
