from getpass import getpass

from app.core.security import hash_password
from app.database.connection import SessionLocal
from app.models.models import User


def reset_user_password() -> None:
    email = input("Enter user email: ").strip().lower()
    if not email:
        print("Email is required.")
        return

    new_password = getpass("Enter new password: ")
    confirm_password = getpass("Confirm new password: ")

    if len(new_password) < 8:
        print("Password must be at least 8 characters.")
        return

    if new_password != confirm_password:
        print("Passwords do not match.")
        return

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        if not user:
            print("User not found.")
            return

        user.password_hash = hash_password(new_password)
        db.commit()
        print("Password reset successful.")
    finally:
        db.close()


if __name__ == "__main__":
    reset_user_password()
