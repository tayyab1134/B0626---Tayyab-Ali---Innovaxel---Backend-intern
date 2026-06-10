from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.database import init_db
from app.schemas import (
    CancelRegistrationRequest,
    CancelRegistrationResponse,
    CreateEventRequest,
    ErrorResponse,
    EventResponse,
    RegisterUserRequest,
    RegistrationResponse,
)
from app.service import EventRegistrationError, cancel_registration, create_event, list_events, register_user


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Event Registration System API",
    description="Create events, register users, view availability, and cancel registrations.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.exception_handler(EventRegistrationError)
async def handle_domain_error(_: Request, exc: EventRegistrationError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


@app.exception_handler(RequestValidationError)
async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    messages: list[str] = []
    for error in exc.errors():
        location = ".".join(str(part) for part in error.get("loc", []) if part != "body")
        message = error.get("msg", "Invalid input.")
        if location:
            messages.append(f"{location}: {message}")
        else:
            messages.append(message)
    return JSONResponse(status_code=422, content={"detail": "; ".join(messages)})


@app.post(
    "/events",
    response_model=EventResponse,
    responses={409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    summary="Create a new event",
)
def create_event_endpoint(payload: CreateEventRequest) -> EventResponse:
    event = create_event(payload.name, payload.total_seats, payload.event_date)
    return EventResponse(**event)


@app.get(
    "/events",
    response_model=list[EventResponse],
    summary="List all events",
)
def list_events_endpoint(
    upcoming_only: bool = Query(
        False,
        description="When true, return only events with a future date.",
    ),
    sort_by_date: bool = Query(
        True,
        description="When true, sort events by date ascending.",
    ),
) -> list[EventResponse]:
    events = list_events(upcoming_only=upcoming_only, sort_by_date=sort_by_date)
    return [EventResponse(**event) for event in events]


@app.post(
    "/registrations",
    response_model=RegistrationResponse,
    responses={
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
    summary="Register a user for an event",
)
def register_user_endpoint(payload: RegisterUserRequest) -> RegistrationResponse:
    registration = register_user(payload.event_id, payload.user_name)
    return RegistrationResponse(**registration)


@app.post(
    "/registrations/cancel",
    response_model=CancelRegistrationResponse,
    responses={
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
    summary="Cancel an active registration",
)
def cancel_registration_endpoint(payload: CancelRegistrationRequest) -> CancelRegistrationResponse:
    result = cancel_registration(payload.event_id, payload.user_name)
    return CancelRegistrationResponse(**result)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}
