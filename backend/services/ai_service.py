import re
from flask import current_app
from models import Match, Ball

BLOCKED_PATTERNS = [
    r"\b(kill yourself|threaten|doxx|racial slur)\b",
    r"\b(fuck you|motherfucker|bitch)\b",
]

def moderate_message(text):
    cleaned = (text or "").strip()
    if not cleaned:
        return False, "Message cannot be empty."
    if len(cleaned) > 500:
        return False, "Message must be 500 characters or fewer."
    if any(re.search(pattern, cleaned, re.IGNORECASE) for pattern in BLOCKED_PATTERNS):
        return False, "This message was blocked by chat moderation."
    # Optional Gemini moderation; local rules remain the safe fallback.
    key = current_app.config.get("GEMINI_API_KEY")
    if key:
        try:
            import google.generativeai as genai
            genai.configure(api_key=key)
            model = genai.GenerativeModel(current_app.config.get("GEMINI_MODEL", "gemini-1.5-flash"))
            prompt = "Classify this public sports chat message. Reply only ALLOW or BLOCK. Block threats, targeted harassment, hate, sexual content, or personal information. Message: " + cleaned
            verdict = model.generate_content(prompt).text.strip().upper()
            if verdict.startswith("BLOCK"):
                return False, "This message was blocked by chat moderation."
        except Exception:
            pass
    return True, "Allowed"

def build_match_context(match_id):
    match = Match.query.filter_by(id=match_id).first()
    if not match:
        return None
    balls = (Ball.query.filter_by(match_id=match_id)
             .order_by(Ball.seq.desc()).limit(60).all())
    ball_lines = [
        f"seq {b.seq}: over {b.over_number}.{b.ball_number}, runs {b.runs}, extras {b.extras}, wicket {bool(b.is_wicket)}"
        for b in reversed(balls)
    ]
    overs = f"{match.legal_balls // 6}.{match.legal_balls % 6}"
    return (f"Match: {match.team1} vs {match.team2}. Score: {match.runs}/{match.wickets}. "
            f"Overs: {overs}. Status: {match.status}. Recent stored deliveries: " + "; ".join(ball_lines))

def ask_match(match_id, question):
    context = build_match_context(match_id)
    if context is None:
        return None
    question = (question or "").strip()
    if not question:
        return "Please enter a question about this match."
    if len(question) > 500:
        return "Please keep your question under 500 characters."
    key = current_app.config.get("GEMINI_API_KEY")
    if key:
        try:
            import google.generativeai as genai
            genai.configure(api_key=key)
            model = genai.GenerativeModel(current_app.config.get("GEMINI_MODEL", "gemini-1.5-flash"))
            prompt = ("You are Krikbuzz Live match assistant. Answer using ONLY the match data below. "
                      "If the answer is not present, say the stored match data does not contain it. "
                      "Do not invent players, events, statistics, or future outcomes. Keep it concise.\n\n"
                      f"DATA: {context}\nQUESTION: {question}")
            response = model.generate_content(prompt)
            answer = getattr(response, "text", "").strip()
            if answer:
                return answer[:1200]
        except Exception:
            pass
    m = Match.query.filter_by(id=match_id).first()
    if any(word in question.lower() for word in ["score", "runs", "wicket", "overs", "status"]):
        return f"{m.team1}: {m.runs}/{m.wickets} in {m.legal_balls // 6}.{m.legal_balls % 6} overs. Match status: {m.status}."
    return "I can answer from the stored score and recent deliveries. The current stored score is " + f"{m.team1} {m.runs}/{m.wickets} in {m.legal_balls // 6}.{m.legal_balls % 6} overs. The stored data does not contain enough information to answer that specific question."
