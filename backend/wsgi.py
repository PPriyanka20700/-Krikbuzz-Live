from app import app, socketio, resume_live_matches
from database import db
from models import Match

with app.app_context():

    db.create_all()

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

resume_live_matches()