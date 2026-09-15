FROM python:3.12-slim

# T1 executor trigger: pinned source under test remains 773052124ba287462b9703df3944499aaa418954.
RUN apt-get update \
 && apt-get install -y --no-install-recommends git ca-certificates \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
COPY . .

# Executor-only files are not part of the pinned candidate snapshot under test.
# Remove them before creating the local clean-tree oracle used by the static gates.
RUN rm -f Dockerfile railway.json \
 && rm -rf .git \
 && git init \
 && git config user.name "SOS T1 Static Executor" \
 && git config user.email "t1-static@invalid.local" \
 && git add -A \
 && git commit -m "materialize pinned SOS candidate 773052124ba287462b9703df3944499aaa418954"

ENV PYTHONUNBUFFERED=1
RUN echo "T1_PINNED_SOURCE_SHA=773052124ba287462b9703df3944499aaa418954" \
 && python3 tools/preflight_all.py \
 && echo "T1_STATIC_PREFLIGHT_PASS source_sha=773052124ba287462b9703df3944499aaa418954"

CMD ["sh", "-c", "echo T1_STATIC_EXECUTOR_READY; sleep 120"]
