FROM python:3.12-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends git ca-certificates \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
COPY . .

# Executor-only file is not part of the pinned candidate snapshot under test.
# Remove it, recreate a clean local Git oracle from the remaining exact source bytes,
# then execute the repository's canonical static preflight.
RUN rm -f Dockerfile \
 && rm -rf .git \
 && git init \
 && git config user.name "SOS T1 Static Executor" \
 && git config user.email "t1-static@invalid.local" \
 && git add -A \
 && git commit -m "materialize pinned SOS candidate 79fd8c085a7bdd1a5993afd16d7a0dab54731f83" \
 && echo "T1_PINNED_SOURCE_SHA=79fd8c085a7bdd1a5993afd16d7a0dab54731f83" \
 && python3 tools/preflight_all.py \
 && echo "T1_STATIC_PREFLIGHT_PASS source_sha=79fd8c085a7bdd1a5993afd16d7a0dab54731f83"

CMD ["sh", "-c", "echo T1_STATIC_EXECUTOR_READY; sleep 120"]
