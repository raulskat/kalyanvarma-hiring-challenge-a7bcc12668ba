# Spam Contacts
Spam-contacts demonstrates a secure REST API design. 
It explores functionalities like user management, spam marking, and searchable contact details, ideal for building spam identification and people search features.

# Tech Stack
Django, PostgreSQL


# How to build project?

Create virtual environment

```shell (Need to do during setup only)
python -m venv venv
```

Active virtual environment

```shell
source venv/bin/activate
```

Install packages

```shell (Need to do during setup only)
pip install -r app/requirements.txt
```

Setup database (Need to do during setup only)

```shell
python app/manage.py migrate
```

Run dev backend server

```shell
python app/manage.py runserver
```

The django app will run on http://localhost:8000

To change the port, set `SERVER_PORT` in `.env` before starting the server.

[Optional] Populate Database with test data

```shell
python app/manage.py populate
```

## Auth API quick reference

- `POST /api/user/signup` registers a user (requires `first_name`, `phone_number`, `password`) and returns JWT access/refresh tokens.
- `POST /api/user/login` returns tokens for existing users; if the phone number is unseen it auto-creates the account (requires `first_name`) and responds with `201 Created`.

## Directory & Interaction APIs

- `POST /api/contact` adds a contact for the authenticated user, normalising phone numbers and preventing duplicates per owner.
- `POST /api/spam` reports a phone number as spam and now records a `UserInteraction` entry for analytics.
- `POST /api/interactions` logs calls/messages/spam events; supply either `receiver_user_id` or `phone_number`.
- `GET /api/interactions/recent` paginates recent activity for the caller, combining incoming and outgoing events.
- `GET /api/interactions/top-contacts` ranks counterparties by interaction volume, optionally limited with `limit`.
- `GET /api/interactions/spam-stats` aggregates spam reports with optional `from`/`to` ISO datetime filters and phone scoping.



## Endpoints

### 1. Authentication

#### `POST /api/user/signup`

Registers a new user and returns JWT tokens.

```jsonc
Request body:
{
  "first_name": "Neha",
  "last_name": "Sharma",        // optional
  "phone_number": "8899001122",
  "password": "secret123",
  "email": "neha@example.com"   // optional
}
```

```jsonc
Successful response (201):
{
  "user": {
    "id": "2dde3ebb-248d-4688-810b-608f4f62f170",
    "first_name": "Neha",
    "last_name": "Sharma",
    "full_name": "Neha Sharma",
    "email": "neha@example.com",
    "phone_number": "8899001122"
  },
  "access_token": "<jwt>",
  "refresh_token": "<jwt>"
}
```

---

#### `POST /api/user/login`

Authenticates a user. If the phone number is new, the account is auto-provisioned (requires `first_name`).

```jsonc
Request body:
{
  "phone_number": "8899001122",
  "password": "secret123",
  "first_name": "Neha"   // required only for first-time login
}
```

Response mirrors the signup payload (`200 OK` for existing users, `201 Created` for auto-provisioned users).

---

### 2. Contacts

#### `POST /api/contact`

Creates a contact owned by the calling user. Phone numbers are normalised to the last 10 digits.

```jsonc
Request body:
{
  "first_name": "Anita",
  "last_name": "Verma",
  "phone_number": "+91 77766 55443",
  "email": "anita@example.com"    // optional
}
```

```jsonc
Successful response (201):
{
  "id": "ae9c7c49-5d3c-4ee7-8a64-cfd60f21c9b9",
  "first_name": "Anita",
  "last_name": "Verma",
  "full_name": "Anita Verma",
  "spammed_by_count": 0,
  "phone_number": "7776655443"
}
```

Duplicate contacts (same phone number for the same owner) return `400` with field-level errors.

---

### 3. Spam Reporting

#### `POST /api/spam`

Reports a phone number as spam. Numbers can be submitted with or without country codes.

```jsonc
Request body:
{
  "phone_number": "9008007006",
  "description": "Repeated insurance scam"   // optional
}
```

```jsonc
Successful response (201):
{
  "id": "41472c08-0e52-43b5-ab84-047853728ea0",
  "phone_number": "9008007006",
  "spammed_by_count": 1,
  "description": "Repeated insurance scam",
  "reported_by": {
    "id": "2dde3ebb-248d-4688-810b-608f4f62f170",
    "first_name": "Neha",
    "last_name": "Sharma",
    "full_name": "Neha Sharma",
    "email": "neha@example.com",
    "phone_number": "8899001122"
  },
  "created_at": "2025-10-24T16:47:24.742786Z",
  "updated_at": "2025-10-24T16:47:24.742786Z"
}
```

