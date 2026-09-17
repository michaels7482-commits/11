#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"
OUT_DIR="${SOS_PUBLIC_EVIDENCE_DIR:-$ROOT/dist/public-visibility}"
mkdir -p "$OUT_DIR"

FAILS=0
WARNINGS=0
fail() { echo "FAIL  $1" >&2; FAILS=$((FAILS + 1)); }
warn() { echo "WARN  $1" >&2; WARNINGS=$((WARNINGS + 1)); }
pass() { echo "PASS  $1"; }

# 1) Public Git history exposes commit author/committer metadata. Never print raw emails;
# only count non-noreply identities so the gate itself cannot leak personal metadata.
NON_NOREPLY_EMAIL_COUNT="$(
  git log --all --format='%ae%n%ce' \
    | sed '/^$/d' \
    | sort -u \
    | awk '
        /@users\.noreply\.github\.com$/ { next }
        /^github-actions(\[bot\])?@/ { next }
        { count += 1 }
        END { print count + 0 }
      '
)"
if [ "$NON_NOREPLY_EMAIL_COUNT" = "0" ]; then
  pass "commit metadata uses public-safe/noreply email identities"
else
  fail "git history contains $NON_NOREPLY_EMAIL_COUNT unique non-noreply author/committer email identity(ies); direct visibility flip would expose them"
fi

# 2) Files that should never be tracked into a public source tree.
TRACKED_SENSITIVE_RE='(^|/)(\.env($|\.)|local\.properties$|google-services\.json$|.*\.(jks|keystore|p12|pfx|pem|key)$|service[-_]?account.*\.json$)'
TRACKED_SENSITIVE="$(git ls-files | grep -Ei "$TRACKED_SENSITIVE_RE" || true)"
if [ -z "$TRACKED_SENSITIVE" ]; then
  pass "no tracked secret/local credential file classes"
else
  printf '%s\n' "$TRACKED_SENSITIVE" | sed 's#^#tracked-sensitive-file: #' > "$OUT_DIR/tracked_sensitive_files.txt"
  fail "tracked secret/local credential filename(s) detected; see redacted-by-name receipt"
fi

# 3) High-confidence credential markers in the CURRENT tree. Print filenames only.
CURRENT_SECRET_FILES="$OUT_DIR/current_secret_pattern_files.txt"
: > "$CURRENT_SECRET_FILES"
PATTERN='-----BEGIN (RSA |EC |OPENSSH |)?PRIVATE KEY-----|(^|[^A-Za-z0-9])(ghp_|github_pat_|AIza[0-9A-Za-z_-]{20,}|sk-[A-Za-z0-9_-]{20,})'
set +e
git grep -I -l -E "$PATTERN" -- . > "$CURRENT_SECRET_FILES" 2>/dev/null
GREP_RC=$?
set -e
if [ "$GREP_RC" -eq 0 ] && [ -s "$CURRENT_SECRET_FILES" ]; then
  fail "high-confidence credential/private-key marker exists in current tracked tree; filenames recorded only"
elif [ "$GREP_RC" -eq 1 ]; then
  pass "no high-confidence credential markers in current tracked tree"
else
  fail "current-tree credential scan could not complete safely (git grep rc=$GREP_RC)"
fi

# 4) Deleted history is still exposed when a repository becomes public. Scan every reachable
# commit for the same high-confidence markers, but record commit IDs + filenames only.
HISTORY_SECRET_FILES="$OUT_DIR/history_secret_pattern_hits.txt"
: > "$HISTORY_SECRET_FILES"
while IFS= read -r commit; do
  [ -n "$commit" ] || continue
  set +e
  MATCHES="$(git grep -I -l -E "$PATTERN" "$commit" -- . 2>/dev/null)"
  RC=$?
  set -e
  if [ "$RC" -eq 0 ] && [ -n "$MATCHES" ]; then
    while IFS= read -r path; do
      [ -n "$path" ] && printf '%s %s\n' "$commit" "$path" >> "$HISTORY_SECRET_FILES"
    done <<< "$MATCHES"
  elif [ "$RC" -ne 1 ]; then
    fail "history credential scan failed at commit $commit (git grep rc=$RC)"
    break
  fi
done < <(git rev-list --all)

if [ -s "$HISTORY_SECRET_FILES" ]; then
  HISTORY_HITS="$(wc -l < "$HISTORY_SECRET_FILES" | tr -d ' ')"
  fail "high-confidence credential/private-key marker found in reachable history ($HISTORY_HITS commit/file hit(s)); values were not printed"
else
  pass "no high-confidence credential markers in reachable history"
fi

# 5) Public visibility is also a product/licensing decision. The gate requires explicit
# opt-in even after technical privacy checks pass; automation may not silently flip it.
if [ "${SOS_EXPLICIT_PUBLIC_VISIBILITY_APPROVAL:-0}" = "1" ]; then
  pass "explicit public-visibility approval token present"
else
  fail "explicit public-visibility approval token absent; automation must not make repository public"
fi

python3 - "$OUT_DIR/public_visibility_preflight.json" "$FAILS" "$WARNINGS" "$NON_NOREPLY_EMAIL_COUNT" \
  "$CURRENT_SECRET_FILES" "$HISTORY_SECRET_FILES" <<'PY'
import datetime
import json
import pathlib
import sys

out, failures, warnings, non_noreply, current_path, history_path = sys.argv[1:]
def lines(path):
    p = pathlib.Path(path)
    return len([x for x in p.read_text(encoding="utf-8").splitlines() if x]) if p.exists() else 0
payload = {
    "gate": "G-PUBLIC-PRIVACY",
    "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
    "non_noreply_commit_email_identity_count": int(non_noreply),
    "current_secret_pattern_file_count": lines(current_path),
    "history_secret_pattern_hit_count": lines(history_path),
    "explicit_approval_required": True,
    "failures": int(failures),
    "warnings": int(warnings),
    "result": "PASS" if int(failures) == 0 else "FAIL",
}
pathlib.Path(out).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
PY

if [ "$FAILS" -ne 0 ]; then
  echo "PUBLIC_VISIBILITY_PREFLIGHT_FAIL failures=$FAILS receipt=$OUT_DIR/public_visibility_preflight.json" >&2
  exit 1
fi

echo "PUBLIC_VISIBILITY_PREFLIGHT_PASS receipt=$OUT_DIR/public_visibility_preflight.json"
