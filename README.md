# Event Registration System API

A REST API for creating events, registering users, viewing seat availability, and cancelling registrations. Data is persisted in a local JSON file between runs.

## Features

- **Create events** with unique names, positive seat counts, and future dates
- **Register users** with duplicate and capacity checks
- **View events** with available seats, registration counts, date sorting, and upcoming-only filtering
- **Cancel registrations** so seats become available again
- **Concurrency-safe registration** using a file-backed JSON store with file-locking and a partial unique constraint on active registrations

## Requirements

- Python 3.10+

## Setup

1. Open a terminal in the project folder.
2. Install dependencies if you have not already:

```bash
pip install -r requirements.txt
```

3. Start the API server:

```bash
uvicorn app.main:app --reload
```

4. Leave that terminal running, then open a second terminal to test the API.

5. Create an event with this command:

```bash
curl -X POST http://127.0.0.1:8000/events \
  -H "Content-Type: application/json" \
  -d "{\"name\":\"Terminal Demo Event\",\"total_seats\":5,\"event_date\":\"2026-12-15T18:00:00\"}"
```

6. View all events:

```bash
curl http://127.0.0.1:8000/events
```

7. Run the test suite:

```bash
python -m pytest tests/test_api.py -q
```

## Run the API

```bash
uvicorn app.main:app --reload
```

The API starts at `http://127.0.0.1:8000`.

Interactive docs:

- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

## API Endpoints

### Create Event

`POST /events`

```json
{
  "name": "Python Workshop",
  "total_seats": 50,
  "event_date": "2026-12-15T18:00:00"
}
```

**Rules**

- Event name must be unique
- `total_seats` must be greater than 0
- `event_date` must be in the future

### Register User

`POST /registrations`

```json
{
  "user_name": "Alice",
  "event_id": 1
}
```

**Rules**

- Cannot register if the event is full
- Same user cannot register twice for the same event
- Stores a registration timestamp

### View Events

`GET /events`

Query parameters:

- `upcoming_only=true` — only future events
- `sort_by_date=true` — sort by event date ascending (default)

Example response:

```json
[
  {
    "id": 1,
    "name": "Python Workshop",
    "total_seats": 50,
    "event_date": "2026-12-15T18:00:00",
    "available_seats": 49,
    "total_registrations": 1
  }
]
```

### Cancel Registration

`POST /registrations/cancel`

```json
{
  "user_name": "Alice",
  "event_id": 1
}
```

**Rules**

- Seat becomes available again
- Cancelled users are excluded from active registration counts

## Error Handling

The API returns clear error messages with appropriate HTTP status codes:

| Status | Scenario |
|--------|----------|
| `422` | Invalid input (empty name, non-future date, non-positive seats) |
| `404` | Event or active registration not found |
| `409` | Duplicate event name, duplicate registration, or event full |

## Data Storage

JSON database file: `data/events.json`

The data file is created automatically on startup and uses file-locking to keep operations atomic.

## Example Workflow

```bash
# Create an event
curl -X POST http://127.0.0.1:8000/events \
  -H "Content-Type: application/json" \
  -d "{\"name\":\"Tech Meetup\",\"total_seats\":2,\"event_date\":\"2026-12-01T10:00:00\"}"

# Register users
curl -X POST http://127.0.0.1:8000/registrations \
  -H "Content-Type: application/json" \
  -d "{\"user_name\":\"Alice\",\"event_id\":1}"

# List upcoming events
curl "http://127.0.0.1:8000/events?upcoming_only=true&sort_by_date=true"

# Cancel a registration
curl -X POST http://127.0.0.1:8000/registrations/cancel \
  -H "Content-Type: application/json" \
  -d "{\"user_name\":\"Alice\",\"event_id\":1}"
```

## Concurrency Safety

Registration and cancellation perform atomic read-modify-write cycles under a file lock so seat counts remain correct and overbooking is prevented. Active registrations are treated uniquely per user and event.
