
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    text: str = Field(min_length=1, max_length=500)


class ChatResponse(BaseModel):
    message: str
    chat_id: int
