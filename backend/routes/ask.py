from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from services.ai_service import ask_match

ask_bp = Blueprint("ask", __name__)

@ask_bp.route("/<string:match_id>/ask", methods=["POST"])
@jwt_required()
def ask_about_match(match_id):
    data = request.get_json(silent=True) or {}
    answer = ask_match(match_id, data.get("question", ""))
    if answer is None:
        return jsonify({"message": "Match not found"}), 404
    return jsonify({"answer": answer}), 200
