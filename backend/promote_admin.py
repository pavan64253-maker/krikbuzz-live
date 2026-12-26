"""Promote an existing user to admin role.

Usage:
    python promote_admin.py user@example.com
"""

import sys

from app.database.connection import SessionLocal
from app.models.models import User


def promote_user(email: str) -> None:
    cleaned = email.strip().lower()
    if not cleaned:
        print("Email is required.")
        return

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == cleaned).first()
        if not user:
            print(f"User not found: {cleaned}")
            return

        user.role = "admin"
        db.commit()
        print(f"Success: {user.name} ({user.email}) is now role='admin'.")
    finally:
        db.close()


if __name__ == "__main__":
    target_email = sys.argv[1] if len(sys.argv) > 1 else input("Enter user email: ")
    promote_user(target_email)
