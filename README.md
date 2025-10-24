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

## Dashboard

- Sign in via `/accounts/login/` using your phone number and password before opening the dashboard.
- Visit `http://localhost:${SERVER_PORT:-8000}/dashboard/` (or simply `/`) once the dev server is running.
- Use the **Refresh Insights** button to pull analytics; the page securely issues a fresh JWT for your session automatically.
- Use the **API Toolkit** section to copy pre-filled cURL commands for contacts, spam reports, search, and interactions.
- Submit contacts, spam reports, searches, and interaction logs directly from the dashboard without leaving the browser.
- Data cards, charts, and the live feed update together so you can spot interaction spikes quickly.
