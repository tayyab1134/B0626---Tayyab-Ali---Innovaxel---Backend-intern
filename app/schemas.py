from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class CreateEventRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    total_seats: int = Field(..., gt=0)
    event_date: datetime

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Event name cannot be empty or whitespace only.")
        return stripped

    @field_validator("event_date")
    @classmethod
    def must_be_future(cls, value: datetime) -> datetime:
        now = datetime.now(value.tzinfo) if value.tzinfo else datetime.now()
        if value <= now:
            raise ValueError("Event date must be in the future.")
        return value


class EventResponse(BaseModel):
    id: int
    name: str
    total_seats: int
    event_date: datetime
    available_seats: int
    total_registrations: int


class RegisterUserRequest(BaseModel):
    user_name: str = Field(..., min_length=1, max_length=200)
    event_id: int = Field(..., gt=0)

    @field_validator("user_name")
    @classmethod
    def strip_user_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("User name cannot be empty or whitespace only.")
        return stripped


class RegistrationResponse(BaseModel):
    id: int
    event_id: int
    user_name: str
    registered_at: datetime
    status: Literal["active"]


class CancelRegistrationRequest(BaseModel):
    user_name: str = Field(..., min_length=1, max_length=200)
    event_id: int = Field(..., gt=0)

    @field_validator("user_name")
    @classmethod
    def strip_user_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("User name cannot be empty or whitespace only.")
        return stripped


class CancelRegistrationResponse(BaseModel):
    event_id: int
    user_name: str
    message: str
    available_seats: int
    total_registrations: int


class ErrorResponse(BaseModel):
    detail: str
