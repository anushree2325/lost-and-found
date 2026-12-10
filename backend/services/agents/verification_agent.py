import re
from typing import Any, Dict, List

from config import Config
from services.agents.vision_agent import get_gemini_client, parse_json_response


def generate_verification_questions(found_report: Dict[str, Any]) -> List[Dict[str, str]]:
    """
    Generate blind ownership verification questions from confidential found-item details.
    CRITICAL: Questions must NEVER reveal the confidential answer or hidden marks.
    """
    conf_details = (found_report.get("confidential_details") or "").strip()
    ai_clues = found_report.get("ai_analysis", {}).get("confidential_clues", [])
    category = found_report.get("category", "item")
    item_name = found_report.get("item_name", "item")

    client = get_gemini_client()
    if client is not None:
        try:
            prompt = f"""You are the Ownership Verification Agent for FindIt AI.
Generate 3 clear, non-leading verification questions to test whether a claimant truly owns this FOUND item.
STRICT SECURITY RULE: NEVER reveal or hint at the secret/confidential details inside the questions themselves! Ask open questions whose answers only the true owner would know.

Found Item:
- Item Name: {item_name}
- Category: {category}
- Public Description: {found_report.get('description')}
- Confidential Details (DO NOT REVEAL IN QUESTIONS): {conf_details}
- AI Confidential Clues (DO NOT REVEAL IN QUESTIONS): {ai_clues}

Return ONLY valid JSON:
{{
  "questions": [
    {{"id": "q1", "question": "...", "hint_category": "hidden_marking"}},
    {{"id": "q2", "question": "...", "hint_category": "contents"}},
    {{"id": "q3", "question": "...", "hint_category": "context"}}
  ]
}}
"""
            resp = client.models.generate_content(model=Config.GEMINI_MODEL, contents=prompt)
            parsed = parse_json_response(getattr(resp, "text", "") or "")
            if parsed and isinstance(parsed.get("questions"), list) and len(parsed["questions"]) >= 2:
                return parsed["questions"][:3]
        except Exception as exc:
            print(f"[FindIt AI] Gemini verification question fallback triggered: {exc}")

    # Deterministic safe blind questions (never leak confidential_details)
    questions: List[Dict[str, str]] = [
        {
            "id": "q1",
            "question": f"Does this {category.lower()} have any stickers, engravings, initials, dents, or unique markings? If yes, describe what it is and where it is located.",
            "hint_category": "hidden_marking",
        },
        {
            "id": "q2",
            "question": f"Are there any personal items, accessories, charms, or specific contents inside or attached to this {item_name.lower()}?",
            "hint_category": "contents",
        },
        {
            "id": "q3",
            "question": "What exact brand/model is it, and roughly what time and specific spot on campus did you last have it?",
            "hint_category": "context",
        },
    ]
    return questions


