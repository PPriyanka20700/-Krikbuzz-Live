import random
import time

from database import db
from models import Match, Ball, Prediction

from services.live import (
    get_match_lock,
    open_prediction_window,
    close_prediction_window
)

PREDICTION_WINDOW = 15
BALL_INTERVAL = 3

VALID_BUCKETS = ["0-5", "6-10", "11+"]


def get_runs_bucket(total_runs):
    if total_runs <= 5:
        return "0-5"
    if total_runs <= 10:
        return "6-10"
    return "11+"


def calculate_prediction_points(predicted, actual):
    if predicted == actual:
        return 10

    return 3 if abs(
        VALID_BUCKETS.index(predicted) -
        VALID_BUCKETS.index(actual)
    ) == 1 else 0


def score_completed_over(match_id, innings, over_number):

    balls = Ball.query.filter_by(
        match_id=match_id,
        innings=innings,
        over_number=over_number
    ).all()

    total_runs = sum(
        (b.runs or 0) + (b.extras or 0)
        for b in balls
    )

    actual = get_runs_bucket(total_runs)

    predictions = Prediction.query.filter_by(
        match_id=match_id,
        innings=innings,
        over_number=over_number
    ).all()

    for prediction in predictions:
        prediction.points = calculate_prediction_points(
            prediction.bucket,
            actual
        )

    print(
        f"{match_id} | Over {over_number} scored: "
        f"{total_runs} runs | Bucket={actual}"
    )


def wait_for_prediction_window(app, match_id):

    with app.app_context():

        should_open = False
        over = None

        with get_match_lock(match_id):

            match = Match.query.filter_by(id=match_id).first()

            if not match or match.status != "live" or match.wickets >= 10:
                close_prediction_window(match_id)
                return

            if match.legal_balls % 6 != 0:
                return

            over = match.legal_balls // 6

            open_prediction_window(
                match_id,
                over,
                PREDICTION_WINDOW
            )

            should_open = True

            print(
                f"{match_id} | Prediction window OPEN "
                f"for over {over}"
            )

        if should_open:

            for remaining in range(PREDICTION_WINDOW, 0, -1):
                print(
                    f"{match_id} | Prediction closes "
                    f"in {remaining} seconds"
                )
                time.sleep(1)

            close_prediction_window(match_id)

            print(
                f"{match_id} | Prediction window CLOSED "
                f"for over {over}"
            )


def simulate_ball(app, socketio, match_id="demo"):

    with app.app_context():

        try:

            with get_match_lock(match_id):

                match = Match.query.filter_by(
                    id=match_id
                ).first()

                if not match:
                    print(f"Match {match_id} not found")
                    return

                if match.status != "live":
                    close_prediction_window(match_id)
                    return

                if match.wickets >= 10:
                    match.status = "completed"
                    db.session.commit()
                    close_prediction_window(match_id)
                    return

                runs = random.choice([0, 1, 1, 2, 3, 4, 6])

                wicket = random.random() < 0.05

                last = Ball.query.filter_by(
                    match_id=match_id
                ).order_by(Ball.seq.desc()).first()

                seq = last.seq + 1 if last else 1

                over_number = match.legal_balls // 6

                ball_number = match.legal_balls % 6 + 1

                commentary = (
                    f"Wicket! Delivery {seq}."
                    if wicket
                    else f"{runs} run(s) from delivery {seq}."
                )

                ball = Ball(
                    match_id=match_id,
                    seq=seq,
                    innings=1,
                    over_number=over_number,
                    ball_number=ball_number,
                    batsman="Demo Batsman",
                    bowler="Demo Bowler",
                    runs=runs,
                    extras=0,
                    is_wicket=wicket,
                    is_legal=True,
                    commentary=commentary
                )

                match.runs += runs
                match.legal_balls += 1

                if wicket:
                    match.wickets += 1

                if match.wickets >= 10:
                    match.status = "completed"
                    close_prediction_window(match_id)

                db.session.add(ball)

                db.session.flush()

                if ball_number == 6:
                    score_completed_over(
                        match_id,
                        1,
                        over_number
                    )

                db.session.commit()

                payload = {
                    "type": "ball",
                    "seq": seq,
                    "match_id": match_id,
                    "innings": 1,
                    "over_number": over_number,
                    "ball_number": ball_number,
                    "batsman": "Demo Batsman",
                    "bowler": "Demo Bowler",
                    "runs": runs,
                    "extras": 0,
                    "is_wicket": wicket,
                    "is_legal": True,
                    "commentary": commentary
                }

                socketio.emit(
                    "ball",
                    payload,
                    to=match_id
                )

                print(
                    f"{match_id} | Seq {seq} | "
                    f"{match.runs}/{match.wickets} | "
                    f"{match.legal_balls // 6}."
                    f"{match.legal_balls % 6}"
                )

        except Exception as exc:

            db.session.rollback()

            print(
                f"Simulator error for {match_id}:",
                exc
            )

        finally:

            db.session.remove()


def start_simulator(app, socketio, match_id="demo"):

    print(f"Krikbuzz simulator started for {match_id}")

    while True:

        with app.app_context():

            match = Match.query.filter_by(
                id=match_id
            ).first()

            if not match or match.status != "live":
                close_prediction_window(match_id)
                print(f"Simulator stopped for {match_id}")
                break

        wait_for_prediction_window(app, match_id)

        simulate_ball(app, socketio, match_id)

        time.sleep(BALL_INTERVAL)