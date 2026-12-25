import threading
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from flask_socketio import SocketIO, join_room, emit
from flask_jwt_extended import JWTManager

from config import Config
from database import db

from models import User, Match, Ball, Prediction, Chat

from routes.auth import auth_bp
from routes.matches import matches_bp
from routes.predictions import predictions_bp
from routes.chat import chat_bp
from routes.ask import ask_bp
from routes.admin import admin_bp

from services.simulator import start_simulator
from services.live import get_match_lock


ROOT = Path(__file__).resolve().parents[1]

app = Flask(__name__)

app.config.from_object(Config)

CORS(app, resources={
    r"/api/*": {"origins": "*"}
})

db.init_app(app)

JWTManager(app)

socketio = SocketIO(
    app,
    cors_allowed_origins="*",
    async_mode="threading"
)

app.extensions["socketio"] = socketio


# Register routes
app.register_blueprint(auth_bp, url_prefix="/api/auth")
app.register_blueprint(matches_bp, url_prefix="/api/matches")
app.register_blueprint(predictions_bp, url_prefix="/api/matches")
app.register_blueprint(chat_bp, url_prefix="/api/matches")
app.register_blueprint(ask_bp, url_prefix="/api/matches")
app.register_blueprint(admin_bp, url_prefix="/api/admin")


# Frontend
@app.route("/")
def home():
    return send_from_directory(ROOT / "frontend", "index.html")


@app.route("/frontend/<path:filename>")
def frontend_files(filename):
    return send_from_directory(ROOT / "frontend", filename)


# Health check
@app.route("/api/health")
def health():
    return jsonify({
        "status": "ok"
    })


# Show registered routes
@app.route("/api/routes")
def show_routes():

    return jsonify([
        {
            "endpoint": route.rule,
            "methods": sorted(
                route.methods - {"HEAD", "OPTIONS"}
            )
        }
        for route in app.url_map.iter_rules()
    ])


# Socket.IO connection
@socketio.on("connect")
def handle_connect():

    match_id = request.args.get("matchId", "demo")

    try:
        since = int(request.args.get("since", 0))

        if since < 0:
            return False

    except (ValueError, TypeError):
        return False

    with app.app_context():

        with get_match_lock(match_id):

            match = Match.query.filter_by(
                id=match_id
            ).first()

            if not match:
                return False

            join_room(match_id)

            missed = (
                Ball.query.filter(
                    Ball.match_id == match_id,
                    Ball.seq > since
                )
                .order_by(Ball.seq.asc())
                .all()
            )

            for ball in missed:

                emit(
                    "ball",
                    {
                        "type": "ball",
                        "seq": ball.seq,
                        "match_id": ball.match_id,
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
                    },
                    to=request.sid
                )

            print(
                f"Socket connected: {match_id}; "
                f"replayed {len(missed)} balls"
            )

    return True


@socketio.on("disconnect")
def handle_disconnect():
    print("Socket disconnected")


# Chat room
@socketio.on("join_chat")
def join_chat(data):

    match_id = (data or {}).get("matchId", "demo")

    join_room(f"chat:{match_id}")


# Start simulators for existing live matches
def resume_live_matches():

    with app.app_context():

        live_matches = Match.query.filter_by(
            status="live"
        ).all()

        for match in live_matches:

            match_id = match.id

            thread = threading.Thread(
                target=start_simulator,
                args=(app, socketio, match_id),
                daemon=True
            )

            thread.start()

            print(
                f"Resumed simulator for match: {match_id}"
            )


if __name__ == "__main__":

    with app.app_context():

        db.create_all()

        # Create the initial demo match only if no match exists.
        if not Match.query.filter_by(id="demo").first():

            demo_match = Match(
                id="demo",
                team1="India",
                team2="Australia",
                runs=0,
                wickets=0,
                legal_balls=0,
                status="live"
            )

            db.session.add(demo_match)
            db.session.commit()

    # Resume existing live matches.
    resume_live_matches()

    print("Krikbuzz Live: http://127.0.0.1:5000")

    socketio.run(
        app,
        host="127.0.0.1",
        port=5000,
        debug=False,
        use_reloader=False
    )