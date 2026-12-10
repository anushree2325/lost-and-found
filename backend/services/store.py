import json
import os
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from werkzeug.security import generate_password_hash

from config import Config


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _seed_demo_data() -> Dict[str, List[Dict[str, Any]]]:
    """Generate realistic campus Lost & Found seed data for fallback mode."""
    now = datetime.now(timezone.utc)
    today = now.strftime("%Y-%m-%d")
    yesterday = (now - timedelta(days=1)).strftime("%Y-%m-%d")
    two_days_ago = (now - timedelta(days=2)).strftime("%Y-%m-%d")
    three_days_ago = (now - timedelta(days=3)).strftime("%Y-%m-%d")

    users = [
        {
            "uid": "user-admin-1",
            "name": "Campus Safety Admin",
            "email": "admin@campus.edu",
            "student_id": "STAFF-001",
            "campus_department": "Campus Security & Student Affairs",
            "role": "admin",
            "password_hash": generate_password_hash("admin123"),
            "active": True,
            "created_at": (now - timedelta(days=30)).isoformat(),
        },
        {
            "uid": "user-student-1",
            "name": "Aarav Sharma",
            "email": "student@campus.edu",
            "student_id": "CS2026-104",
            "campus_department": "Computer Science",
            "role": "student",
            "password_hash": generate_password_hash("student123"),
            "active": True,
            "created_at": (now - timedelta(days=20)).isoformat(),
        },
        {
            "uid": "user-student-2",
            "name": "Maya Patel",
            "email": "maya.patel@campus.edu",
            "student_id": "EE2026-219",
            "campus_department": "Electrical Engineering",
            "role": "student",
            "password_hash": generate_password_hash("student123"),
            "active": True,
            "created_at": (now - timedelta(days=15)).isoformat(),
        },
    ]

    reports = [
        {
            "id": "rep-lost-101",
            "type": "lost",
            "item_name": "Sony WH-1000XM5 Wireless Headphones",
            "category": "Electronics",
            "color": "Midnight Blue",
            "description": "Over-ear noise cancelling headphones in a soft fabric carrying case. Left near the 3rd floor silent study pods.",
            "confidential_details": "Has a small metallic astronaut sticker inside the right earcup hinge and a braided USB-C cable inside the case.",
            "location": "Main Library - 3rd Floor",
            "date": yesterday,
            "time": "16:30",
            "image_url": "",
            "image_filename": "",
            "reporter_uid": "user-student-1",
            "reporter_name": "Aarav Sharma",
            "reporter_email": "student@campus.edu",
            "status": "potential_match",
            "ai_analysis": {
                "detected_category": "Electronics",
                "primary_color": "Midnight Blue",
                "secondary_colors": ["Silver", "Grey"],
                "shape_and_form": "Over-ear wireless headphones with carrying pouch",
                "distinguishing_features": ["Over-ear cushions", "Fabric zippered case"],
                "confidential_clues": ["Astronaut sticker on inner hinge", "Braided USB-C cable inside pouch"],
                "brand_or_text": "Sony",
                "description_consistency_score": 94,
                "consistency_notes": "Submitted description aligns cleanly with Electronics / Headphones attributes.",
                "analysis_source": "seed",
            },
            "created_at": (now - timedelta(hours=20)).isoformat(),
            "updated_at": (now - timedelta(hours=14)).isoformat(),
        },
        {
            "id": "rep-found-201",
            "type": "found",
            "item_name": "Blue Over-Ear Headphones in Grey Case",
            "category": "Electronics",
            "color": "Dark Blue",
            "description": "Found wireless over-ear headphones inside a grey zip case on a study desk near the window.",
            "confidential_details": "Inside the right hinge there is a tiny astronaut sticker; pouch contains a braided dark USB-C charging cord.",
            "location": "Main Library - 3rd Floor",
            "date": yesterday,
            "time": "18:10",
            "image_url": "",
            "image_filename": "",
            "reporter_uid": "user-student-2",
            "reporter_name": "Maya Patel",
            "reporter_email": "maya.patel@campus.edu",
            "status": "potential_match",
            "ai_analysis": {
                "detected_category": "Electronics",
                "primary_color": "Dark Blue",
                "secondary_colors": ["Grey"],
                "shape_and_form": "Foldable over-ear headphones with hard/fabric case",
                "distinguishing_features": ["Matte dark blue finish", "Grey carrying case"],
                "confidential_clues": ["Astronaut sticker inside right hinge", "Braided USB-C cord inside case"],
                "brand_or_text": "Sony",
                "description_consistency_score": 92,
                "consistency_notes": "Attributes match reported Electronics item.",
                "analysis_source": "seed",
            },
            "created_at": (now - timedelta(hours=18)).isoformat(),
            "updated_at": (now - timedelta(hours=14)).isoformat(),
        },
        {
            "id": "rep-lost-102",
            "type": "lost",
            "item_name": "Hydro Flask Insulated Bottle 32oz",
            "category": "Bottles & Tumblers",
            "color": "Cobalt Blue",
            "description": "Wide-mouth stainless steel water bottle with black straw lid. Dropped after basketball practice.",
            "confidential_details": "Dented bottom right edge and a faded Robotics Club QR sticker near the base.",
            "location": "Campus Recreation Center",
            "date": two_days_ago,
            "time": "19:15",
            "image_url": "",
            "image_filename": "",
            "reporter_uid": "user-student-2",
            "reporter_name": "Maya Patel",
            "reporter_email": "maya.patel@campus.edu",
            "status": "open",
            "ai_analysis": {
                "detected_category": "Bottles & Tumblers",
                "primary_color": "Cobalt Blue",
                "secondary_colors": ["Black"],
                "shape_and_form": "Cylindrical insulated bottle with straw cap",
                "distinguishing_features": ["Wide-mouth black lid", "32oz stainless body"],
                "confidential_clues": ["Dent on bottom right edge", "Robotics Club QR sticker near base"],
                "brand_or_text": "Hydro Flask",
                "description_consistency_score": 90,
                "consistency_notes": "Consistent bottle category and color.",
                "analysis_source": "seed",
            },
            "created_at": (now - timedelta(days=2)).isoformat(),
            "updated_at": (now - timedelta(days=2)).isoformat(),
        },
        {
            "id": "rep-found-202",
            "type": "found",
            "item_name": "Student ID Card & Key Fob Lanyard",
            "category": "ID & Cards",
            "color": "Navy & White",
            "description": "Found a campus lanyard with dorm keycard and brass room key outside the cafeteria entrance.",
            "confidential_details": "Keychain has a miniature blue Rubik's cube charm and card sleeve has a handwritten locker combo '14-28-09'.",
            "location": "Student Union Cafeteria",
            "date": today,
            "time": "09:45",
            "image_url": "",
            "image_filename": "",
            "reporter_uid": "user-admin-1",
            "reporter_name": "Campus Safety Admin",
            "reporter_email": "admin@campus.edu",
            "status": "open",
            "ai_analysis": {
                "detected_category": "ID & Cards",
                "primary_color": "Navy",
                "secondary_colors": ["White", "Brass"],
                "shape_and_form": "Fabric neck lanyard with plastic badge holder and keys",
                "distinguishing_features": ["Navy lanyard strap", "Plastic ID holder", "Brass key"],
                "confidential_clues": ["Blue Rubik's cube charm", "Handwritten locker combo inside sleeve"],
                "brand_or_text": "Campus ID",
                "description_consistency_score": 95,
                "consistency_notes": "Matches ID & Cards attributes.",
                "analysis_source": "seed",
            },
            "created_at": (now - timedelta(hours=3)).isoformat(),
            "updated_at": (now - timedelta(hours=3)).isoformat(),
        },
        {
            "id": "rep-lost-103",
            "type": "lost",
            "item_name": "TI-84 Plus CE Graphing Calculator",
            "category": "Academic & Books",
            "color": "Black",
            "description": "Graphing calculator with slide cover lost in Engineering Hall room 204 after calculus quiz.",
            "confidential_details": "Initials 'A.S.' scratched lightly on the back battery cover.",
            "location": "Engineering Hall - Room 204",
            "date": three_days_ago,
            "time": "11:20",
            "image_url": "",
            "image_filename": "",
            "reporter_uid": "user-student-1",
            "reporter_name": "Aarav Sharma",
            "reporter_email": "student@campus.edu",
            "status": "returned",
            "ai_analysis": {
                "detected_category": "Academic & Books",
                "primary_color": "Black",
                "secondary_colors": ["Silver"],
                "shape_and_form": "Rectangular graphing calculator with protective slide case",
                "distinguishing_features": ["Slide cover", "Color screen model"],
                "confidential_clues": ["Initials A.S. on battery cover"],
                "brand_or_text": "Texas Instruments TI-84 Plus CE",
                "description_consistency_score": 96,
                "consistency_notes": "Clear match with academic device.",
                "analysis_source": "seed",
            },
            "created_at": (now - timedelta(days=3)).isoformat(),
            "updated_at": (now - timedelta(days=1)).isoformat(),
        },
        {
            "id": "rep-found-203",
            "type": "found",
            "item_name": "TI-84 Graphing Calculator",
            "category": "Academic & Books",
            "color": "Black",
            "description": "Turned in to Engineering desk after morning calculus section in Room 204.",
            "confidential_details": "Initials 'A.S.' etched on the rear battery lid.",
            "location": "Engineering Hall - Room 204",
            "date": three_days_ago,
            "time": "12:00",
            "image_url": "",
            "image_filename": "",
            "reporter_uid": "user-admin-1",
            "reporter_name": "Campus Safety Admin",
            "reporter_email": "admin@campus.edu",
            "status": "returned",
            "ai_analysis": {
                "detected_category": "Academic & Books",
                "primary_color": "Black",
                "secondary_colors": [],
                "shape_and_form": "Graphing calculator",
                "distinguishing_features": ["Black protective shell"],
                "confidential_clues": ["Etched initials A.S. on rear lid"],
                "brand_or_text": "Texas Instruments",
                "description_consistency_score": 95,
                "consistency_notes": "Verified returned.",
                "analysis_source": "seed",
            },
            "created_at": (now - timedelta(days=3)).isoformat(),
            "updated_at": (now - timedelta(days=1)).isoformat(),
        },
    ]

    matches = [
        {
            "id": "match-101-201",
            "lost_report_id": "rep-lost-101",
            "found_report_id": "rep-found-201",
            "lost_owner_uid": "user-student-1",
            "found_reporter_uid": "user-student-2",
            "confidence_score": 91,
            "breakdown": {
                "image_score": 88,
                "category_score": 100,
                "description_score": 89,
                "color_feature_score": 90,
                "location_time_score": 95,
            },
            "rationale": "Exact category match (Electronics), same campus zone (Main Library - 3rd Floor) within 2 hours, strong color & carrying-case alignment.",
            "status": "pending_verification",
            "flagged_for_admin": False,
            "dispute_reason": "",
            "dispute_by_uid": "",
            "admin_notes": "",
            "created_at": (now - timedelta(hours=14)).isoformat(),
            "updated_at": (now - timedelta(hours=14)).isoformat(),
        },
        {
            "id": "match-103-203",
            "lost_report_id": "rep-lost-103",
            "found_report_id": "rep-found-203",
            "lost_owner_uid": "user-student-1",
            "found_reporter_uid": "user-admin-1",
            "confidence_score": 96,
            "breakdown": {
                "image_score": 92,
                "category_score": 100,
                "description_score": 95,
                "color_feature_score": 96,
                "location_time_score": 98,
            },
            "rationale": "Exact Engineering Hall Room 204 match and verified initials on rear cover.",
            "status": "resolved",
            "flagged_for_admin": False,
            "dispute_reason": "",
            "dispute_by_uid": "",
            "admin_notes": "Handed back at Security Desk.",
            "created_at": (now - timedelta(days=2)).isoformat(),
            "updated_at": (now - timedelta(days=1)).isoformat(),
        },
    ]

    verifications = [
        {
            "id": "ver-101-201",
            "match_id": "match-101-201",
            "claimant_uid": "user-student-1",
            "found_report_id": "rep-found-201",
            "questions": [
                {
                    "id": "q1",
                    "question": "Are there any stickers, decals, or markings hidden on the inside of the headphones? If so, what does it depict and where is it placed?",
                    "hint_category": "hidden_marking",
                },
                {
                    "id": "q2",
                    "question": "Besides the headphones themselves, is there any accessory stored inside the carrying pouch, and what does it look like?",
                    "hint_category": "contents",
                },
                {
                    "id": "q3",
                    "question": "What is the exact brand/model of the headphones and roughly where on the 3rd floor were you sitting?",
                    "hint_category": "context",
                },
            ],
            "answers": [],
            "score": None,
            "verdict": "pending",
            "evaluation_notes": "",
            "evaluated_by": "",
            "created_at": (now - timedelta(hours=14)).isoformat(),
            "updated_at": (now - timedelta(hours=14)).isoformat(),
        }
    ]

    notifications = [
        {
            "id": "notif-1",
            "user_uid": "user-student-1",
            "title": "High-Confidence Match Found (91%)",
            "message": "Your lost Sony WH-1000XM5 Wireless Headphones matched a found item at Main Library - 3rd Floor. Answer 3 quick ownership verification questions to claim it.",
            "type": "verification_required",
            "match_id": "match-101-201",
            "report_id": "rep-lost-101",
            "verification_status": "pending",
            "read": False,
            "created_at": (now - timedelta(hours=14)).isoformat(),
        },
        {
            "id": "notif-2",
            "user_uid": "user-student-2",
            "title": "Potential Owner Identified (91%)",
            "message": "The Blue Over-Ear Headphones you found at Main Library matched an active lost report. Ownership verification is currently underway.",
            "type": "match_found",
            "match_id": "match-101-201",
            "report_id": "rep-found-201",
            "verification_status": "pending",
            "read": False,
            "created_at": (now - timedelta(hours=14)).isoformat(),
        },
        {
            "id": "notif-3",
            "user_uid": "user-student-1",
            "title": "Item Marked Returned",
            "message": "Your TI-84 Plus CE Graphing Calculator recovery has been marked Returned.",
            "type": "item_returned",
            "match_id": "match-103-203",
            "report_id": "rep-lost-103",
            "verification_status": "verified",
            "read": True,
            "created_at": (now - timedelta(days=1)).isoformat(),
        },
    ]

    workflow_logs = [
        {
            "id": "wf-seed-101",
            "report_id": "rep-found-201",
            "steps": [
                {"step_number": 1, "name": "Receive New Report", "status": "completed", "detail": "Received found report rep-found-201", "timestamp": (now - timedelta(hours=14)).isoformat()},
                {"step_number": 2, "name": "AI Image Intelligence", "status": "completed", "detail": "Extracted Electronics / Dark Blue / 2 confidential clues", "timestamp": (now - timedelta(hours=14)).isoformat()},
                {"step_number": 3, "name": "Search Existing Reports", "status": "completed", "detail": "Scanned open lost reports", "timestamp": (now - timedelta(hours=14)).isoformat()},
                {"step_number": 4, "name": "Smart Matching", "status": "completed", "detail": "Matched rep-lost-101 with 91% confidence", "timestamp": (now - timedelta(hours=14)).isoformat()},
                {"step_number": 5, "name": "Ownership Verification", "status": "completed", "detail": "Generated 3 blind verification questions", "timestamp": (now - timedelta(hours=14)).isoformat()},
                {"step_number": 6, "name": "Notify Relevant Users", "status": "completed", "detail": "Notified student owner and finder", "timestamp": (now - timedelta(hours=14)).isoformat()},
                {"step_number": 7, "name": "Update Recovery Status", "status": "completed", "detail": "Status set to potential_match", "timestamp": (now - timedelta(hours=14)).isoformat()},
            ],
            "created_at": (now - timedelta(hours=14)).isoformat(),
        }
    ]

    return {
        "users": users,
        "reports": reports,
        "matches": matches,
        "verifications": verifications,
        "notifications": notifications,
        "workflow_logs": workflow_logs,
    }


