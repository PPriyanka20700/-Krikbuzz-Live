from database import db


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    role = db.Column(db.Enum("fan", "admin"), default="fan", nullable=False)


class Match(db.Model):
    __tablename__ = "matches"

    id = db.Column(db.String(50), primary_key=True)
    team1 = db.Column(db.String(100))
    team2 = db.Column(db.String(100))
    runs = db.Column(db.Integer, default=0)
    wickets = db.Column(db.Integer, default=0)
    legal_balls = db.Column(db.Integer, default=0)
    status = db.Column(db.String(30), default="live")

    created_at = db.Column(
        db.DateTime,
        server_default=db.func.current_timestamp(),
        nullable=False
    )


class Ball(db.Model):
    __tablename__ = "balls"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    match_id = db.Column(db.String(50), db.ForeignKey("matches.id"), nullable=False)
    seq = db.Column(db.Integer, nullable=False)
    innings = db.Column(db.Integer, nullable=False)
    over_number = db.Column(db.Integer, nullable=False)
    ball_number = db.Column(db.Integer, nullable=False)
    batsman = db.Column(db.String(100))
    bowler = db.Column(db.String(100))
    runs = db.Column(db.Integer, default=0)
    extras = db.Column(db.Integer, default=0)
    is_wicket = db.Column(db.Boolean, default=False)
    is_legal = db.Column(db.Boolean, default=True)
    commentary = db.Column(db.Text)

    __table_args__ = (
        db.UniqueConstraint("match_id", "seq", name="uq_ball_match_seq"),
    )


class Prediction(db.Model):
    __tablename__ = "predictions"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    match_id = db.Column(db.String(50), db.ForeignKey("matches.id"), nullable=False)
    innings = db.Column(db.Integer, nullable=False)
    over_number = db.Column(db.Integer, nullable=False)
    bucket = db.Column(db.String(10), nullable=False)
    points = db.Column(db.Integer, default=0)

    __table_args__ = (
        db.UniqueConstraint(
            "user_id", "match_id", "innings", "over_number",
            name="uq_prediction_user_match_over"
        ),
    )


class Chat(db.Model):
    __tablename__ = "chats"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    match_id = db.Column(db.String(50), db.ForeignKey("matches.id"), nullable=False)
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, server_default=db.func.current_timestamp())