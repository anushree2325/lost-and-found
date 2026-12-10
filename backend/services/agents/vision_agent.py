import io
import json
import re
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image

from config import Config

ALLOWED_CATEGORIES = [
    "Electronics",
    "Bags & Backpacks",
    "ID & Cards",
    "Keys & Lanyards",
    "Clothing & Accessories",
    "Academic & Books",
    "Bottles & Tumblers",
    "Jewelry & Watches",
    "Sports & Gear",
    "Other",
]

COLOR_PALETTE = {
    "Black": (25, 25, 28),
    "White": (240, 240, 245),
    "Grey": (135, 140, 148),
    "Silver": (192, 198, 206),
    "Navy": (28, 48, 92),
    "Blue": (45, 105, 210),
    "Red": (195, 50, 50),
    "Green": (45, 145, 85),
    "Yellow": (230, 195, 55),
    "Orange": (230, 125, 45),
    "Purple": (125, 65, 175),
    "Pink": (225, 120, 165),
    "Brown": (125, 80, 50),
    "Gold": (205, 168, 70),
}

CATEGORY_KEYWORDS = {
    "Electronics": ["phone", "iphone", "samsung", "laptop", "macbook", "ipad", "tablet", "earbud", "airpod", "headphone", "sony", "charger", "powerbank", "mouse", "keyboard", "usb", "smartwatch"],
    "Bags & Backpacks": ["backpack", "bag", "tote", "duffel", "satchel", "sling", "pouch", "luggage", "jansport", "north face"],
    "ID & Cards": ["id", "card", "wallet", "license", "passport", "badge", "credit", "debit", "metro", "transit"],
    "Keys & Lanyards": ["key", "keys", "keychain", "lanyard", "fob", "car key"],
    "Clothing & Accessories": ["jacket", "hoodie", "coat", "scarf", "hat", "cap", "glasses", "sunglasses", "gloves", "umbrella", "sweater"],
    "Academic & Books": ["book", "textbook", "notebook", "binder", "calculator", "ti-84", "pen", "pencil", "folder", "lab coat"],
    "Bottles & Tumblers": ["bottle", "hydro flask", "hydroflask", "tumbler", "stanley", "thermos", "mug", "yeti", "flask"],
    "Jewelry & Watches": ["watch", "ring", "bracelet", "necklace", "earring", "rolex", "casio"],
    "Sports & Gear": ["ball", "racket", "helmet", "skateboard", "mat", "goggles", "cleats", "jersey"],
}


def get_gemini_client():
    if not Config.GEMINI_API_KEY:
        return None
    try:
        from google import genai
        return genai.Client(api_key=Config.GEMINI_API_KEY)
    except Exception as exc:
        print(f"[FindIt AI] Could not initialize Gemini client: {exc}")
        return None


def parse_json_response(text: str) -> Optional[Dict[str, Any]]:
    if not text:
        return None
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                return None
        return None


def _nearest_color_name(rgb: Tuple[int, int, int]) -> str:
    r, g, b = rgb
    best_name = "Grey"
    best_dist = float("inf")
    for name, (cr, cg, cb) in COLOR_PALETTE.items():
        dist = (r - cr) ** 2 + (g - cg) ** 2 + (b - cb) ** 2
        if dist < best_dist:
            best_dist = dist
            best_name = name
    return best_name


def _extract_image_colors_and_shape(image_bytes: bytes) -> Tuple[str, List[str], str]:
    try:
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        width, height = img.size
        ratio = width / max(height, 1)
        if ratio > 1.35:
            shape = "Wide horizontal rectangular object"
        elif ratio < 0.75:
            shape = "Tall vertical object"
        else:
            shape = "Compact square or rounded object"

        resized = img.resize((48, 48))
        getter = getattr(resized, "get_flattened_data", None)
        pixels = list(getter() if getter else resized.getdata())
        counts: Dict[str, int] = {}
        for px in pixels:
            cname = _nearest_color_name(px)
            counts[cname] = counts.get(cname, 0) + 1

        sorted_colors = [c for c, _ in sorted(counts.items(), key=lambda kv: kv[1], reverse=True)]
        primary = sorted_colors[0] if sorted_colors else "Unknown"
        secondary = [c for c in sorted_colors[1:3] if c != primary]
        return primary, secondary, shape
    except Exception:
        return "Unknown", [], "Standard portable item"


def _infer_category_from_text(text: str, submitted_category: str) -> str:
    lowered = (text or "").lower()
    for cat, keywords in CATEGORY_KEYWORDS.items():
        if any(kw in lowered for kw in keywords):
            return cat
    return submitted_category if submitted_category in ALLOWED_CATEGORIES else "Other"