class LocalFallbackStore:
    """Thread-safe JSON file store used when Firebase credentials are not configured."""

    def __init__(self, db_path: Path, upload_dir: Path):
        self.db_path = db_path
        self.upload_dir = upload_dir
        self._lock = threading.RLock()
        self.mode = "local_fallback"
        self.storage_mode = "local_fallback"
        self._ensure_initialized()

    def _ensure_initialized(self) -> None:
        with self._lock:
            if not self.db_path.exists():
                self._write_data(_seed_demo_data())

    def _read_data(self) -> Dict[str, List[Dict[str, Any]]]:
        with self._lock:
            if not self.db_path.exists():
                data = _seed_demo_data()
                self._write_data(data)
                return data
            with open(self.db_path, "r", encoding="utf-8") as f:
                return json.load(f)

    def _write_data(self, data: Dict[str, List[Dict[str, Any]]]) -> None:
        with self._lock:
            tmp_path = self.db_path.with_suffix(".tmp")
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            os.replace(tmp_path, self.db_path)

    def list_docs(self, collection: str, filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        data = self._read_data()
        items = list(data.get(collection, []))
        if filters:
            for key, val in filters.items():
                if val is not None:
                    items = [item for item in items if item.get(key) == val]
        return items

    def get_doc(self, collection: str, doc_id: str, id_field: str = "id") -> Optional[Dict[str, Any]]:
        for item in self.list_docs(collection):
            if item.get(id_field) == doc_id:
                return item
        return None

    def upsert_doc(self, collection: str, doc_id: str, doc: Dict[str, Any], id_field: str = "id") -> Dict[str, Any]:
        with self._lock:
            data = self._read_data()
            items = data.setdefault(collection, [])
            doc_copy = dict(doc)
            doc_copy[id_field] = doc_id
            for idx, existing in enumerate(items):
                if existing.get(id_field) == doc_id:
                    items[idx] = doc_copy
                    self._write_data(data)
                    return doc_copy
            items.append(doc_copy)
            self._write_data(data)
            return doc_copy

    def update_doc(self, collection: str, doc_id: str, updates: Dict[str, Any], id_field: str = "id") -> Optional[Dict[str, Any]]:
        with self._lock:
            data = self._read_data()
            items = data.setdefault(collection, [])
            for idx, existing in enumerate(items):
                if existing.get(id_field) == doc_id:
                    updated = dict(existing)
                    updated.update(updates)
                    items[idx] = updated
                    self._write_data(data)
                    return updated
            return None

    def delete_doc(self, collection: str, doc_id: str, id_field: str = "id") -> bool:
        with self._lock:
            data = self._read_data()
            items = data.setdefault(collection, [])
            new_items = [item for item in items if item.get(id_field) != doc_id]
            if len(new_items) == len(items):
                return False
            data[collection] = new_items
            self._write_data(data)
            return True

    def save_image(self, image_bytes: bytes, ext: str, content_type: str) -> Dict[str, str]:
        filename = f"{uuid.uuid4().hex}.{ext}"
        target = self.upload_dir / filename
        with open(target, "wb") as f:
            f.write(image_bytes)
        return {
            "filename": filename,
            "url": f"/api/uploads/{filename}",
        }


class FirestoreStore:
    """Firebase Firestore + Firebase Storage persistence backend."""

    def __init__(self, db_client: Any, bucket: Any, upload_dir: Path):
        self.db = db_client
        self.bucket = bucket
        self.upload_dir = upload_dir
        self.mode = "firebase"
        self.storage_mode = "firebase_storage" if bucket is not None else "local_fallback"

    def list_docs(self, collection: str, filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        ref = self.db.collection(collection)
        if filters:
            for key, val in filters.items():
                if val is not None:
                    ref = ref.where(key, "==", val)
        docs = []
        for snap in ref.stream():
            d = snap.to_dict() or {}
            if "id" not in d and "uid" not in d:
                d["id"] = snap.id
            docs.append(d)
        return docs

    def get_doc(self, collection: str, doc_id: str, id_field: str = "id") -> Optional[Dict[str, Any]]:
        snap = self.db.collection(collection).document(doc_id).get()
        if snap.exists:
            d = snap.to_dict() or {}
            d.setdefault(id_field, snap.id)
            return d
        return None

    def upsert_doc(self, collection: str, doc_id: str, doc: Dict[str, Any], id_field: str = "id") -> Dict[str, Any]:
        doc_copy = dict(doc)
        doc_copy[id_field] = doc_id
        self.db.collection(collection).document(doc_id).set(doc_copy)
        return doc_copy

    def update_doc(self, collection: str, doc_id: str, updates: Dict[str, Any], id_field: str = "id") -> Optional[Dict[str, Any]]:
        ref = self.db.collection(collection).document(doc_id)
        snap = ref.get()
        if not snap.exists:
            return None
        ref.update(updates)
        updated = ref.get().to_dict() or {}
        updated.setdefault(id_field, doc_id)
        return updated

    def delete_doc(self, collection: str, doc_id: str, id_field: str = "id") -> bool:
        ref = self.db.collection(collection).document(doc_id)
        snap = ref.get()
        if not snap.exists:
            return False
        ref.delete()
        return True

    def save_image(self, image_bytes: bytes, ext: str, content_type: str) -> Dict[str, str]:
        filename = f"{uuid.uuid4().hex}.{ext}"
        if self.bucket is not None:
            blob_path = f"reports/{filename}"
            blob = self.bucket.blob(blob_path)
            blob.upload_from_string(image_bytes, content_type=content_type)
            # Generate a 7-day signed URL so private buckets still protect uploaded images
            url = blob.generate_signed_url(expiration=timedelta(days=7), method="GET")
            return {
                "filename": blob_path,
                "url": url,
            }
        target = self.upload_dir / filename
        with open(target, "wb") as f:
            f.write(image_bytes)
        return {
            "filename": filename,
            "url": f"/api/uploads/{filename}",
        }


def create_store():
    """Initialize FirestoreStore if Firebase credentials are valid, else LocalFallbackStore."""
    cred_path = Config.FIREBASE_CREDENTIALS_PATH
    cred_json = Config.FIREBASE_CREDENTIALS_JSON
    bucket_name = Config.FIREBASE_STORAGE_BUCKET

    if cred_path or cred_json:
        try:
            import firebase_admin
            from firebase_admin import credentials, firestore, storage

            if not firebase_admin._apps:
                if cred_json:
                    cred = credentials.Certificate(json.loads(cred_json))
                else:
                    cred = credentials.Certificate(cred_path)
                options = {"storageBucket": bucket_name} if bucket_name else None
                firebase_admin.initialize_app(cred, options=options)

            db_client = firestore.client()
            bucket = storage.bucket() if bucket_name else None
            return FirestoreStore(db_client=db_client, bucket=bucket, upload_dir=Config.UPLOAD_DIR)
        except Exception as exc:
            print(f"[FindIt AI] Firebase init failed ({exc}); falling back to LocalFallbackStore.")

    return LocalFallbackStore(db_path=Config.LOCAL_DB_PATH, upload_dir=Config.UPLOAD_DIR)
