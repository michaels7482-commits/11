#!/usr/bin/env python3
from pathlib import Path
import json, sys

ROOT=Path(__file__).resolve().parents[1]
BOARD=ROOT/"docs/SOS_FINAL_VISUAL_MOCKUP_BOARD_V1.json"
INTERACTION=ROOT/"docs/SOS_UI_INTERACTION_MAP_V1.json"
REVIEW_HTML=ROOT/"docs/SOS_FINAL_VISUAL_REVIEW_BOARD.html"

def fail(msg):
    print("VISUAL_MOCKUP_BOARD_FAIL: "+msg,file=sys.stderr)
    raise SystemExit(1)

def main():
    if not BOARD.is_file():
        fail("board missing")
    if not INTERACTION.is_file():
        fail("interaction map missing")
    if not REVIEW_HTML.is_file():
        fail("visual review HTML missing")
    data=json.loads(BOARD.read_text(encoding="utf-8"))
    interaction=json.loads(INTERACTION.read_text(encoding="utf-8"))
    review_html=REVIEW_HTML.read_text(encoding="utf-8")
    if data.get("schemaVersion") != 1 or data.get("kind") != "SOS_FINAL_VISUAL_MOCKUP_BOARD":
        fail("schema/kind mismatch")
    if data.get("status") != "DRAFT_FOR_MICHAEL_APPROVAL_NO_PRODUCT_MUTATION":
        fail("unexpected board status")
    if data.get("frozenProductSourceSha") != "af6f71cc14e8721022f0e1aa442d11b9b4d52223":
        fail("frozen source mismatch")
    if data.get("frozenApkSha256") != "c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734":
        fail("frozen APK mismatch")
    inv=data.get("invariants") or {}
    for key in (
        "rtlHebrew","noFlashing","colorNeverSoleSignal",
        "writingAlwaysAvailableInPlannedVisualRc","writingNeverAutoDispatches",
        "redOneTapSemanticsPreserved","noExistingStateMaySilentlyDisappear",
        "noAppSrcMutationBeforeMichaelApproval","approvedVisualRcRestartsP4P5P6"
    ):
        if inv.get(key) is not True:
            fail(f"invariant not locked: {key}")
    states=data.get("states")
    if not isinstance(states,list) or len(states)<26:
        fail(f"expected at least 26 states, found {0 if not isinstance(states,list) else len(states)}")
    ids=[s.get("id") for s in states]
    if len(ids)!=len(set(ids)):
        fail("duplicate state ids")
    expected={f"{i:02d}" for i in range(1,len(states)+1)}
    prefixes={str(x).split("_",1)[0] for x in ids}
    if prefixes != expected:
        fail(f"state numbering incomplete: {sorted(prefixes)}")
    for s in states:
        sid=s.get("id")
        if not isinstance(s.get("title"),str) or not s["title"].strip():
            fail(f"{sid}: title missing")
        must=s.get("mustShow")
        if not isinstance(must,list) or not must:
            fail(f"{sid}: mustShow missing")
        controls=s.get("controls")
        if not isinstance(controls,dict) or not controls:
            fail(f"{sid}: controls missing")
        if "dispatch" not in s:
            fail(f"{sid}: dispatch semantics missing")
    home=next(s for s in states if s["id"]=="01_home_light")
    if home["controls"].get("write")!="write_local":
        fail("home writing path missing")
    red=next(s for s in states if s["id"]=="08_red_one_tap_configured")
    if red.get("dispatch")!="existing_conditional_semantics":
        fail("RED one-tap semantics drifted")
    local=next(s for s in states if s["id"]=="04_home_with_local_text")
    if local.get("dispatch") is not False:
        fail("local writing may not auto-dispatch")

    if interaction.get("schemaVersion") != 1 or interaction.get("kind") != "SOS_UI_INTERACTION_MAP":
        fail("interaction map schema/kind mismatch")
    nodes=interaction.get("nodes")
    edges=interaction.get("edges")
    if not isinstance(nodes,list) or not nodes:
        fail("interaction map nodes missing")
    if not isinstance(edges,list) or not edges:
        fail("interaction map edges missing")
    node_ids=[n.get("id") for n in nodes]
    if any(not isinstance(x,str) or not x.strip() for x in node_ids):
        fail("interaction map node id missing")
    if len(node_ids)!=len(set(node_ids)):
        fail("interaction map duplicate node ids")
    node_set=set(node_ids)
    for edge in edges:
        src=edge.get("from")
        dst=edge.get("to")
        control=edge.get("control")
        if not isinstance(control,str) or not control.strip():
            fail(f"interaction edge control missing: {edge!r}")
        if src not in node_set:
            fail(f"interaction edge source missing node: {src}")
        if dst not in node_set:
            fail(f"interaction edge destination missing node: {dst}")
    for terminal in (
        "external-whatsapp","external-sms-composer",
        "external-dialer","external-same-target-channels"
    ):
        node=next((n for n in nodes if n.get("id")==terminal),None)
        if not node:
            fail(f"external boundary node missing: {terminal}")
        if node.get("recipientSubstitutionForbidden") is not True:
            fail(f"recipient substitution guard missing: {terminal}")
    # Every implemented in-app visual surface must appear in the canonical
    # mockup/review package. External actions remain boundaries, not screens.
    implemented_ui={
        n.get("id") for n in nodes
        if n.get("status")=="POST_FROZEN_IMPLEMENTED"
        and n.get("type") not in ("external-action",)
    }
    covered_ui={
        s.get("interactionNode") for s in states
        if isinstance(s.get("interactionNode"),str)
    }
    missing_ui=implemented_ui-covered_ui
    if missing_ui:
        fail(f"implemented interaction surfaces missing visual states: {sorted(missing_ui)}")
    live=next((s for s in states if s.get("interactionNode")=="live-connect-sheet"),None)
    if not live:
        fail("live-connect-sheet visual state missing")
    expected_live_controls={
        "whatsapp_chat":"external-whatsapp",
        "whatsapp_video":"whatsapp-video-handoff",
        "phone_call":"external-dialer",
    }
    if live.get("controls") != expected_live_controls:
        fail("live-connect-sheet control mapping drifted")

    rules=interaction.get("rules") or {}
    if rules.get("currentProductUnchanged") is not True:
        fail("interaction map current-product invariant missing")
    if rules.get("plannedWritingAreaDoesNotDispatch") is not True:
        fail("interaction map writing-dispatch invariant missing")
    if rules.get("redOneTapSemanticsMustRemainOneTap") is not True:
        fail("interaction map RED one-tap invariant missing")

    # The human-facing review board must be the same approval package that the
    # machine gate validates. Prevent stale HTML from silently diverging from
    # the canonical 25-state JSON board.
    frozen_apk=data.get("frozenApkSha256")
    if frozen_apk not in review_html:
        fail("visual review HTML frozen APK binding missing")
    for state in states:
        title=state["title"]
        if title not in review_html:
            fail(f"visual review HTML missing state title: {state['id']}")
        for control,destination in state["controls"].items():
            expected=f"<b>{control}</b> → {destination}"
            if expected not in review_html:
                fail(
                    f"visual review HTML control mapping drift: "
                    f"{state['id']} {control}->{destination}"
                )
    if review_html.count('<article class="state') != len(states):
        fail("visual review HTML state/article count drifted")

    print(
        f"VISUAL_MOCKUP_BOARD_PASS states={len(states)} "
        f"interaction_nodes={len(node_ids)} edges={len(edges)} html_sync=PASS"
    )

if __name__=="__main__":
    main()
