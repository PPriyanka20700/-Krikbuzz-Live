from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from database import db
from models import Chat, Match, User
from services.ai_service import moderate_message
from services.live import get_match_lock

chat_bp = Blueprint("chat", __name__)

@chat_bp.route("/<string:match_id>/chat", methods=["GET", "POST"])
@jwt_required()
def match_chat(match_id):
    user_id = int(get_jwt_identity())
    match = Match.query.filter_by(id=match_id).first()
    if not match:
        return jsonify({"message": "Match not found"}), 404
    if request.method == "GET":
        rows = (db.session.query(Chat, User.name).join(User, User.id == Chat.user_id)
                .filter(Chat.match_id == match_id).order_by(Chat.id.asc()).all())
        return jsonify({"messages": [{"id": c.id, "name": name, "text": c.message,
                                      "created_at": c.created_at.isoformat() if c.created_at else None}
                         for c, name in reversed(rows)]})
    data = request.get_json(silent=True) or {}
    message = str(data.get("text", "")).strip()
    allowed, reason = moderate_message(message)
    if not allowed:
        return jsonify({"message": reason}), 422
    # Enforce five messages in a rolling ten-second window.
    recent = Chat.query.filter(Chat.user_id == user_id, Chat.match_id == match_id,
                               Chat.created_at >= db.func.now() - db.text("INTERVAL 10 SECOND")).count()
    if recent >= 5:
        return jsonify({"message": "Chat limit reached. Please wait a few seconds."}), 429
    row = Chat(user_id=user_id, match_id=match_id, message=message)
    db.session.add(row)
    db.session.commit()
    user = db.session.get(User, user_id)
    payload = {"id": row.id, "name": user.name, "text": row.message,
               "created_at": row.created_at.isoformat() if row.created_at else None}
    current_app.extensions["socketio"].emit("chat_message", payload, to=f"chat:{match_id}")
    return jsonify({"message": "Message sent", "chat": payload}), 201
