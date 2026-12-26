
from pydantic import BaseModel, EmailStr, Field


# Signup Request
class SignupRequest(BaseModel):
    name: str
    email: EmailStr
    password: str = Field(min_length=8)


# Login Request
class LoginRequest(BaseModel):
    email: EmailStr
    password: str


# User Response
class UserResponse(BaseModel):
    id: int
    name: str
    email: EmailStr
    role: str

    model_config = {"from_attributes": True}


# Authentication Response
class AuthResponse(BaseModel):
    token: str
    user: UserResponse
