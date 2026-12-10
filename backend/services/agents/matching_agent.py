import re
from datetime import datetime
from typing import Any, Dict, List, Set

from config import Config
from services.agents.vision_agent import get_gemini_client, parse_json_response

STOPWORDS = {
    "a", "an", "the", "and", "or", "in", "on", "at", "with", "near", "from",
    "to", "of", "for", "my", "is", "was", "it", "this", "that", "found", "lost",
    "campus", "left", "dropped", "inside", "outside",
}

COLOR_FAMILIES = {
    "midnight blue": "blue",
    "dark blue": "blue",
    "cobalt blue": "blue",
    "navy": "blue",
    "blue": "blue",
    "sky blue": "blue",
    "black": "black",
    "matte black": "black",
    "white": "white",
    "grey": "grey",
    "gray": "grey",
    "silver": "grey",
    "red": "red",
    "maroon": "red",
    "crimson": "red",
    "green": "green",
    "olive": "green",
    "yellow": "yellow",
    "gold": "yellow",
    "orange": "orange",
    "purple": "purple",
    "pink": "pink",
    "brown": "brown",
}


def _tokenize(text: str) -> Set[str]:
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {w for w in words if len(w) > 1 and w not in STOPWORDS}


def _jaccard(a: Set[str], b: Set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _normalize_color(color: str) -> str:
    c = (color or "").strip().lower()
    if c in COLOR_FAMILIES:
        return COLOR_FAMILIES[c]
    for key, family in COLOR_FAMILIES.items():
        if key in c:
            return family
    return c


def _location_zone(location: str) -> str:
    loc = (location or "").lower()
    for zone in ["library", "engineering", "recreation", "gym", "cafeteria", "student union", "dorm", "science", "auditorium", "parking", "quad"]:
        if zone in loc:
            return zone
    return loc.split("-")[0].strip()


def _parse_dt(date_str: str, time_str: str):
    try:
        t = time_str or "12:00"
        return datetime.strptime(f"{date_str} {t}", "%Y-%m-%d %H:%M")
    except Exception:
        try:
            return datetime.strptime(date_str, "%Y-%m-%d")
        except Exception:
            return None


def _heuristic_score_pair(lost_report: Dict[str, Any], found_report: Dict[str, Any]) -> Dict[str, Any]:
    # 1. Category score (weight 25%)
    lost_cat = (lost_report.get("category") or lost_report.get("ai_analysis", {}).get("detected_category") or "").lower()
    found_cat = (found_report.get("category") or found_report.get("ai_analysis", {}).get("detected_category") or "").lower()
    if lost_cat and found_cat and lost_cat == found_cat:
        category_score = 100
    elif lost_cat and found_cat and (lost_cat in found_cat or found_cat in lost_cat):
        category_score = 75
    else:
        category_score = 15

    # 2. Color & distinguishing features score (weight 20%)
    lost_col = _normalize_color(lost_report.get("color") or lost_report.get("ai_analysis", {}).get("primary_color", ""))
    found_col = _normalize_color(found_report.get("color") or found_report.get("ai_analysis", {}).get("primary_color", ""))
    color_pts = 95 if (lost_col and found_col and lost_col == found_col) else 25

    lost_feats = _tokenize(" ".join(lost_report.get("ai_analysis", {}).get("distinguishing_features", [])))
    found_feats = _tokenize(" ".join(found_report.get("ai_analysis", {}).get("distinguishing_features", [])))
    feat_sim = _jaccard(lost_feats, found_feats) * 100
    color_feature_score = round(color_pts * 0.65 + feat_sim * 0.35)

    # 3. Description & item name similarity (weight 25%)
    lost_tokens = _tokenize(f"{lost_report.get('item_name', '')} {lost_report.get('description', '')}")
    found_tokens = _tokenize(f"{found_report.get('item_name', '')} {found_report.get('description', '')}")
    desc_overlap = _jaccard(lost_tokens, found_tokens)
    description_score = min(100, round(desc_overlap * 145))

    # 4. Image / visual form & brand similarity (weight 15%)
    lost_ai = lost_report.get("ai_analysis", {})
    found_ai = found_report.get("ai_analysis", {})
    lost_vis = _tokenize(f"{lost_ai.get('shape_and_form', '')} {lost_ai.get('brand_or_text', '')} {lost_report.get('item_name', '')}")
    found_vis = _tokenize(f"{found_ai.get('shape_and_form', '')} {found_ai.get('brand_or_text', '')} {found_report.get('item_name', '')}")
    vis_overlap = _jaccard(lost_vis, found_vis)
    image_score = min(100, round(max(vis_overlap * 130, 50 if category_score == 100 and color_pts >= 90 else 20)))

    # 5. Time & campus location proximity (weight 15%)
    loc_a = (lost_report.get("location") or "").lower()
    loc_b = (found_report.get("location") or "").lower()
    if loc_a and loc_b and loc_a == loc_b:
        loc_pts = 100
    elif _location_zone(loc_a) == _location_zone(loc_b) and _location_zone(loc_a):
        loc_pts = 82
    else:
        loc_pts = 35

    dt_lost = _parse_dt(lost_report.get("date", ""), lost_report.get("time", ""))
    dt_found = _parse_dt(found_report.get("date", ""), found_report.get("time", ""))
    time_pts = 60
    if dt_lost and dt_found:
        diff_hours = (dt_found - dt_lost).total_seconds() / 3600.0
        if -2 <= diff_hours <= 24:
            time_pts = 95
        elif 24 < diff_hours <= 96:
            time_pts = 75
        elif diff_hours < -24:
            time_pts = 20  # Found significantly before it was reported lost
        else:
            time_pts = 50
    location_time_score = round(loc_pts * 0.6 + time_pts * 0.4)

    overall = round(
        category_score * 0.25
        + description_score * 0.25
        + color_feature_score * 0.20
        + image_score * 0.15
        + location_time_score * 0.15
    )

    reasons = []
    if category_score >= 90:
        reasons.append(f"Same category ({lost_report.get('category')})")
    if color_pts >= 90:
        reasons.append(f"matching color family ({lost_col})")
    if loc_pts >= 80:
        reasons.append(f"proximate campus zone ({found_report.get('location')})")
    if description_score >= 55:
        reasons.append("strong item & description token alignment")
    if not reasons:
        reasons.append("partial attribute overlap detected")

    return {
        "confidence_score": overall,
        "breakdown": {
            "image_score": image_score,
            "category_score": category_score,
            "description_score": description_score,
            "color_feature_score": color_feature_score,
            "location_time_score": location_time_score,
        },
        "rationale": "; ".join(reasons).capitalize() + ".",
    }


def score_match_pair(lost_report: Dict[str, Any], found_report: Dict[str, Any]) -> Dict[str, Any]:
    """Evaluate a Lost/Found report pair using heuristics + optional Gemini semantic refinement."""
    heuristic = _heuristic_score_pair(lost_report, found_report)

    # Use Gemini semantic scorer only for plausible candidates (>= 40 heuristic) to save API calls and boost accuracy
    client = get_gemini_client()
    if client is not None and heuristic["confidence_score"] >= 35:
        try:
            prompt = f"""You are the Smart Matching Agent for FindIt AI (campus lost & found).
Compare this LOST item and FOUND item across image/visual cues, category, description, color/features, and time/location proximity.
Return ONLY valid JSON:
{{
  "confidence_score": 0-100 integer,
  "breakdown": {{
    "image_score": 0-100 integer,
    "category_score": 0-100 integer,
    "description_score": 0-100 integer,
    "color_feature_score": 0-100 integer,
    "location_time_score": 0-100 integer
  }},
  "rationale": "concise 1-sentence matching explanation (do NOT leak confidential_details)"
}}

LOST REPORT:
- Name: {lost_report.get('item_name')}
- Category: {lost_report.get('category')}
- Color: {lost_report.get('color')}
- Location: {lost_report.get('location')} at {lost_report.get('date')} {lost_report.get('time')}
- Description: {lost_report.get('description')}
- AI Visual Summary: {lost_report.get('ai_analysis', {})}

FOUND REPORT:
- Name: {found_report.get('item_name')}
- Category: {found_report.get('category')}
- Color: {found_report.get('color')}
- Location: {found_report.get('location')} at {found_report.get('date')} {found_report.get('time')}
- Description: {found_report.get('description')}
- AI Visual Summary: {found_report.get('ai_analysis', {})}
"""
            resp = client.models.generate_content(model=Config.GEMINI_MODEL, contents=prompt)
            parsed = parse_json_response(getattr(resp, "text", "") or "")
            if parsed and isinstance(parsed.get("confidence_score"), (int, float)):
                return {
                    "confidence_score": int(max(0, min(100, parsed["confidence_score"]))),
                    "breakdown": parsed.get("breakdown") or heuristic["breakdown"],
                    "rationale": parsed.get("rationale") or heuristic["rationale"],
                }
        except Exception as exc:
            print(f"[FindIt AI] Gemini matching fallback triggered: {exc}")

    return heuristic


def find_candidate_matches(
    source_report: Dict[str, Any],
    all_reports: List[Dict[str, Any]],
    min_confidence: int = 45,
) -> List[Dict[str, Any]]:
    """Search opposite-type open/matched reports and return ranked candidate matches."""
    target_type = "found" if source_report.get("type") == "lost" else "lost"
    eligible_statuses = {"open", "potential_match", "verification_pending"}
    candidates = [
        r for r in all_reports
        if r.get("type") == target_type
        and r.get("id") != source_report.get("id")
        and r.get("status") in eligible_statuses
    ]

    results = []
    for candidate in candidates:
        lost_rep = source_report if source_report.get("type") == "lost" else candidate
        found_rep = candidate if source_report.get("type") == "lost" else source_report
        scored = score_match_pair(lost_rep, found_rep)
        if scored["confidence_score"] >= min_confidence:
            results.append({
                "lost_report": lost_rep,
                "found_report": found_rep,
                **scored,
            })

    results.sort(key=lambda x: x["confidence_score"], reverse=True)
    return results[:5]
