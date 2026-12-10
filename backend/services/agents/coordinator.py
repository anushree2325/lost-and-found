import uuid
from typing import Any, Dict, List, Optional

from services.agents.matching_agent import find_candidate_matches
from services.agents.notification_agent import notify_match_created
from services.agents.verification_agent import generate_verification_questions
from services.agents.vision_agent import analyze_item
from services.store import utc_now_iso


def run_report_workflow(
    store: Any,
    report_data: Dict[str, Any],
    image_bytes: Optional[bytes] = None,
    image_mime: str = "image/jpeg",
    precomputed_analysis: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Agent Coordinator — 7-step orchestrated workflow:
      1. Receive new report
      2. Trigger image analysis
      3. Search existing reports
      4. Identify possible matches
      5. Trigger ownership verification
      6. Notify relevant users
      7. Update recovery status
    """
    steps: List[Dict[str, Any]] = []

    def log_step(num: int, name: str, status: str, detail: str) -> None:
        steps.append({
            "step_number": num,
            "name": name,
            "status": status,
            "detail": detail,
            "timestamp": utc_now_iso(),
        })

    # Step 1: Receive & persist new report
    report_id = report_data.get("id") or f"rep-{report_data.get('type', 'item')}-{uuid.uuid4().hex[:8]}"
    now = utc_now_iso()
    report_doc = {
        **report_data,
        "id": report_id,
        "status": "open",
        "created_at": report_data.get("created_at") or now,
        "updated_at": now,
    }
    store.upsert_doc("reports", report_id, report_doc)
    log_step(1, "Receive New Report", "completed", f"Stored {report_doc['type']} report '{report_doc['item_name']}' ({report_id}).")

    # Step 2: Trigger AI Image Intelligence
    if precomputed_analysis and isinstance(precomputed_analysis, dict) and precomputed_analysis.get("detected_category"):
        ai_analysis = precomputed_analysis
    else:
        ai_analysis = analyze_item(
            image_bytes=image_bytes,
            mime_type=image_mime,
            item_name=report_doc.get("item_name", ""),
            category=report_doc.get("category", ""),
            color=report_doc.get("color", ""),
            description=report_doc.get("description", ""),
            confidential_details=report_doc.get("confidential_details", ""),
        )
    report_doc = store.update_doc("reports", report_id, {"ai_analysis": ai_analysis, "updated_at": utc_now_iso()}) or report_doc
    log_step(
        2,
        "AI Image Intelligence",
        "completed",
        f"Analyzed via {ai_analysis.get('analysis_source', 'ai')}: {ai_analysis.get('detected_category')} / {ai_analysis.get('primary_color')} (consistency {ai_analysis.get('description_consistency_score')}%).",
    )

    # Step 3: Search existing opposite-type reports
    all_reports = store.list_docs("reports")
    opposite_count = sum(1 for r in all_reports if r.get("type") != report_doc.get("type") and r.get("status") in {"open", "potential_match", "verification_pending"})
    log_step(3, "Search Existing Reports", "completed", f"Scanned {opposite_count} active opposite-type campus reports.")

    # Step 4: Identify possible matches
    candidates = find_candidate_matches(report_doc, all_reports, min_confidence=45)
    log_step(4, "Identify Possible Matches", "completed", f"Identified {len(candidates)} candidate match(es) above 45% confidence.")

    created_matches: List[Dict[str, Any]] = []
    existing_matches = store.list_docs("matches")
    existing_pairs = {(m.get("lost_report_id"), m.get("found_report_id")) for m in existing_matches}

    # Step 5 & 6: Trigger Ownership Verification & Notify Relevant Users
    verifications_created = 0
    notifications_sent = 0

    for cand in candidates:
        lost_rep = cand["lost_report"]
        found_rep = cand["found_report"]
        if (lost_rep["id"], found_rep["id"]) in existing_pairs:
            continue

        score = cand["confidence_score"]
        flagged = 45 <= score < 70
        match_id = f"match-{uuid.uuid4().hex[:10]}"
        match_doc = {
            "id": match_id,
            "lost_report_id": lost_rep["id"],
            "found_report_id": found_rep["id"],
            "lost_owner_uid": lost_rep.get("reporter_uid", ""),
            "found_reporter_uid": found_rep.get("reporter_uid", ""),
            "confidence_score": score,
            "breakdown": cand["breakdown"],
            "rationale": cand["rationale"],
            "status": "flagged_for_admin" if flagged else "pending_verification",
            "flagged_for_admin": flagged,
            "dispute_reason": "",
            "dispute_by_uid": "",
            "admin_notes": "",
            "created_at": utc_now_iso(),
            "updated_at": utc_now_iso(),
        }
        store.upsert_doc("matches", match_id, match_doc)
        created_matches.append(match_doc)
        existing_pairs.add((lost_rep["id"], found_rep["id"]))

        # Step 5: Generate blind verification questions for the claimant
        questions = generate_verification_questions(found_rep)
        ver_id = f"ver-{uuid.uuid4().hex[:10]}"
        ver_doc = {
            "id": ver_id,
            "match_id": match_id,
            "claimant_uid": lost_rep.get("reporter_uid", ""),
            "found_report_id": found_rep["id"],
            "questions": questions,
            "answers": [],
            "score": None,
            "verdict": "pending",
            "evaluation_notes": "",
            "evaluated_by": "",
            "created_at": utc_now_iso(),
            "updated_at": utc_now_iso(),
        }
        store.upsert_doc("verifications", ver_id, ver_doc)
        verifications_created += 1

        # Step 6: Notify lost owner and found reporter
        notify_match_created(store, lost_rep, found_rep, match_doc)
        notifications_sent += 2

        # Step 7 prep: Update both reports' recovery status
        store.update_doc("reports", lost_rep["id"], {"status": "potential_match", "updated_at": utc_now_iso()})
        store.update_doc("reports", found_rep["id"], {"status": "potential_match", "updated_at": utc_now_iso()})

    log_step(
        5,
        "Trigger Ownership Verification",
        "completed" if verifications_created else "skipped",
        f"Generated blind verification challenges for {verifications_created} match(es)." if verifications_created else "No new matches met the verification threshold yet.",
    )
    log_step(
        6,
        "Notify Relevant Users",
        "completed" if notifications_sent else "skipped",
        f"Dispatched in-app match notifications." if notifications_sent else "No notifications required yet.",
    )

    # Step 7: Final recovery status update
    final_report = store.get_doc("reports", report_id) or report_doc
    log_step(
        7,
        "Update Recovery Status",
        "completed",
        f"Report status updated to '{final_report.get('status')}'.",
    )

    wf_id = f"wf-{uuid.uuid4().hex[:10]}"
    workflow_log = {
        "id": wf_id,
        "report_id": report_id,
        "steps": steps,
        "created_at": utc_now_iso(),
    }
    store.upsert_doc("workflow_logs", wf_id, workflow_log)

    return {
        "report": final_report,
        "matches": created_matches,
        "workflow": workflow_log,
    }
