from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from database import db
from models import Prediction, Match, User

from services.live import (
    get_match_lock,
    get_prediction_window
)

predictions_bp = Blueprint('predictions', __name__)

VALID_BUCKETS = ['0-5', '6-10', '11+']


# --------------------------------
# GET PREDICTION WINDOW
# --------------------------------

@predictions_bp.route(
    '/<string:match_id>/prediction-window',
    methods=['GET']
)
def prediction_window(match_id):

    match = Match.query.filter_by(id=match_id).first()

    if not match:
        return jsonify({
            "message": "Match not found"
        }), 404

    window = get_prediction_window(match_id)

    if not window or not window["open"]:

        return jsonify({
            "open": False,
            "over": None
        }), 200

    return jsonify({
        "open": True,
        "over": window["over"]
    }), 200


# --------------------------------
# SUBMIT PREDICTION
# --------------------------------

@predictions_bp.route(
    '/<string:match_id>/predictions',
    methods=['POST']
)
@jwt_required()
def submit_prediction(match_id):

    data = request.get_json(silent=True) or {}

    innings = data.get('innings')
    over = data.get('over')
    bucket = data.get('bucket')

    if (
        not isinstance(innings, int)
        or isinstance(innings, bool)
        or not isinstance(over, int)
        or isinstance(over, bool)
        or over < 0
    ):
        return jsonify({
            "message": "Valid innings and over are required"
        }), 400

    if bucket not in VALID_BUCKETS:

        return jsonify({
            "message": "Invalid prediction bucket"
        }), 400

    if innings != 1:

        return jsonify({
            "message": "Only first innings is supported"
        }), 400

    user_id = int(get_jwt_identity())

    with get_match_lock(match_id):

        match = Match.query.filter_by(id=match_id).first()

        if not match or match.status != "live":

            return jsonify({
                "message": "Match is not live"
            }), 404

        window = get_prediction_window(match_id)

        if not window or not window["open"]:

            return jsonify({
                "message": "Prediction window is closed",
                "current_legal_balls": match.legal_balls
            }), 409

        if over != window["over"]:

            return jsonify({
                "message": "Incorrect prediction over",
                "open_over": window["over"]
            }), 400

        existing = Prediction.query.filter_by(
            user_id=user_id,
            match_id=match_id,
            innings=innings,
            over_number=over
        ).first()

        if existing:

            return jsonify({
                "message": "You already predicted this over"
            }), 409

        prediction = Prediction(
            user_id=user_id,
            match_id=match_id,
            innings=innings,
            over_number=over,
            bucket=bucket,
            points=0
        )

        try:
            db.session.add(prediction)
            db.session.commit()

        except Exception:
            db.session.rollback()

            return jsonify({
                "message": "Could not save prediction"
            }), 500

        return jsonify({
            "message": "Prediction submitted successfully",
            "prediction": {
                "innings": innings,
                "over": over,
                "bucket": bucket
            }
        }), 201


# --------------------------------
# GET LEADERBOARD
# --------------------------------

@predictions_bp.route(
    '/<string:match_id>/leaderboard',
    methods=['GET']
)
def leaderboard(match_id):

    match = Match.query.filter_by(id=match_id).first()

    if not match:

        return jsonify({
            "message": "Match not found"
        }), 404

    results = (
        db.session.query(
            Prediction.user_id,
            db.func.sum(
                Prediction.points
            ).label('total_points')
        )
        .filter(
            Prediction.match_id == match_id
        )
        .group_by(
            Prediction.user_id
        )
        .order_by(
            db.desc('total_points')
        )
        .all()
    )

    leaderboard_data = []

    for row in results:

        user = db.session.get(
            User,
            row.user_id
        )

        leaderboard_data.append({
            "name": user.name if user else "Unknown",
            "points": row.total_points or 0
        })

    return jsonify({
        "leaderboard": leaderboard_data
    }), 200