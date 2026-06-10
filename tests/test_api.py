"""Basic API integration tests for the Event Registration System."""

from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from fastapi.testclient import TestClient

from app.database import DB_PATH, init_db
from app.main import app


def setup_module() -> None:
    if DB_PATH.exists():
        DB_PATH.unlink()
    init_db()


client = TestClient(app)


def _future_date(days: int = 30) -> str:
    return (datetime.now() + timedelta(days=days)).replace(microsecond=0).isoformat()


def test_create_event_and_register() -> None:
    response = client.post(
        "/events",
        json={"name": "Workshop A", "total_seats": 2, "event_date": _future_date()},
    )
    assert response.status_code == 200
    event = response.json()
    assert event["available_seats"] == 2
    assert event["total_registrations"] == 0

    register = client.post(
        "/registrations",
        json={"user_name": "Alice", "event_id": event["id"]},
    )
    assert register.status_code == 200
    assert register.json()["status"] == "active"

    events = client.get("/events").json()
    assert events[0]["available_seats"] == 1
    assert events[0]["total_registrations"] == 1


def test_duplicate_event_name_rejected() -> None:
    payload = {"name": "Unique Event", "total_seats": 5, "event_date": _future_date(40)}
    assert client.post("/events", json=payload).status_code == 200
    duplicate = client.post("/events", json=payload)
    assert duplicate.status_code == 409
    assert "already exists" in duplicate.json()["detail"]


def test_duplicate_registration_rejected() -> None:
    create = client.post(
        "/events",
        json={"name": "Duplicate Reg Event", "total_seats": 5, "event_date": _future_date(45)},
    )
    event_id = create.json()["id"]
    payload = {"user_name": "Bob", "event_id": event_id}
    assert client.post("/registrations", json=payload).status_code == 200
    again = client.post("/registrations", json=payload)
    assert again.status_code == 409
    assert "already registered" in again.json()["detail"]


def test_event_full_rejected() -> None:
    create = client.post(
        "/events",
        json={"name": "Full Event", "total_seats": 1, "event_date": _future_date(50)},
    )
    event_id = create.json()["id"]
    assert client.post("/registrations", json={"user_name": "User1", "event_id": event_id}).status_code == 200
    full = client.post("/registrations", json={"user_name": "User2", "event_id": event_id})
    assert full.status_code == 409
    assert "full" in full.json()["detail"].lower()


def test_cancel_registration_frees_seat() -> None:
    create = client.post(
        "/events",
        json={"name": "Cancel Event", "total_seats": 1, "event_date": _future_date(55)},
    )
    event_id = create.json()["id"]
    client.post("/registrations", json={"user_name": "Carol", "event_id": event_id})
    cancel = client.post(
        "/registrations/cancel",
        json={"user_name": "Carol", "event_id": event_id},
    )
    assert cancel.status_code == 200
    assert cancel.json()["available_seats"] == 1
    assert cancel.json()["total_registrations"] == 0

    reregister = client.post("/registrations", json={"user_name": "Carol", "event_id": event_id})
    assert reregister.status_code == 200


def test_validation_errors() -> None:
    past = (datetime.now() - timedelta(days=1)).isoformat()
    response = client.post(
        "/events",
        json={"name": "Bad Event", "total_seats": 0, "event_date": past},
    )
    assert response.status_code == 422


def test_concurrent_registrations_respect_capacity() -> None:
    total_seats = 3
    request_count = 12
    create = client.post(
        "/events",
        json={"name": "Concurrent Event", "total_seats": total_seats, "event_date": _future_date(60)},
    )
    assert create.status_code == 200
    event_id = create.json()["id"]

    barrier = Barrier(request_count)

    def register(index: int) -> int:
        barrier.wait()
        response = client.post(
            "/registrations",
            json={"user_name": f"User {index}", "event_id": event_id},
        )
        return response.status_code

    with ThreadPoolExecutor(max_workers=request_count) as executor:
        statuses = list(executor.map(register, range(request_count)))

    assert statuses.count(200) == total_seats
    assert statuses.count(409) == request_count - total_seats

    events = client.get("/events").json()
    event = next(item for item in events if item["id"] == event_id)
    assert event["available_seats"] == 0
    assert event["total_registrations"] == total_seats
