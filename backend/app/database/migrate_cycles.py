"""Safe, repeatable PostgreSQL migration to add cycle_number support.

Adds cycle_number (defaulting existing records to 1) to `innings` and
`predictions`, and replaces the old unique constraints with cycle-aware
unique constraints without dropping tables or deleting existing data.

Usage:
    cd backend
    python -m app.database.migrate_cycles
"""

from sqlalchemy import inspect, text

from app.database.connection import engine


def _column_names(inspector, table_name: str) -> set[str]:
    return {col["name"] for col in inspector.get_columns(table_name)}


def _unique_constraints(inspector, table_name: str) -> list[dict]:
    return inspector.get_unique_constraints(table_name)


def _find_constraint_by_columns(
    constraints: list[dict], target_columns: list[str]
) -> str | None:
    for constraint in constraints:
        if constraint.get("column_names") == target_columns:
            return constraint.get("name")
    return None


def _row_counts(conn) -> dict[str, int]:
    tables = [
        "users",
        "matches",
        "innings",
        "balls",
        "predictions",
        "chat_messages",
        "ai_commentary",
    ]
    counts = {}
    for table in tables:
        counts[table] = conn.execute(
            text(f"SELECT COUNT(*) FROM {table}")
        ).scalar_one()
    return counts


def migrate_cycles() -> None:
    if engine.dialect.name != "postgresql":
        raise RuntimeError(
            f"Expected PostgreSQL database, got '{engine.dialect.name}'."
        )

    with engine.begin() as conn:
        inspector = inspect(conn)
        existing_tables = set(inspector.get_table_names())

        if "innings" not in existing_tables or "predictions" not in existing_tables:
            print(
                "Required tables (innings, predictions) do not exist yet. "
                "Run `python -m app.database.init_db` first."
            )
            return

        before_counts = _row_counts(conn)
        print("Row counts before migration:", before_counts)

        # --- INNINGS TABLE ---
        innings_cols = _column_names(inspector, "innings")
        if "cycle_number" not in innings_cols:
            print("Adding cycle_number column to innings...")
            conn.execute(
                text(
                    "ALTER TABLE innings "
                    "ADD COLUMN cycle_number INTEGER NOT NULL DEFAULT 1"
                )
            )
        else:
            print("innings.cycle_number already exists.")

        conn.execute(
            text(
                "UPDATE innings SET cycle_number = 1 "
                "WHERE cycle_number IS NULL"
            )
        )

        # Refresh inspector after DDL
        inspector = inspect(conn)
        innings_uqs = _unique_constraints(inspector, "innings")

        old_innings_uq = _find_constraint_by_columns(
            innings_uqs, ["match_id", "innings_number"]
        )
        if old_innings_uq:
            print(f"Dropping old innings unique constraint: {old_innings_uq}")
            conn.execute(
                text(
                    f'ALTER TABLE innings DROP CONSTRAINT "{old_innings_uq}"'
                )
            )
        else:
            print("Old innings unique constraint already removed.")

        new_innings_uq = _find_constraint_by_columns(
            innings_uqs, ["match_id", "cycle_number", "innings_number"]
        )
        if not new_innings_uq:
            print(
                "Adding cycle-aware unique constraint "
                "uq_innings_match_cycle_number on innings..."
            )
            conn.execute(
                text(
                    "ALTER TABLE innings "
                    "ADD CONSTRAINT uq_innings_match_cycle_number "
                    "UNIQUE (match_id, cycle_number, innings_number)"
                )
            )
        else:
            print(
                f"Innings cycle-aware unique constraint already exists: {new_innings_uq}"
            )

        # --- PREDICTIONS TABLE ---
        prediction_cols = _column_names(inspector, "predictions")
        if "cycle_number" not in prediction_cols:
            print("Adding cycle_number column to predictions...")
            conn.execute(
                text(
                    "ALTER TABLE predictions "
                    "ADD COLUMN cycle_number INTEGER NOT NULL DEFAULT 1"
                )
            )
        else:
            print("predictions.cycle_number already exists.")

        conn.execute(
            text(
                "UPDATE predictions SET cycle_number = 1 "
                "WHERE cycle_number IS NULL"
            )
        )

        inspector = inspect(conn)
        prediction_uqs = _unique_constraints(inspector, "predictions")

        old_prediction_uq = _find_constraint_by_columns(
            prediction_uqs, ["user_id", "match_id", "innings", "over"]
        )
        if old_prediction_uq:
            print(
                f"Dropping old predictions unique constraint: {old_prediction_uq}"
            )
            conn.execute(
                text(
                    f'ALTER TABLE predictions DROP CONSTRAINT "{old_prediction_uq}"'
                )
            )
        else:
            print("Old predictions unique constraint already removed.")

        new_prediction_uq = _find_constraint_by_columns(
            prediction_uqs,
            ["user_id", "match_id", "cycle_number", "innings", "over"],
        )
        if not new_prediction_uq:
            print(
                "Adding cycle-aware unique constraint "
                "uq_prediction_user_match_cycle_over on predictions..."
            )
            conn.execute(
                text(
                    "ALTER TABLE predictions "
                    "ADD CONSTRAINT uq_prediction_user_match_cycle_over "
                    "UNIQUE (user_id, match_id, cycle_number, innings, over)"
                )
            )
        else:
            print(
                "Predictions cycle-aware unique constraint already exists: "
                f"{new_prediction_uq}"
            )

        after_counts = _row_counts(conn)
        print("Row counts after migration:", after_counts)

        decreased = {
            table: (before_counts[table], after_counts[table])
            for table in before_counts
            if after_counts[table] < before_counts[table]
        }
        if decreased:
            raise RuntimeError(
                f"Migration aborted: rows decreased unexpectedly: {decreased}"
            )

    print("Cycle migration completed safely with all records preserved.")


if __name__ == "__main__":
    migrate_cycles()
