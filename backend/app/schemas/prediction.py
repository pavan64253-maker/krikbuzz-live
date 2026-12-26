
from pydantic import BaseModel, Field
from typing import Literal


class PredictionRequest(BaseModel):

    innings: int = Field(ge=1)
    over: int = Field(ge=1)

    bucket: Literal[
        "0-5",
        "6-10",
        "11+"
    ]


class PredictionResponse(BaseModel):

    message: str
    prediction_id: int
    innings: int
    over: int

    bucket: Literal[
        "0-5",
        "6-10",
        "11+"
    ]
