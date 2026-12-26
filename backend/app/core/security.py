
import os
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from jose import jwt, JWTError
from passlib.context import CryptContext

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440")
)

password_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto"
)


# Password Hashing
def hash_password(password: str):
    return password_context.hash(password)


# Password Verification
def verify_password(plain_password: str, hashed_password: str):
    return password_context.verify(
        plain_password,
        hashed_password
    )


# JWT Token Generation
def create_access_token(data: dict):
    if not SECRET_KEY:
        raise RuntimeError("SECRET_KEY environment variable is not configured.")
    to_encode = data.copy()

    expire = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    to_encode.update({"exp": expire})

    token = jwt.encode(
        to_encode,
        SECRET_KEY,
        algorithm=ALGORITHM
    )

    return token


# JWT Token Verification
def decode_access_token(token: str):
    if not SECRET_KEY:
        return None
    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )
        return payload

    except JWTError:
        return None
