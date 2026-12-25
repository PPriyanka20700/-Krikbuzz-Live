from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from database import db
from models import User, Match
from services.simulator import simulate_ball, start_simulator
from services.live import close_prediction_window
from functools import wraps
from threading import Thread, Lock
from uuid import uuid4


admin_bp = Blueprint("admin", __name__)

simulator_lock = Lock()
running_simulators = set()


def admin_required(fn):
    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):

        user = db.session.get(
            User,
            int(get_jwt_identity())
        )

        if not user or user.role != "admin":
            return jsonify({
                "message": "Admin access required"
            }), 403

        return fn(*args, **kwargs)

    return wrapper


def start_match_worker(app, socketio, match_id):

    with simulator_lock:

        if match_id in running_simulators:
            return

        running_simulators.add(match_id)

    def run():

        try:
            start_simulator(app, socketio, match_id)

        finally:
            with simulator_lock:
                running_simulators.discard(match_id)

    thread = Thread(
        target=run,
        daemon=True
    )

    thread.start()


# Start a new match
@admin_bp.route("/matches", methods=["POST"])
@admin_required
def create_match():

    data = request.get_json(silent=True) or {}

    team1 = str(data.get("team1", "")).strip()
    team2 = str(data.get("team2", "")).strip()

    if not team1 or not team2:
        return jsonify({
            "message": "Both team names are required"
        }), 400

    if len(team1) > 100 or len(team2) > 100:
        return jsonify({
            "message": "Team names cannot exceed 100 characters"
        }), 400

    if team1.casefold() == team2.casefold():
        return jsonify({
            "message": "Please enter two different teams"
        }), 400

    app = current_app._get_current_object()
    socketio = app.extensions["socketio"]

    try:

        # Stop previous live matches.
        previous_matches = Match.query.filter_by(
            status="live"
        ).all()

        for old_match in previous_matches:
            old_match.status = "abandoned"
            close_prediction_window(old_match.id)

        # Generate unique match ID.
        match_id = uuid4().hex

        new_match = Match(
            id=match_id,
            team1=team1,
            team2=team2,
            runs=0,
            wickets=0,
            legal_balls=0,
            status="live"
        )

        db.session.add(new_match)
        db.session.commit()

        # Start simulator for this match.
        start_match_worker(
            app,
            socketio,
            match_id
        )

        return jsonify({
            "message": "New match created successfully",
            "match": {
                "id": match_id,
                "team1": team1,
                "team2": team2,
                "runs": 0,
                "wickets": 0,
                "legal_balls": 0,
                "status": "live"
            }
        }), 201

    except Exception as exc:

        db.session.rollback()

        print("Create match error:", exc)

        return jsonify({
            "message": "Unable to create match"
        }), 500


# Manually simulate one ball
@admin_bp.route(
    "/matches/<string:match_id>/simulate",
    methods=["POST"]
)
@admin_required
def admin_simulate(match_id):

    match = Match.query.filter_by(
        id=match_id
    ).first()

    if not match:
        return jsonify({
            "message": "Match not found"
        }), 404

    if match.status != "live":
        return jsonify({
            "message": "Match is not live"
        }), 400

    simulate_ball(
        current_app._get_current_object(),
        current_app.extensions["socketio"],
        match_id
    )

    return jsonify({
        "message": "Simulation step completed"
    }), 200


# Change user role
@admin_bp.route(
    "/users/<int:user_id>/role",
    methods=["PATCH"]
)
@admin_required
def change_role(user_id):

    data = request.get_json(silent=True) or {}

    role = data.get("role")

    if role not in ["fan", "admin"]:
        return jsonify({
            "message": "Role must be fan or admin"
        }), 400

    user = db.session.get(User, user_id)

    if not user:
        return jsonify({
            "message": "User not found"
        }), 404

    user.role = role
    db.session.commit()

    return jsonify({
        "message": "Role updated",
        "user_id": user.id,
        "role": user.role
    })