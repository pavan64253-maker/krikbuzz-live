from app.models.models import Ball, Innings, Prediction


BUCKETS = ["0-5", "6-10", "11+"]


def get_run_bucket(total_runs: int) -> str:
    if total_runs <= 5:
        return "0-5"
    if total_runs <= 10:
        return "6-10"
    return "11+"


def calculate_points(predicted_bucket: str, actual_bucket: str) -> int:
    if predicted_bucket not in BUCKETS or actual_bucket not in BUCKETS:
        return 0

    predicted_index = BUCKETS.index(predicted_bucket)
    actual_index = BUCKETS.index(actual_bucket)

    if predicted_index == actual_index:
        return 10
    if abs(predicted_index - actual_index) == 1:
        return 3
    return 0


def score_predictions(
    db,
    match_id: str,
    cycle_number: int,
    innings_number: int,
    over_number: int,
) -> int:
    """Score predictions for a completed over (or ended innings) in a specific cycle.

    Returns the number of predictions updated.
    """
    innings = (
        db.query(Innings)
        .filter(
            Innings.match_id == match_id,
            Innings.cycle_number == cycle_number,
            Innings.innings_number == innings_number,
        )
        .first()
    )

    if not innings:
        return 0

    balls = (
        db.query(Ball)
        .filter(
            Ball.match_id == match_id,
            Ball.innings_id == innings.id,
            Ball.over_number == over_number,
        )
        .order_by(Ball.seq.asc())
        .all()
    )

    if not balls:
        return 0

    # Score only after six legal deliveries, or when the innings has ended.
    legal_deliveries = sum(1 for ball in balls if ball.is_legal)
    innings_ended = innings.wickets >= 10 or innings.legal_balls >= 120

    if legal_deliveries < 6 and not innings_ended:
        return 0

    total_runs = sum(ball.runs + ball.extras for ball in balls)
    actual_bucket = get_run_bucket(total_runs)

    predictions = (
        db.query(Prediction)
        .filter(
            Prediction.match_id == match_id,
            Prediction.cycle_number == cycle_number,
            Prediction.innings == innings_number,
            Prediction.over == over_number,
        )
        .all()
    )

    updated = 0
    for prediction in predictions:
        # Avoid changing already scored predictions
        if prediction.points != 0:
            continue

        new_points = calculate_points(prediction.bucket, actual_bucket)
        if new_points != prediction.points:
            prediction.points = new_points
            updated += 1

    db.commit()

    print(
        f"Predictions scored: Cycle {cycle_number}, "
        f"Innings {innings_number}, Over {over_number}, "
        f"Runs {total_runs}, Bucket {actual_bucket}, Updated {updated}"
    )
    return updated
