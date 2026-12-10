import io
import re
import uuid
from typing import Any, Dict, List, Optional, Set, Tuple

from flask import Flask, g, jsonify, request, send_from_directory
from flask_cors import CORS
from PIL import Image

from config import Config
from services.agents.coordinator import run_report_workflow
from services.agents.matching_agent import find_candidate_matches, score_match_pair
from services.agents.notification_agent import create_notification, notify_match_created, notify_verification_outcome
from services.agents.verification_agent import evaluate_verification_answers, generate_verification_questions
from services.agents.vision_agent import ALLOWED_CATEGORIES, analyze_item
from services.auth_service import login_user, register_user, require_auth, sanitize_user
from services.store import create_store, utc_now_iso

FILENAME_RE = re.compile(r"^[a-f0-9]{16,64}\.(png|jpg|jpeg|webp|gif)$")


def create_app(custom_store: Any = None) -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = Config.MAX_IMAGE_SIZE_MB * 1024 * 1024
    CORS(app, resources={r"/api/*": {"origins": "*"}})

    store = custom_store if custom_store is not None else create_store()
    app.extensions["store"] = store

    def get_store():
        return app.extensions["store"]

    def get_verified_found_ids_for_user(uid: str) -> Set[str]:
        vers = get_store().list_docs("verifications", {"claimant_uid": uid})
        return {v.get("found_report_id") for v in vers if v.get("verdict") == "verified" and v.get("found_report_id")}

    def redact_report(report: Dict[str, Any], user: Dict[str, Any], verified_found_ids: Optional[Set[str]] = None) -> Dict[str, Any]:
        """Protect confidential found-item details and reporter emails before ownership verification."""
        rep = dict(report)
        is_admin = user.get("role") == "admin"
        is_owner = rep.get("reporter_uid") == user.get("uid")
        is_verified_claimant = rep.get("type") == "found" and rep.get("id") in (verified_found_ids or set())

        rep["has_confidential_details"] = bool((rep.get("confidential_details") or "").strip())

        if is_admin or is_owner or is_verified_claimant:
            if not (is_admin or is_owner or is_verified_claimant):
                rep["reporter_email"] = ""
            return rep

        # Redact confidential information for unverified viewers
        if rep.get("type") == "found":
            rep["confidential_details"] = None
            ai = dict(rep.get("ai_analysis") or {})
            ai["confidential_clues"] = []
            rep["ai_analysis"] = ai
        else:
            # For lost items, hide confidential clues from other non-admin users as well
            rep["confidential_details"] = None
            ai = dict(rep.get("ai_analysis") or {})
            ai["confidential_clues"] = []
            rep["ai_analysis"] = ai

        rep["reporter_email"] = ""
        return rep

    def validate_and_read_image(file_storage) -> Tuple[Optional[bytes], str, str, Optional[str]]:
        if not file_storage or not file_storage.filename:
            return None, "", "", None
        filename = file_storage.filename
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if ext not in Config.ALLOWED_EXTENSIONS:
            return None, "", "", f"Unsupported image format '.{ext}'. Allowed: png, jpg, jpeg, webp, gif."
        raw = file_storage.read()
        if not raw:
            return None, "", "", "Uploaded image file is empty."
        if len(raw) > Config.MAX_IMAGE_SIZE_MB * 1024 * 1024:
            return None, "", "", f"Image exceeds {Config.MAX_IMAGE_SIZE_MB}MB limit."
        try:
            img = Image.open(io.BytesIO(raw))
            img.verify()
        except Exception:
            return None, "", "", "Uploaded file is not a valid image."
        mime_map = {
            "png": "image/png",
            "jpg": "image/jpeg",
            "jpeg": "image/jpeg",
            "webp": "image/webp",
            "gif": "image/gif",
        }
        return raw, ext, mime_map.get(ext, "image/jpeg"), None

    # ------------------------------------------------------------------
    # Health & Metadata
    # ------------------------------------------------------------------
    @app.get("/api/health")
    def health():
        s = get_store()
        return jsonify({
            "status": "ok",
            "storage_mode": getattr(s, "mode", "local_fallback"),
            "image_storage_mode": getattr(s, "storage_mode", "local_fallback"),
            "ai_mode": "gemini" if Config.GEMINI_API_KEY else "heuristic_fallback",
            "gemini_configured": bool(Config.GEMINI_API_KEY),
            "firebase_configured": getattr(s, "mode", "") == "firebase",
            "categories": ALLOWED_CATEGORIES,
        })

    # ------------------------------------------------------------------
    # Authentication
    # ------------------------------------------------------------------
    @app.post("/api/auth/register")
    def auth_register():
        payload = request.get_json(silent=True) or {}
        result, err, code = register_user(get_store(), payload)
        if err:
            return jsonify({"error": err}), code
        return jsonify(result), code

    @app.post("/api/auth/login")
    def auth_login():
        payload = request.get_json(silent=True) or {}
        result, err, code = login_user(get_store(), payload)
        if err:
            return jsonify({"error": err}), code
        return jsonify(result), code

    @app.get("/api/auth/me")
    @require_auth(get_store)
    def auth_me():
        return jsonify({"user": sanitize_user(g.current_user)})

    # ------------------------------------------------------------------
    # Dashboard
    # ------------------------------------------------------------------
    @app.get("/api/dashboard")
    @require_auth(get_store)
    def dashboard():
        s = get_store()
        user = g.current_user
        uid = user["uid"]
        reports = s.list_docs("reports")
        matches = s.list_docs("matches")
        verifications = s.list_docs("verifications")
        notifications = s.list_docs("notifications", {"user_uid": uid})
        workflows = s.list_docs("workflow_logs")

        active_statuses = {"open", "potential_match", "verification_pending", "verified", "disputed"}
        active_lost_list = [r for r in reports if r.get("type") == "lost" and r.get("status") in active_statuses]
        active_found_list = [r for r in reports if r.get("type") == "found" and r.get("status") in active_statuses]

        total_lost = sum(1 for r in reports if r.get("type") == "lost")
        total_found = sum(1 for r in reports if r.get("type") == "found")
        pending_verification = sum(
            1 for v in verifications
            if v.get("verdict") in {"pending", "needs_admin_review"}
        )
        potential_matches = sum(1 for m in matches if m.get("status") in {"pending_verification", "verification_in_progress", "flagged_for_admin", "disputed"})
        returned_report_count = sum(1 for r in reports if r.get("status") == "returned")
        returned_items = max(sum(1 for m in matches if m.get("status") == "resolved"), (returned_report_count + 1) // 2 if returned_report_count else 0)

        verified_ids = get_verified_found_ids_for_user(uid)
        sorted_reports = sorted(reports, key=lambda r: r.get("created_at", ""), reverse=True)
        active_lost_sorted = sorted(active_lost_list, key=lambda r: r.get("created_at", ""), reverse=True)
        active_found_sorted = sorted(active_found_list, key=lambda r: r.get("created_at", ""), reverse=True)

        recent_reports = [redact_report(r, user, verified_ids) for r in sorted_reports[:6]]
        lost_items = [redact_report(r, user, verified_ids) for r in active_lost_sorted]
        found_items = [redact_report(r, user, verified_ids) for r in active_found_sorted]

        sorted_notifs = sorted(notifications, key=lambda n: n.get("created_at", ""), reverse=True)
        sorted_workflows = sorted(workflows, key=lambda w: w.get("created_at", ""), reverse=True)

        return jsonify({
            "stats": {
                "total_lost": total_lost,
                "total_found": total_found,
                "active_lost": len(active_lost_list),
                "active_found": len(active_found_list),
                "pending_verification": pending_verification,
                "potential_matches": potential_matches,
                "returned_items": returned_items,
                "flagged_matches": sum(1 for m in matches if m.get("flagged_for_admin")),
                "unread_notifications": sum(1 for n in notifications if not n.get("read")),
            },
            "lost_items": lost_items,
            "found_items": found_items,
            "recent_reports": recent_reports,
            "notifications": sorted_notifs[:6],
            "recent_workflows": sorted_workflows[:3],
        })

    @app.get("/api/history")
    @require_auth(get_store)
    def history():
        s = get_store()
        user = g.current_user
        uid = user["uid"]
        reports = sorted(s.list_docs("reports"), key=lambda r: r.get("created_at", ""), reverse=True)
        matches = sorted(s.list_docs("matches"), key=lambda m: m.get("created_at", ""), reverse=True)
        workflows = sorted(s.list_docs("workflow_logs"), key=lambda w: w.get("created_at", ""), reverse=True)
        verified_ids = get_verified_found_ids_for_user(uid)

        reports_by_id = {r["id"]: r for r in reports}
        returned_reports = [
            redact_report(r, user, verified_ids)
            for r in reports
            if r.get("status") in {"returned", "archived", "verified"}
        ]
        all_reports = [redact_report(r, user, verified_ids) for r in reports]

        is_admin = user.get("role") == "admin"
        visible_matches = [
            m for m in matches
            if is_admin or m.get("lost_owner_uid") == uid or m.get("found_reporter_uid") == uid
        ]
        match_history = [
            {
                **m,
                "lost_report": redact_report(reports_by_id[m["lost_report_id"]], user, verified_ids)
                if m.get("lost_report_id") in reports_by_id else None,
                "found_report": redact_report(reports_by_id[m["found_report_id"]], user, verified_ids)
                if m.get("found_report_id") in reports_by_id else None,
            }
            for m in visible_matches
        ]

        return jsonify({
            "returned_reports": returned_reports,
            "all_reports": all_reports,
            "match_history": match_history,
            "workflows": workflows,
        })

    # ------------------------------------------------------------------
    # AI Image Intelligence Preview
    # ------------------------------------------------------------------
    @app.post("/api/ai/analyze")
    @require_auth(get_store)
    def ai_analyze():
        if request.content_type and "multipart/form-data" in request.content_type:
            file = request.files.get("image")
            raw, _ext, mime, err = validate_and_read_image(file)
            if err:
                return jsonify({"error": err}), 400
            item_name = request.form.get("item_name", "")
            category = request.form.get("category", "")
            color = request.form.get("color", "")
            description = request.form.get("description", "")
            confidential_details = request.form.get("confidential_details", "")
        else:
            payload = request.get_json(silent=True) or {}
            raw = None
            mime = "image/jpeg"
            item_name = payload.get("item_name", "")
            category = payload.get("category", "")
            color = payload.get("color", "")
            description = payload.get("description", "")
            confidential_details = payload.get("confidential_details", "")

        analysis = analyze_item(
            image_bytes=raw,
            mime_type=mime,
            item_name=item_name,
            category=category,
            color=color,
            description=description,
            confidential_details=confidential_details,
        )
        return jsonify({"analysis": analysis})

    # ------------------------------------------------------------------
    # Reports & Agent Coordinator
    # ------------------------------------------------------------------
    @app.get("/api/reports")
    @require_auth(get_store)
    def list_reports():
        s = get_store()
        user = g.current_user
        reports = s.list_docs("reports")

        rtype = request.args.get("type")
        category = request.args.get("category")
        status = request.args.get("status")
        location = (request.args.get("location") or "").strip().lower()
        query = (request.args.get("q") or "").strip().lower()
        mine = request.args.get("mine") == "true"

        if rtype in {"lost", "found"}:
            reports = [r for r in reports if r.get("type") == rtype]
        if category and category != "All":
            reports = [r for r in reports if r.get("category") == category]
        if status and status != "All":
            reports = [r for r in reports if r.get("status") == status]
        if location:
            reports = [r for r in reports if location in (r.get("location") or "").lower()]
        if mine:
            reports = [r for r in reports if r.get("reporter_uid") == user["uid"]]
        if query:
            reports = [
                r for r in reports
                if query in (r.get("item_name") or "").lower()
                or query in (r.get("description") or "").lower()
                or query in (r.get("color") or "").lower()
                or query in (r.get("location") or "").lower()
                or query in (r.get("category") or "").lower()
            ]

        reports.sort(key=lambda r: r.get("created_at", ""), reverse=True)
        verified_ids = get_verified_found_ids_for_user(user["uid"])
        return jsonify({"reports": [redact_report(r, user, verified_ids) for r in reports]})

    @app.get("/api/reports/<report_id>")
    @require_auth(get_store)
    def get_report(report_id: str):
        s = get_store()
        user = g.current_user
        rep = s.get_doc("reports", report_id)
        if not rep:
            return jsonify({"error": "Report not found."}), 404
        verified_ids = get_verified_found_ids_for_user(user["uid"])
        workflows = [w for w in s.list_docs("workflow_logs") if w.get("report_id") == report_id]
        return jsonify({
            "report": redact_report(rep, user, verified_ids),
            "workflow": workflows[-1] if workflows else None,
        })

    @app.post("/api/reports")
    @require_auth(get_store)
    def create_report():
        s = get_store()
        user = g.current_user

        image_bytes = None
        image_mime = "image/jpeg"
        image_url = ""
        image_filename = ""
        precomputed_analysis = None

        if request.content_type and "multipart/form-data" in request.content_type:
            form = request.form
            rtype = (form.get("type") or "").strip().lower()
            item_name = (form.get("item_name") or "").strip()
            category = (form.get("category") or "").strip()
            color = (form.get("color") or "").strip()
            description = (form.get("description") or "").strip()
            confidential_details = (form.get("confidential_details") or "").strip()
            location = (form.get("location") or "").strip()
            date_str = (form.get("date") or "").strip()
            time_str = (form.get("time") or "").strip()

            file = request.files.get("image")
            if file and file.filename:
                raw, ext, mime, err = validate_and_read_image(file)
                if err:
                    return jsonify({"error": err}), 400
                saved = s.save_image(raw, ext, mime)
                image_bytes = raw
                image_mime = mime
                image_url = saved["url"]
                image_filename = saved["filename"]
        else:
            payload = request.get_json(silent=True) or {}
            rtype = (payload.get("type") or "").strip().lower()
            item_name = (payload.get("item_name") or "").strip()
            category = (payload.get("category") or "").strip()
            color = (payload.get("color") or "").strip()
            description = (payload.get("description") or "").strip()
            confidential_details = (payload.get("confidential_details") or "").strip()
            location = (payload.get("location") or "").strip()
            date_str = (payload.get("date") or "").strip()
            time_str = (payload.get("time") or "").strip()
            precomputed_analysis = payload.get("ai_analysis")

        if rtype not in {"lost", "found"}:
            return jsonify({"error": "Report type must be 'lost' or 'found'."}), 400
        if not item_name or not category or not description or not location or not date_str:
            return jsonify({"error": "Item name, category, description, location, and date are required."}), 400

        report_data = {
            "type": rtype,
            "item_name": item_name,
            "category": category,
            "color": color or "Unspecified",
            "description": description,
            "confidential_details": confidential_details,
            "location": location,
            "date": date_str,
            "time": time_str or "12:00",
            "image_url": image_url,
            "image_filename": image_filename,
            "reporter_uid": user["uid"],
            "reporter_name": user.get("name", "Campus User"),
            "reporter_email": user.get("email", ""),
        }

        result = run_report_workflow(
            store=s,
            report_data=report_data,
            image_bytes=image_bytes,
            image_mime=image_mime,
            precomputed_analysis=precomputed_analysis,
        )

        verified_ids = get_verified_found_ids_for_user(user["uid"])
        return jsonify({
            "report": redact_report(result["report"], user, verified_ids),
            "matches": result["matches"],
            "workflow": result["workflow"],
        }), 201

    @app.post("/api/reports/<report_id>/rescan")
    @require_auth(get_store)
    def rescan_report(report_id: str):
        s = get_store()
        user = g.current_user
        rep = s.get_doc("reports", report_id)
        if not rep:
            return jsonify({"error": "Report not found."}), 404
        if user.get("role") != "admin" and rep.get("reporter_uid") != user["uid"]:
            return jsonify({"error": "Permission denied."}), 403

        all_reports = s.list_docs("reports")
        candidates = find_candidate_matches(rep, all_reports, min_confidence=45)
        existing = {(m.get("lost_report_id"), m.get("found_report_id")) for m in s.list_docs("matches")}
        created = []
        for cand in candidates:
            lost_rep = cand["lost_report"]
            found_rep = cand["found_report"]
            if (lost_rep["id"], found_rep["id"]) in existing:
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
            s.upsert_doc("matches", match_id, match_doc)
            questions = generate_verification_questions(found_rep)
            ver_id = f"ver-{uuid.uuid4().hex[:10]}"
            s.upsert_doc("verifications", ver_id, {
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
            })
            notify_match_created(s, lost_rep, found_rep, match_doc)
            s.update_doc("reports", lost_rep["id"], {"status": "potential_match", "updated_at": utc_now_iso()})
            s.update_doc("reports", found_rep["id"], {"status": "potential_match", "updated_at": utc_now_iso()})
            created.append(match_doc)

        return jsonify({"new_matches": created, "count": len(created)})

    # ------------------------------------------------------------------
    # Protected Image Serving (local fallback storage)
    # ------------------------------------------------------------------
    @app.get("/api/uploads/<path:filename>")
    def serve_upload(filename: str):
        if not FILENAME_RE.match(filename):
            return jsonify({"error": "Invalid image path."}), 400
        resp = send_from_directory(Config.UPLOAD_DIR, filename)
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Cache-Control"] = "private, max-age=3600"
        return resp

    # ------------------------------------------------------------------
    # Smart Matches & Ownership Verification
    # ------------------------------------------------------------------
    @app.get("/api/matches")
    @require_auth(get_store)
    def list_matches():
        s = get_store()
        user = g.current_user
        uid = user["uid"]
        is_admin = user.get("role") == "admin"

        matches = s.list_docs("matches")
        if not is_admin:
            matches = [
                m for m in matches
                if m.get("lost_owner_uid") == uid or m.get("found_reporter_uid") == uid
            ]

        reports_by_id = {r["id"]: r for r in s.list_docs("reports")}
        ver_by_match = {v.get("match_id"): v for v in s.list_docs("verifications")}
        verified_ids = get_verified_found_ids_for_user(uid)

        enriched = []
        for m in sorted(matches, key=lambda x: (x.get("confidence_score", 0), x.get("created_at", "")), reverse=True):
            lost_rep = reports_by_id.get(m.get("lost_report_id"))
            found_rep = reports_by_id.get(m.get("found_report_id"))
            ver = ver_by_match.get(m.get("id"))
            enriched.append({
                **m,
                "lost_report": redact_report(lost_rep, user, verified_ids) if lost_rep else None,
                "found_report": redact_report(found_rep, user, verified_ids) if found_rep else None,
                "verification": ver,
            })

        return jsonify({"matches": enriched})

    @app.post("/api/matches/claim")
    @require_auth(get_store)
    def claim_found_item():
        """Allow a student to initiate a manual claim & verification challenge against a found item."""
        s = get_store()
        user = g.current_user
        payload = request.get_json(silent=True) or {}
        found_id = (payload.get("found_report_id") or "").strip()
        lost_id = (payload.get("lost_report_id") or "").strip()

        found_rep = s.get_doc("reports", found_id)
        if not found_rep or found_rep.get("type") != "found":
            return jsonify({"error": "Found report not found."}), 404
        if found_rep.get("reporter_uid") == user["uid"]:
            return jsonify({"error": "You cannot claim an item you reported as found."}), 400

        # Check existing match for this user + found item
        for existing in s.list_docs("matches"):
            if existing.get("found_report_id") == found_id and existing.get("lost_owner_uid") == user["uid"]:
                ver = next((v for v in s.list_docs("verifications") if v.get("match_id") == existing["id"]), None)
                return jsonify({"match": existing, "verification": ver}), 200

        lost_rep = s.get_doc("reports", lost_id) if lost_id else None
        if not lost_rep:
            # Create a lightweight linked claim reference if student did not file a separate lost report first
            lost_rep = {
                "id": f"rep-claim-{uuid.uuid4().hex[:8]}",
                "type": "lost",
                "item_name": payload.get("item_name") or found_rep.get("item_name"),
                "category": found_rep.get("category"),
                "color": payload.get("color") or found_rep.get("color"),
                "description": payload.get("claim_note") or f"Direct ownership claim for {found_rep.get('item_name')}",
                "confidential_details": "",
                "location": found_rep.get("location"),
                "date": found_rep.get("date"),
                "time": found_rep.get("time"),
                "image_url": "",
                "image_filename": "",
                "reporter_uid": user["uid"],
                "reporter_name": user.get("name", ""),
                "reporter_email": user.get("email", ""),
                "status": "verification_pending",
                "ai_analysis": {},
                "created_at": utc_now_iso(),
                "updated_at": utc_now_iso(),
            }
            s.upsert_doc("reports", lost_rep["id"], lost_rep)

        scored = score_match_pair(lost_rep, found_rep)
        match_id = f"match-{uuid.uuid4().hex[:10]}"
        match_doc = {
            "id": match_id,
            "lost_report_id": lost_rep["id"],
            "found_report_id": found_rep["id"],
            "lost_owner_uid": user["uid"],
            "found_reporter_uid": found_rep.get("reporter_uid", ""),
            "confidence_score": max(55, scored["confidence_score"]),
            "breakdown": scored["breakdown"],
            "rationale": "Direct student claim initiated; awaiting blind ownership verification.",
            "status": "pending_verification",
            "flagged_for_admin": False,
            "dispute_reason": "",
            "dispute_by_uid": "",
            "admin_notes": "",
            "created_at": utc_now_iso(),
            "updated_at": utc_now_iso(),
        }
        s.upsert_doc("matches", match_id, match_doc)

        questions = generate_verification_questions(found_rep)
        ver_id = f"ver-{uuid.uuid4().hex[:10]}"
        ver_doc = {
            "id": ver_id,
            "match_id": match_id,
            "claimant_uid": user["uid"],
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
        s.upsert_doc("verifications", ver_id, ver_doc)
        notify_match_created(s, lost_rep, found_rep, match_doc)
        return jsonify({"match": match_doc, "verification": ver_doc}), 201

    @app.get("/api/verifications/<match_id>")
    @require_auth(get_store)
    def get_verification(match_id: str):
        s = get_store()
        user = g.current_user
        match_doc = s.get_doc("matches", match_id)
        if not match_doc:
            return jsonify({"error": "Match not found."}), 404
        if user.get("role") != "admin" and user["uid"] not in {match_doc.get("lost_owner_uid"), match_doc.get("found_reporter_uid")}:
            return jsonify({"error": "Permission denied."}), 403
        ver = next((v for v in s.list_docs("verifications") if v.get("match_id") == match_id), None)
        return jsonify({"verification": ver, "match": match_doc})

    @app.post("/api/verifications/<match_id>/submit")
    @require_auth(get_store)
    def submit_verification(match_id: str):
        s = get_store()
        user = g.current_user
        match_doc = s.get_doc("matches", match_id)
        if not match_doc:
            return jsonify({"error": "Match not found."}), 404
        if user.get("role") != "admin" and match_doc.get("lost_owner_uid") != user["uid"]:
            return jsonify({"error": "Only the claimant can submit verification answers."}), 403

        ver = next((v for v in s.list_docs("verifications") if v.get("match_id") == match_id), None)
        if not ver:
            return jsonify({"error": "Verification challenge not found."}), 404

        payload = request.get_json(silent=True) or {}
        answers = payload.get("answers") or []
        if not isinstance(answers, list) or not any((a.get("answer") or "").strip() for a in answers):
            return jsonify({"error": "Please provide answers to the verification questions."}), 400

        found_rep = s.get_doc("reports", match_doc["found_report_id"]) or {}
        lost_rep = s.get_doc("reports", match_doc["lost_report_id"]) or {}

        result = evaluate_verification_answers(
            found_report=found_rep,
            lost_report=lost_rep,
            questions=ver.get("questions", []),
            answers=answers,
        )

        verdict = result["verdict"]
        updated_ver = s.update_doc("verifications", ver["id"], {
            "answers": answers,
            "score": result["score"],
            "verdict": verdict,
            "evaluation_notes": result["evaluation_notes"],
            "evaluated_by": "ai",
            "updated_at": utc_now_iso(),
        })

        match_status = "verified" if verdict == "verified" else ("flagged_for_admin" if verdict == "needs_admin_review" else "rejected")
        updated_match = s.update_doc("matches", match_id, {
            "status": match_status,
            "flagged_for_admin": verdict == "needs_admin_review",
            "updated_at": utc_now_iso(),
        })

        if verdict == "verified":
            s.update_doc("reports", lost_rep["id"], {"status": "verified", "updated_at": utc_now_iso()})
            s.update_doc("reports", found_rep["id"], {"status": "verified", "updated_at": utc_now_iso()})
        elif verdict == "needs_admin_review":
            s.update_doc("reports", lost_rep["id"], {"status": "verification_pending", "updated_at": utc_now_iso()})
            s.update_doc("reports", found_rep["id"], {"status": "verification_pending", "updated_at": utc_now_iso()})

        notify_verification_outcome(s, updated_match or match_doc, lost_rep, found_rep, verdict)
        verified_ids = get_verified_found_ids_for_user(user["uid"])

        return jsonify({
            "verification": updated_ver,
            "match": updated_match,
            "found_report": redact_report(found_rep, user, verified_ids) if found_rep else None,
        })

    @app.post("/api/matches/<match_id>/dispute")
    @require_auth(get_store)
    def dispute_match(match_id: str):
        s = get_store()
        user = g.current_user
        match_doc = s.get_doc("matches", match_id)
        if not match_doc:
            return jsonify({"error": "Match not found."}), 404
        if user.get("role") != "admin" and user["uid"] not in {match_doc.get("lost_owner_uid"), match_doc.get("found_reporter_uid")}:
            return jsonify({"error": "Permission denied."}), 403

        payload = request.get_json(silent=True) or {}
        reason = (payload.get("reason") or "").strip()
        if not reason:
            return jsonify({"error": "Please provide a reason for the dispute."}), 400

        updated = s.update_doc("matches", match_id, {
            "status": "disputed",
            "flagged_for_admin": True,
            "dispute_reason": reason,
            "dispute_by_uid": user["uid"],
            "updated_at": utc_now_iso(),
        })
        s.update_doc("reports", match_doc["lost_report_id"], {"status": "disputed", "updated_at": utc_now_iso()})
        s.update_doc("reports", match_doc["found_report_id"], {"status": "disputed", "updated_at": utc_now_iso()})

        for admin in s.list_docs("users", {"role": "admin"}):
            create_notification(
                s,
                user_uid=admin["uid"],
                title="Match Dispute Raised",
                message=f"User {user.get('name')} raised a dispute on match {match_id}: {reason}",
                notif_type="admin_review",
                match_id=match_id,
                verification_status="disputed",
            )

        return jsonify({"match": updated})

    # ------------------------------------------------------------------
    # Notifications
    # ------------------------------------------------------------------
    @app.get("/api/notifications")
    @require_auth(get_store)
    def list_notifications():
        s = get_store()
        notifs = s.list_docs("notifications", {"user_uid": g.current_user["uid"]})
        notifs.sort(key=lambda n: n.get("created_at", ""), reverse=True)
        return jsonify({
            "notifications": notifs,
            "unread_count": sum(1 for n in notifs if not n.get("read")),
        })

    @app.patch("/api/notifications/<notif_id>/read")
    @require_auth(get_store)
    def mark_notification_read(notif_id: str):
        s = get_store()
        notif = s.get_doc("notifications", notif_id)
        if not notif or notif.get("user_uid") != g.current_user["uid"]:
            return jsonify({"error": "Notification not found."}), 404
        updated = s.update_doc("notifications", notif_id, {"read": True})
        return jsonify({"notification": updated})

    @app.post("/api/notifications/read-all")
    @require_auth(get_store)
    def mark_all_notifications_read():
        s = get_store()
        notifs = s.list_docs("notifications", {"user_uid": g.current_user["uid"]})
        for n in notifs:
            if not n.get("read"):
                s.update_doc("notifications", n["id"], {"read": True})
        return jsonify({"status": "ok"})

    # ------------------------------------------------------------------
    # Admin Panel Endpoints
    # ------------------------------------------------------------------
    @app.get("/api/admin/overview")
    @require_auth(get_store, admin_only=True)
    def admin_overview():
        s = get_store()
        reports = sorted(s.list_docs("reports"), key=lambda r: r.get("created_at", ""), reverse=True)
        matches = sorted(s.list_docs("matches"), key=lambda m: m.get("created_at", ""), reverse=True)
        ver_by_match = {v.get("match_id"): v for v in s.list_docs("verifications")}
        reports_by_id = {r["id"]: r for r in reports}
        users = [sanitize_user(u) for u in s.list_docs("users")]

        enriched_matches = []
        for m in matches:
            enriched_matches.append({
                **m,
                "lost_report": reports_by_id.get(m.get("lost_report_id")),
                "found_report": reports_by_id.get(m.get("found_report_id")),
                "verification": ver_by_match.get(m.get("id")),
            })

        return jsonify({
            "reports": reports,
            "matches": enriched_matches,
            "users": users,
        })

    @app.post("/api/admin/matches/<match_id>/resolve")
    @require_auth(get_store, admin_only=True)
    def admin_resolve_match(match_id: str):
        s = get_store()
        match_doc = s.get_doc("matches", match_id)
        if not match_doc:
            return jsonify({"error": "Match not found."}), 404

        payload = request.get_json(silent=True) or {}
        action = (payload.get("action") or "").strip()
        admin_notes = (payload.get("admin_notes") or "").strip()

        if action not in {"approve", "reject", "mark_returned"}:
            return jsonify({"error": "Action must be 'approve', 'reject', or 'mark_returned'."}), 400

        ver = next((v for v in s.list_docs("verifications") if v.get("match_id") == match_id), None)
        lost_id = match_doc.get("lost_report_id")
        found_id = match_doc.get("found_report_id")

        if action == "approve":
            new_match_status = "verified"
            new_report_status = "verified"
            verdict = "verified"
        elif action == "mark_returned":
            new_match_status = "resolved"
            new_report_status = "returned"
            verdict = "verified"
        else:
            new_match_status = "rejected"
            new_report_status = "open"
            verdict = "rejected"

        updated_match = s.update_doc("matches", match_id, {
            "status": new_match_status,
            "flagged_for_admin": False,
            "admin_notes": admin_notes,
            "updated_at": utc_now_iso(),
        })

        if ver:
            s.update_doc("verifications", ver["id"], {
                "verdict": verdict,
                "evaluation_notes": admin_notes or f"Resolved by Campus Admin ({action}).",
                "evaluated_by": "admin",
                "updated_at": utc_now_iso(),
            })

        if lost_id:
            s.update_doc("reports", lost_id, {"status": new_report_status, "updated_at": utc_now_iso()})
        if found_id:
            s.update_doc("reports", found_id, {"status": new_report_status, "updated_at": utc_now_iso()})

        lost_rep = s.get_doc("reports", lost_id) or {}
        found_rep = s.get_doc("reports", found_id) or {}

        for uid in {match_doc.get("lost_owner_uid"), match_doc.get("found_reporter_uid")}:
            if uid:
                create_notification(
                    s,
                    user_uid=uid,
                    title=f"Admin Resolution: {action.replace('_', ' ').title()}",
                    message=admin_notes or f"Campus Admin updated '{found_rep.get('item_name', lost_rep.get('item_name', 'item'))}' to {new_report_status}.",
                    notif_type="item_returned" if action == "mark_returned" else "dispute_resolved",
                    match_id=match_id,
                    report_id=found_id or lost_id or "",
                    verification_status=verdict,
                )

        return jsonify({"match": updated_match})

    @app.patch("/api/admin/reports/<report_id>/status")
    @require_auth(get_store, admin_only=True)
    def admin_update_report_status(report_id: str):
        s = get_store()
        payload = request.get_json(silent=True) or {}
        status = (payload.get("status") or "").strip()
        allowed = {"open", "potential_match", "verification_pending", "verified", "returned", "disputed", "archived"}
        if status not in allowed:
            return jsonify({"error": f"Invalid status. Allowed: {', '.join(sorted(allowed))}"}), 400
        updated = s.update_doc("reports", report_id, {"status": status, "updated_at": utc_now_iso()})
        if not updated:
            return jsonify({"error": "Report not found."}), 404
        return jsonify({"report": updated})

    @app.delete("/api/admin/reports/<report_id>")
    @require_auth(get_store, admin_only=True)
    def admin_delete_report(report_id: str):
        s = get_store()
        if not s.delete_doc("reports", report_id):
            return jsonify({"error": "Report not found."}), 404
        return jsonify({"deleted": report_id})

    @app.patch("/api/admin/users/<uid>")
    @require_auth(get_store, admin_only=True)
    def admin_update_user(uid: str):
        s = get_store()
        payload = request.get_json(silent=True) or {}
        updates: Dict[str, Any] = {}
        if "role" in payload:
            if payload["role"] not in {"student", "admin"}:
                return jsonify({"error": "Role must be 'student' or 'admin'."}), 400
            updates["role"] = payload["role"]
        if "active" in payload:
            updates["active"] = bool(payload["active"])
        if not updates:
            return jsonify({"error": "No valid updates supplied."}), 400
        updated = s.update_doc("users", uid, updates, id_field="uid")
        if not updated:
            return jsonify({"error": "User not found."}), 404
        return jsonify({"user": sanitize_user(updated)})

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=Config.FLASK_PORT, debug=Config.FLASK_ENV == "development")
