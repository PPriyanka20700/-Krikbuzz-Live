from flask import Blueprint, jsonify, request

from models import Match, Ball

matches_bp = Blueprint("matches", __name__)


def match_to_dict(match):
    return {
        "id": match.id,
        "team1": match.team1,
        "team2": match.team2,
        "runs": match.runs,
        "wickets": match.wickets,
        "legal_balls": match.legal_balls,
        "status": match.status,
        "created_at": (
            match.created_at.isoformat()
            if match.created_at else None
        )
    }


# Get all matches
@matches_bp.route("/", methods=["GET"])
def get_matches():

    matches = (
        Match.query
        .order_by(Match.created_at.desc())
        .all()
    )

    return jsonify({
        "matches": [
            match_to_dict(match)
            for match in matches
        ]
    }), 200


# Get the newest active match
@matches_bp.route("/active", methods=["GET"])
def get_active_match():

    match = (
        Match.query
        .filter_by(status="live")
        .order_by(Match.created_at.desc())
        .first()
    )

    if not match:
        match = (
            Match.query
            .order_by(Match.created_at.desc())
            .first()
        )

    if not match:
        return jsonify({
            "message": "No matches available"
        }), 404

    return jsonify({
        "match": match_to_dict(match)
    }), 200


# Get individual match
@matches_bp.route("/<string:match_id>", methods=["GET"])
def get_match(match_id):

    match = Match.query.get(match_id)

    if not match:
        return jsonify({
            "message": "Match not found"
        }), 404

    return jsonify(match_to_dict(match)), 200


# Get ball-by-ball commentary
@matches_bp.route("/<string:match_id>/balls", methods=["GET"])
def get_balls(match_id):

    match = Match.query.get(match_id)

    if not match:
        return jsonify({
            "message": "Match not found"
        }), 404

    try:
        since = int(request.args.get("since", 0))

        if since < 0:
            raise ValueError

    except ValueError:
        return jsonify({
            "message": "since must be a non-negative integer"
        }), 400

    balls = (
        Ball.query
        .filter(
            Ball.match_id == match_id,
            Ball.seq > since
        )
        .order_by(Ball.seq.asc())
        .all()
    )

    result = []

    for ball in balls:

        result.append({
            "seq": ball.seq,
            "innings": ball.innings,
            "over_number": ball.over_number,
            "ball_number": ball.ball_number,
            "batsman": ball.batsman,
            "bowler": ball.bowler,
            "runs": ball.runs,
            "extras": ball.extras,
            "is_wicket": ball.is_wicket,
            "is_legal": ball.is_legal,
            "commentary": ball.commentary
        })

    return jsonify({
        "match_id": match_id,
        "balls": result
    }), 200