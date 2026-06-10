from datetime import datetime

from app.database import load_data, save_data, utc_now_iso, locked_data


class EventRegistrationError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


def _parse_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value)


def _event_row_to_dict(row: dict, active_count: int) -> dict:
    total_seats = row["total_seats"]
    return {
        "id": row["id"],
        "name": row["name"],
        "total_seats": total_seats,
        "event_date": _parse_datetime(row["event_date"]),
        "available_seats": max(total_seats - active_count, 0),
        "total_registrations": active_count,
    }


def create_event(name: str, total_seats: int, event_date: datetime) -> dict:
    event_date_iso = event_date.isoformat()
    with locked_data() as data:
        # uniqueness (case-insensitive)
        for ev in data["events"]:
            if ev["name"].lower() == name.lower():
                raise EventRegistrationError(
                    f"An event with the name '{name}' already exists.", status_code=409
                )

        event_id = data["next_event_id"]
        data["next_event_id"] += 1
        event = {"id": event_id, "name": name, "total_seats": total_seats, "event_date": event_date_iso}
        data["events"].append(event)

    return _event_row_to_dict(event, active_count=0)


def list_events(
    *,
    upcoming_only: bool = False,
    sort_by_date: bool = True,
) -> list[dict]:
    data = load_data()
    now_iso = datetime.now().isoformat()

    events = []
    for ev in data["events"]:
        if upcoming_only and ev["event_date"] <= now_iso:
            continue
        active_count = sum(1 for r in data["registrations"] if r["event_id"] == ev["id"] and r["status"] == "active")
        events.append(_event_row_to_dict(ev, active_count))

    if sort_by_date:
        events.sort(key=lambda e: e["event_date"])
    else:
        events.sort(key=lambda e: e["id"])

    return events


def get_event(event_id: int) -> dict:
    data = load_data()
    ev = next((e for e in data["events"] if e["id"] == event_id), None)
    if ev is None:
        raise EventRegistrationError(f"Event with ID {event_id} was not found.", status_code=404)
    active_count = sum(1 for r in data["registrations"] if r["event_id"] == event_id and r["status"] == "active")
    return _event_row_to_dict(ev, active_count)


def register_user(event_id: int, user_name: str) -> dict:
    """
    Register a user using an immediate transaction to prevent overbooking
    when concurrent requests arrive for the last available seats.
    """
    registered_at = utc_now_iso()

    # Use file-backed JSON storage with locking inside load/save
    with locked_data() as data:
        event = next((e for e in data["events"] if e["id"] == event_id), None)
        if event is None:
            raise EventRegistrationError(f"Event with ID {event_id} was not found.", status_code=404)

        # find most recent registration for this user/event (case-insensitive)
        matches = [r for r in data["registrations"] if r["event_id"] == event_id and r["user_name"].lower() == user_name.lower()]
        existing = max(matches, key=lambda r: r["id"]) if matches else None

        if existing and existing["status"] == "active":
            raise EventRegistrationError(
                f"User '{user_name}' is already registered for event '{event['name']}'.",
                status_code=409,
            )

        active_count = sum(1 for r in data["registrations"] if r["event_id"] == event_id and r["status"] == "active")

        if active_count >= event["total_seats"]:
            raise EventRegistrationError(f"Event '{event['name']}' is full. No seats available.", status_code=409)

        if existing and existing["status"] == "cancelled":
            existing["status"] = "active"
            existing["registered_at"] = registered_at
            existing["cancelled_at"] = None
            registration_id = existing["id"]
        else:
            registration_id = data["next_registration_id"]
            data["next_registration_id"] += 1
            registration = {
                "id": registration_id,
                "event_id": event_id,
                "user_name": user_name,
                "registered_at": registered_at,
                "status": "active",
                "cancelled_at": None,
            }
            data["registrations"].append(registration)

        row = next(r for r in data["registrations"] if r["id"] == registration_id)

    return {
        "id": row["id"],
        "event_id": row["event_id"],
        "user_name": row["user_name"],
        "registered_at": _parse_datetime(row["registered_at"]),
        "status": row["status"],
    }


def cancel_registration(event_id: int, user_name: str) -> dict:
    with locked_data() as data:
        event = next((e for e in data["events"] if e["id"] == event_id), None)
        if event is None:
            raise EventRegistrationError(f"Event with ID {event_id} was not found.", status_code=404)

        registration = next((r for r in data["registrations"] if r["event_id"] == event_id and r["user_name"].lower() == user_name.lower() and r["status"] == "active"), None)

        if registration is None:
            raise EventRegistrationError(
                f"No active registration found for user '{user_name}' on event '{event['name']}'.",
                status_code=404,
            )

        registration["status"] = "cancelled"
        registration["cancelled_at"] = utc_now_iso()

        active_count = sum(1 for r in data["registrations"] if r["event_id"] == event_id and r["status"] == "active")

    return {
        "event_id": event_id,
        "user_name": user_name,
        "message": "Registration cancelled successfully.",
        "available_seats": max(event["total_seats"] - active_count, 0),
        "total_registrations": active_count,
    }