def evaluate_verification_answers(
    found_report: Dict[str, Any],
    lost_report: Dict[str, Any],
    questions: List[Dict[str, str]],
    answers: List[Dict[str, str]],
) -> Dict[str, Any]:
    """
    Evaluate claimant answers against confidential found-item details.
    Returns: { score: int, verdict: 'verified'|'needs_admin_review'|'rejected', evaluation_notes: str }
    """
    conf_details = (found_report.get("confidential_details") or "").strip()
    ai_clues = found_report.get("ai_analysis", {}).get("confidential_clues", [])
    brand = found_report.get("ai_analysis", {}).get("brand_or_text", "")

    qa_pairs = []
    answer_map = {a.get("question_id"): (a.get("answer") or "").strip() for a in answers}
    for q in questions:
        qa_pairs.append({"question": q.get("question"), "claimant_answer": answer_map.get(q.get("id"), "")})

    client = get_gemini_client()
    if client is not None:
        try:
            prompt = f"""You are the Ownership Verification Judge for FindIt AI.
Evaluate the claimant's answers against the confidential found-item evidence.
Do NOT reveal confidential secrets in evaluation_notes if rejected!

GROUND TRUTH (CONFIDENTIAL):
- Found Item: {found_report.get('item_name')} ({found_report.get('category')}, {found_report.get('color')})
- Found Location/Time: {found_report.get('location')} on {found_report.get('date')} at {found_report.get('time')}
- Confidential Details: {conf_details}
- AI Confidential Clues: {ai_clues}
- Brand/Text: {brand}

CLAIMANT LOST REPORT:
- Name: {lost_report.get('item_name')}
- Description: {lost_report.get('description')}

CLAIMANT VERIFICATION Q&A:
{qa_pairs}

Scoring Rubric:
- 75 to 100 -> verdict: "verified" (clear match on private markings/contents/context)
- 45 to 74 -> verdict: "needs_admin_review" (partial match or ambiguous; escalate to campus admin)
- 0 to 44 -> verdict: "rejected" (contradicts private evidence or generic/empty answers)

Return ONLY valid JSON:
{{
  "score": 0-100 integer,
  "verdict": "verified" | "needs_admin_review" | "rejected",
  "evaluation_notes": "short summary without exposing secret details on rejection"
}}
"""
            resp = client.models.generate_content(model=Config.GEMINI_MODEL, contents=prompt)
            parsed = parse_json_response(getattr(resp, "text", "") or "")
            if parsed and isinstance(parsed.get("score"), (int, float)):
                score = int(max(0, min(100, parsed["score"])))
                verdict = parsed.get("verdict")
                if verdict not in {"verified", "needs_admin_review", "rejected"}:
                    verdict = "verified" if score >= 75 else ("needs_admin_review" if score >= 45 else "rejected")
                return {
                    "score": score,
                    "verdict": verdict,
                    "evaluation_notes": parsed.get("evaluation_notes") or "Evaluated by Gemini Ownership Verification Agent.",
                }
        except Exception as exc:
            print(f"[FindIt AI] Gemini verification evaluation fallback triggered: {exc}")

    # Deterministic fallback evaluator
    combined_answers = " ".join(answer_map.values()).lower()
    if len(combined_answers.strip()) < 6:
        return {
            "score": 15,
            "verdict": "rejected",
            "evaluation_notes": "Submitted answers were too brief to verify ownership.",
        }

    ground_truth_text = " ".join([
        conf_details,
        " ".join(ai_clues),
        brand,
        found_report.get("item_name", ""),
        found_report.get("location", ""),
    ]).lower()

    stopwords = {"the", "and", "with", "for", "from", "inside", "near", "has", "have", "there", "was", "are", "is", "on", "in", "at", "a", "an", "of", "to"}
    gt_tokens = {w for w in re.findall(r"[a-z0-9]+", ground_truth_text) if len(w) > 2 and w not in stopwords}
    ans_tokens = {w for w in re.findall(r"[a-z0-9]+", combined_answers) if len(w) > 2 and w not in stopwords}

    # Give higher weight to matching confidential clue tokens specifically
    conf_tokens = {w for w in re.findall(r"[a-z0-9]+", f"{conf_details} {' '.join(ai_clues)}".lower()) if len(w) > 2 and w not in stopwords}
    conf_hits = len(conf_tokens & ans_tokens)
    general_hits = len(gt_tokens & ans_tokens)

    if conf_tokens:
        conf_ratio = conf_hits / max(1, min(len(conf_tokens), 4))
        score = round(min(100, conf_ratio * 75 + min(25, general_hits * 7)))
    else:
        # No confidential details stored on found item: route moderately strong answers to admin review
        score = min(70, 35 + general_hits * 10)

    if score >= 75:
        verdict = "verified"
        notes = "Claimant accurately described private identifying characteristics."
    elif score >= 45:
        verdict = "needs_admin_review"
        notes = "Partial overlap with private characteristics; flagged for Campus Admin review."
    else:
        verdict = "rejected"
        notes = "Answers did not sufficiently match the item's identifying characteristics."

    return {
        "score": score,
        "verdict": verdict,
        "evaluation_notes": notes,
    }
