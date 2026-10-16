"""Minimal cross-job audit linkage patch builder, QA-only. Refuses changed baseline/overwrite."""
from pathlib import Path
import hashlib
HERE = Path(__file__).resolve().parent
src = HERE / "receipt_authority_v2.py"
out = HERE / "receipt_authority_v2_crossjob_candidate_20261016.py"
expected = "a717e2906bf41b40ff3ee6cd4c2d7f3b1a5b8c960e62c2f51cc8fced3df70e85"
raw = src.read_bytes()
sha = hashlib.sha256(raw).hexdigest()
if sha != expected:
    raise SystemExit("STOP: unexpected preimage sha="+sha)
if out.exists():
    raise SystemExit("STOP: no overwrite of candidate")
code = raw.decode("utf-8")
def repl(old, new):
    global code
    n = code.count(old)
    if n != 1:
        raise SystemExit("STOP: patch anchor not unique: "+str(n)+" "+old[:80])
    code = code.replace(old, new, 1)
repl(
    'def _authority(conn, p, now):',
    '''def _audit_payload_scope(payload_json, p):
    """Demand explicit authenticated event-to-job and event-to-mission identity."""
    def no_duplicate_keys(pairs):
        record = {}
        for key, value in pairs:
            if key in record:
                raise ValueError("Duplicate audit payload key")
            record[key] = value
        return record
    try:
        details = json.loads(payload_json, object_pairs_hook=no_duplicate_keys)
    except (TypeError, ValueError):
        return False
    return (type(details) is dict
            and type(details.get("job_id")) is str
            and type(details.get("mission_id")) is str
            and details["job_id"] == p["job_id"]
            and details["mission_id"] == p["mission_id"])


def _authority(conn, p, now):''')
repl(
    '''    event = conn.execute("SELECT hash FROM events WHERE id=?",
                         (p["audit_event_id"],)).fetchone()
    if event is None or not hmac.compare_digest(event["hash"], p["audit_event_hash"]):
        raise ReceiptDenied("Native event hash is not pinned to existing event")
''',
    '''    try:
        event = conn.execute("SELECT hash,type,payload_json FROM events WHERE id=?",
                             (p["audit_event_id"],)).fetchone()
    except sqlite3.Error as exc:
        raise ReceiptDenied("Native audit event scope unavailable") from exc
    if (event is None or event["type"] != "JOB_RESULT_RECEIPT"
        or not hmac.compare_digest(event["hash"], p["audit_event_hash"])
        or not _audit_payload_scope(event["payload_json"], p)):
        raise ReceiptDenied("Native event must bind this job, mission, type and hash")
''')
repl(
    '''                   a.status AS approval_status
              FROM native_receipts_v2_consumed r''',
    '''                   a.status AS approval_status,
                   e.payload_json AS event_payload_json
              FROM native_receipts_v2_consumed r''')
repl(
    '''            and row["payload_json"]==canonical(p).decode("utf-8")
            and row["job_status"]=="DONE"''',
    '''            and row["payload_json"]==canonical(p).decode("utf-8")
            and _audit_payload_scope(row["event_payload_json"],p)
            and row["job_status"]=="DONE"''')
out.write_text(code, encoding="utf-8")
print("QA_BASELINE_SHA256="+sha)
print("QA_CANDIDATE_PATH="+str(out))
print("QA_CANDIDATE_SHA256="+hashlib.sha256(out.read_bytes()).hexdigest())
print("NO_LIVE_CHANGE=TRUE")