def _heuristic_analyze(
    image_bytes: Optional[bytes],
    item_name: str,
    category: str,
    color: str,
    description: str,
    confidential_details: str,
) -> Dict[str, Any]:
    combined_text = f"{item_name} {description}".strip()
    detected_category = _infer_category_from_text(combined_text, category)

    if image_bytes:
        img_primary, img_secondary, shape = _extract_image_colors_and_shape(image_bytes)
    else:
        img_primary = color or "Unknown"
        img_secondary = []
        shape = "Reported item without image attachment"

    primary_color = color.strip() if color and not image_bytes else (img_primary if img_primary != "Unknown" else (color or "Unknown"))

    # Consistency check between submitted fields and extracted cues
    consistency = 88
    notes = []
    if category and detected_category and category.lower() != detected_category.lower() and detected_category != "Other":
        consistency -= 18
        notes.append(f"Submitted category '{category}' differs from detected '{detected_category}'.")
    if color and img_primary != "Unknown" and image_bytes:
        if color.lower() not in img_primary.lower() and img_primary.lower() not in color.lower():
            consistency -= 12
            notes.append(f"Submitted color '{color}' varies from dominant image tone '{img_primary}'.")
    if not notes:
        notes.append("Image attributes and submitted description are consistent.")

    # Extract public distinguishing phrases and confidential clues
    distinguishing = []
    for token in ["case", "cover", "strap", "zipper", "sticker", "scratch", "dent", "engraved", "keychain", "pouch", "lid", "sleeve"]:
        if token in combined_text.lower():
            distinguishing.append(f"Mentions {token}")
    if not distinguishing and item_name:
        distinguishing.append(f"Item appearance matches {item_name}")

    conf_clues = []
    if confidential_details:
        parts = [p.strip() for p in re.split(r"[.;,\n]+", confidential_details) if len(p.strip()) > 3]
        conf_clues.extend(parts[:4])

    return {
        "detected_category": detected_category,
        "primary_color": primary_color,
        "secondary_colors": img_secondary,
        "shape_and_form": shape,
        "distinguishing_features": distinguishing[:5],
        "confidential_clues": conf_clues,
        "brand_or_text": "",
        "description_consistency_score": max(35, min(100, consistency)),
        "consistency_notes": " ".join(notes),
        "analysis_source": "heuristic_fallback",
    }


def analyze_item(
    image_bytes: Optional[bytes],
    mime_type: str = "image/jpeg",
    item_name: str = "",
    category: str = "",
    color: str = "",
    description: str = "",
    confidential_details: str = "",
) -> Dict[str, Any]:
    """Analyze item image & text with Gemini Vision (falling back to local heuristics if unavailable)."""
    client = get_gemini_client()
    if client is not None:
        try:
            from google.genai import types

            prompt = f"""You are the AI Image Intelligence module for a campus Lost & Found system (FindIt AI).
Analyze the provided item details (and image, if attached) and return ONLY valid JSON with these exact keys:
{{
  "detected_category": "one of {', '.join(ALLOWED_CATEGORIES)}",
  "primary_color": "main color",
  "secondary_colors": ["list of secondary colors"],
  "shape_and_form": "brief description of shape/form factor",
  "distinguishing_features": ["publicly visible non-secret features (3-5 short phrases)"],
  "confidential_clues": ["specific private/subtle details useful ONLY for blind ownership verification (stickers, scratches, inner contents, engravings, serial fragments)"],
  "brand_or_text": "detected brand or visible text, or empty string",
  "description_consistency_score": 0-100 integer comparing visual evidence against submitted description,
  "consistency_notes": "1-2 sentence explanation of consistency between image and submitted metadata"
}}

Submitted metadata:
- Item Name: {item_name}
- Submitted Category: {category}
- Submitted Color: {color}
- Public Description: {description}
- Confidential Reporter Notes: {confidential_details}
"""
            contents: List[Any] = [prompt]
            if image_bytes:
                contents.append(types.Part.from_bytes(data=image_bytes, mime_type=mime_type or "image/jpeg"))

            response = client.models.generate_content(
                model=Config.GEMINI_MODEL,
                contents=contents,
            )
            parsed = parse_json_response(getattr(response, "text", "") or "")
            if parsed and isinstance(parsed, dict):
                parsed["analysis_source"] = "gemini"
                parsed.setdefault("detected_category", category or "Other")
                parsed.setdefault("primary_color", color or "Unknown")
                parsed.setdefault("secondary_colors", [])
                parsed.setdefault("shape_and_form", "")
                parsed.setdefault("distinguishing_features", [])
                parsed.setdefault("confidential_clues", [])
                parsed.setdefault("brand_or_text", "")
                parsed.setdefault("description_consistency_score", 85)
                parsed.setdefault("consistency_notes", "Analyzed with Gemini Vision.")
                return parsed
        except Exception as exc:
            print(f"[FindIt AI] Gemini Vision analysis fallback triggered: {exc}")

    return _heuristic_analyze(
        image_bytes=image_bytes,
        item_name=item_name,
        category=category,
        color=color,
        description=description,
        confidential_details=confidential_details,
    )