Users cannot report the same number twice (`400` response).

---

### 4. Directory Search

#### `GET /api/search?q=<term>`

Searches the global directory.

- Phone-number queries apply exact matching after normalisation.  
- Name queries combine:
  - prefix match,
  - contains match, and
  - Postgres trigram similarity (if `pg_trgm` is available).

Results are deduplicated per phone number; registered users are preferred over contacts.

```http
GET /api/search?q=anita HTTP/1.1
Authorization: Bearer <token>
```

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "ae9c7c49-5d3c-4ee7-8a64-cfd60f21c9b9",
      "entity_type": "contact",
      "name": "Anita Verma",
      "phone_number": "7776655443",
      "is_registered": false,
      "spammed_by_count": 0,
      "match_score": 78
    }
  ]
}
```

Pagination parameters (`limit`, `offset`) follow DRF conventions.

---

#### `GET /api/search/detail/<uuid>`

Fetches additional information about a specific directory entry.  
Pass the `id` returned in the search results.

```http
GET /api/search/detail/ae9c7c49-5d3c-4ee7-8a64-cfd60f21c9b9 HTTP/1.1
Authorization: Bearer <token>
```

```json
{
  "id": "ae9c7c49-5d3c-4ee7-8a64-cfd60f21c9b9",
  "first_name": "Anita",
  "last_name": "Verma",
  "full_name": "Anita Verma",
  "spammed_by_count": 0,
  "phone_number": "7776655443"
}
```

If the ID represents a registered user that belongs to the caller’s contact list, the user’s email is included.

---

### 5. Interaction Logging & Analytics

#### `POST /api/interactions`

Records a user interaction. Either `receiver_user_id` or `phone_number` must be supplied.

```jsonc
{
  "interaction_type": "call",          // one of: call, message, spam
  "receiver_user_id": "41aa1f8e-...",  // optional
  "phone_number": "+1 (415) 555-0199", // optional if receiver_user_id provided
  "occurred_at": "2025-10-24T16:53:55.721085Z", // optional, defaults to now
  "metadata": { "duration_seconds": 120 }       // optional
}
```

```jsonc
Response (201):
{
  "id": "b3ca9bd7-c0ec-43cb-a03c-7931f6a078a8",
  "interaction_type": "call",
  "occurred_at": "2025-10-24T16:53:55.721085Z",
  "direction": "outgoing",
  "counterparty_name": null,
  "counterparty_phone_number": "9008007006",
  "metadata": {
    "duration_seconds": 120
  }
}
```

---

#### `GET /api/interactions/recent?limit=10&type=call`

Returns recent interactions involving the authenticated user (both incoming and outgoing).

Response payload includes pagination keys (`count`, `next`, `previous`, `results`).

---

#### `GET /api/interactions/top-contacts?limit=5`

Identifies the caller’s most frequently contacted counterparties.

```json
[
  {
    "phone_number": "9008007006",
    "interaction_count": 2,
    "counterparty_user_id": null,
    "counterparty_name": null,
    "last_interaction_at": "2025-10-24T16:53:55.721085Z"
  }
]
```

---

#### `GET /api/interactions/spam-stats?from=<iso>&to=<iso>&phone_number=<digits>`

Aggregates spam reports per phone number.

```json
[
  {
    "phone_number": "9008007006",
    "total_reports": 3,
    "unique_reporters": 3,
    "first_reported_at": "2025-10-24T16:47:24.746204Z",
    "last_reported_at": "2025-10-25T09:12:01.102304Z"
  }
]
```

---

## Sample Workflow

1. `POST /api/user/signup` → receive tokens.  
2. Use access token to `POST /api/contact` / `POST /api/spam`.  
3. `GET /api/search?q=rahul` → take an `id`.  
4. `GET /api/search/detail/<id>` → inspect detail.  
5. Log interactions and review analytics via `/api/interactions/*`.

---

For dashboard usage, session handling, and non-API features, refer to the project documentation or inline code comments. This README focuses solely on the REST interface.


## Dashboard

- Sign in via `/accounts/login/` using your phone number and password before opening the dashboard.
- Visit `http://localhost:${SERVER_PORT:-8000}/dashboard/` (or simply `/`) once the dev server is running.
- Use the **Refresh Insights** button to pull analytics; the page securely issues a fresh JWT for your session automatically.
- Use the **API Toolkit** section to copy pre-filled cURL commands for contacts, spam reports, search, and interactions.
- Submit contacts, spam reports, searches, and interaction logs directly from the dashboard without leaving the browser.
- Data cards, charts, and the live feed update together so you can spot interaction spikes quickly.
