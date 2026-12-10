import uuid
from typing import Any, Dict

from services.store import utc_now_iso


def create_notification(
    store: Any,
    user_uid: str,
    title: str,
    message: str,
    notif_type: str,
    match_id: str = "",
    report_id: str = "",
    verification_status: str = "",
) -> Dict[str, Any]:
    notif_id = f"notif-{uuid.uuid4().hex[:10]}"
    notif = {
        "id": notif_id,
        "user_uid": user_uid,
        "title": title,
        "message": message,
        "type": notif_type,
        "match_id": match_id,
        "report_id": report_id,
        "verification_status": verification_status,
        "read": False,
        "created_at": utc_now_iso(),
    }
    return store.upsert_doc("notifications", notif_id, notif)


def notify_match_created(
    store: Any,
    lost_report: Dict[str, Any],
    found_report: Dict[str, Any],
    match_doc: Dict[str, Any],
) -> None:
    score = match_doc.get("confidence_score", 0)
    match_id = match_doc.get("id", "")
    status = "flagged_for_admin" if match_doc.get("flagged_for_admin") else "pending"

    if lost_report.get("reporter_uid"):
        create_notification(
            store=store,
            user_uid=lost_report["reporter_uid"],
            title=f"Potential Match Found ({score}%)",
            message=(
                f"Your lost '{lost_report.get('item_name')}' matched a found item reported near "
                f"{found_report.get('location')}. Complete ownership verification to claim it."
            ),
            notif_type="verification_required",
            match_id=match_id,
            report_id=lost_report.get("id", ""),
            verification_status=status,
        )

    if found_report.get("reporter_uid") and found_report.get("reporter_uid") != lost_report.get("reporter_uid"):
        create_notification(
            store=store,
            user_uid=found_report["reporter_uid"],
            title=f"Possible Owner Identified ({score}%)",
            message=(
                f"The '{found_report.get('item_name')}' you reported matched a lost item report. "
                f"Ownership verification is in progress."
            ),
            notif_type="match_found",
            match_id=match_id,
            report_id=found_report.get("id", ""),
            verification_status=status,
        )


def notify_verification_outcome(
    store: Any,
    match_doc: Dict[str, Any],
    lost_report: Dict[str, Any],
    found_report: Dict[str, Any],
    verdict: str,
) -> None:
    match_id = match_doc.get("id", "")
    if verdict == "verified":
        if lost_report.get("reporter_uid"):
            create_notification(
                store,
                user_uid=lost_report["reporter_uid"],
                title="Ownership Verified!",
                message=f"Ownership of '{found_report.get('item_name')}' has been verified. Coordinate pickup via Campus Security or the finder.",
                notif_type="verification_passed",
                match_id=match_id,
                report_id=lost_report.get("id", ""),
                verification_status="verified",
            )
        if found_report.get("reporter_uid") and found_report.get("reporter_uid") != lost_report.get("reporter_uid"):
            create_notification(
                store,
                user_uid=found_report["reporter_uid"],
                title="Claimant Ownership Verified",
                message=f"The claimant for '{found_report.get('item_name')}' passed ownership verification.",
                notif_type="verification_passed",
                match_id=match_id,
                report_id=found_report.get("id", ""),
                verification_status="verified",
            )
    elif verdict == "needs_admin_review":
        if lost_report.get("reporter_uid"):
            create_notification(
                store,
                user_uid=lost_report["reporter_uid"],
                title="Verification Sent to Admin Review",
                message=f"Your verification answers for '{found_report.get('item_name')}' need Campus Admin review before release.",
                notif_type="admin_review",
                match_id=match_id,
                report_id=lost_report.get("id", ""),
                verification_status="needs_admin_review",
            )
        # Notify all admins
        for admin in store.list_docs("users", {"role": "admin"}):
            create_notification(
                store,
                user_uid=admin["uid"],
                title="Uncertain Verification Flagged",
                message=f"Match {match_id} for '{found_report.get('item_name')}' requires administrator review.",
                notif_type="admin_review",
                match_id=match_id,
                report_id=found_report.get("id", ""),
                verification_status="needs_admin_review",
            )
    elif verdict == "rejected":
        if lost_report.get("reporter_uid"):
            create_notification(
                store,
                user_uid=lost_report["reporter_uid"],
                title="Verification Not Approved",
                message=f"Your answers for '{found_report.get('item_name')}' did not match confidential records. You may request an admin dispute review if needed.",
                notif_type="admin_review",
                match_id=match_id,
                report_id=lost_report.get("id", ""),
                verification_status="rejected",
            )
