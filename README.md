# PokharaStay — Hotel & Homestay Reservation System

A Django application that lets a hotel or homestay owner in Pokhara manage properties, rooms, reservations, guests, payments and reviews. Customers can search room availability by date and book online. Receptionists manage bookings for their assigned property only. The public landing page introduces the system with a Pokhara/Fewa Lake theme and a live availability search.

## Features

- **Public landing page:** Pokhara-themed hero with a real Fewa Lake photo, date-based availability search, local story and role overview.
- **Auth experience:** split-screen login and registration pages with Pokhara photography, runtime-generated demo credentials and clear form errors.
- **Authentication & authorization:** email-based login, registration, password change/reset, four roles (admin, owner, receptionist, customer), template and API permission checks.
- **Property management:** hotels/homestays, room types, rooms, room images, pricing and status.
- **Booking management:** date-based availability search, reservation creation, cancellation, booking confirmations, no double bookings.
- **Payments:** cash/eSewa/Khalti records, pending/completed status, payment history, printable invoices.
- **Admin/owner dashboard:** reservations, available rooms, monthly occupancy, revenue, upcoming check-ins/check-outs.
- **APIs:** DRF viewsets with pagination, filtering, search, ordering, serializer validation, role permissions and Swagger/OpenAPI docs.
- **Quality:** PostgreSQL constraints, database transactions with row locking, automated tests, environment variables, Docker deployment.

## Technology

Python 3.14 · Django 5.2 LTS · Django REST Framework · PostgreSQL 16 · django-filter · drf-spectacular · Bootstrap 5 · WhiteNoise · Gunicorn · Docker

## Project layout

```
config/settings/{base,local,production}.py   settings split by environment
apps/accounts       custom User model, roles, auth forms and permissions
apps/properties     Hotel, PropertyStaff, RoomType, Room, RoomImage
apps/bookings       Booking, BookingGuest, availability + booking services
apps/payments       Payment, Invoice
apps/reviews        Review
apps/dashboard      landing page and role-aware statistics
apps/api            serializers, viewsets, filters, permissions, OpenAPI
templates/          server-rendered Django templates
static/css          app and landing page styles
static/img          Pokhara hero artwork and uploaded assets
docs/screenshots/   screenshots used in this README
```

## Data model

```mermaid
erDiagram
    USER ||--o{ HOTEL : owns
    HOTEL ||--o{ PROPERTY_STAFF : employs
    HOTEL ||--o{ ROOM_TYPE : contains
    ROOM_TYPE ||--o{ ROOM : groups
    ROOM ||--o{ BOOKING : reserved_for
    BOOKING ||--o{ BOOKING_GUEST : has
    BOOKING ||--o{ PAYMENT : receives
    BOOKING ||--o| INVOICE : generates
    HOTEL ||--o{ REVIEW : receives
```

## Quick start with Docker

```bash
git clone <your-repo-url> pokharaStay
cd pokharaStay
cp .env.example .env
# fill SECRET_KEY, ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS and database credentials in .env
docker compose up --build
```

Open <http://localhost:8000> for the landing page. The compose file starts PostgreSQL on port `5433` and applies migrations automatically. Database credentials are read from `.env`; no credential value is committed.

## Local development

Requires Python 3.12+ and PostgreSQL.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# set SECRET_KEY and DATABASE_URL in .env
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Use a standard PostgreSQL connection URL for `DATABASE_URL`. Secrets (secret key, DB URL, allowed hosts, database credentials) come from `.env`, which is gitignored.

Demo accounts created by `seed_demo` use randomly generated sign-in credentials printed once in the terminal. No demo credential value is stored in this repository.

## Environment variables

`.env.example` lists every configurable value. Secrets stay in `.env` (gitignored): `SECRET_KEY`, `POSTGRES_PASSWORD`, `DATABASE_URL` and `EMAIL_HOST_PASSWORD`. Deployment values are also environment-driven: `DEBUG`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `DJANGO_SETTINGS_MODULE`, `SECURE_SSL_REDIRECT`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `DEFAULT_FROM_EMAIL`, `POSTGRES_USER` and `POSTGRES_DB`. Set `DEBUG=True` only for local development.

| Role | Email |
| --- | --- |
| Admin | `admin@pokharastay.local` |
| Owner | `owner@pokharastay.local` |
| Receptionist | `staff@pokharastay.local` |
| Customer | `guest@pokharastay.local` |

## Tests

```bash
python manage.py test
python manage.py test apps.bookings.tests.ConcurrentBookingTests -v 2
python manage.py spectacular --file schema.yml
```

The test suite covers the public landing page and search, registration role safety, owner scoping, availability rules, overlap rejection by both service and PostgreSQL, a two-thread race condition, payment/invoice access, API pagination/filtering/search/permissions and schema generation.

## API

| Endpoint | Purpose |
| --- | --- |
| `/api/docs/` | Swagger UI |
| `/api/schema/` | OpenAPI YAML |
| `/api/v1/hotels/` | List/create properties (`?city=`, `?property_type=`, `?search=`) |
| `/api/v1/room-types/` | Room types (`?hotel=`) |
| `/api/v1/rooms/` | Rooms (`?hotel=`, `?status=`) |
| `/api/v1/rooms/available/?check_in=…&check_out=…&guests=2` | Available rooms for a date range |
| `/api/v1/bookings/` | Bookings (`?status=`, `?check_in_after=`, `?search=`) |
| `/api/v1/payments/` | Payments (`?status=`, `?method=`) |

All endpoints require authentication. Responses are paginated with `count`, `next`, `previous`, `results`; use `?page_size=` (max 50).

## How double-bookings are prevented

1. **Availability query** — `get_available_rooms()` excludes rooms with an overlapping active booking (`check_in < requested_check_out AND check_out > requested_check_in`).
2. **Row lock + transaction** — `create_booking()` runs inside `transaction.atomic()` and takes `select_for_update()` on the room row. Concurrent requests for the same room serialize, then the second request re-checks conflicts and fails.
3. **Database constraint** — an PostgreSQL `EXCLUDE USING GIST (room_id WITH =, daterange(check_in, check_out) WITH &&) WHERE status IN ('pending','confirmed','checked_in')` (with the `btree_gist` extension) makes overlapping active bookings impossible even if application code is bypassed. Cancelled/completed bookings do not block dates, and `[)` semantics let a guest check out on the day the next guest checks in.

Tests for each layer live in `apps/bookings/tests.py`.

## Screenshots

![Landing page](docs/screenshots/00-landing.png)

Hero photo: [Vyacheslav Argenberg](https://commons.wikimedia.org/wiki/File:Phewa_Lake,_Pokhara,_Nepal.jpg), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), cropped and resized for the landing hero.

![Login page](docs/screenshots/01-login.png)

![Registration page](docs/screenshots/01b-register.png)

![Owner dashboard](docs/screenshots/02-owner-dashboard.png)

![Property list](docs/screenshots/03-property-list.png)

![Property detail](docs/screenshots/04-property-detail.png)

![Room availability search](docs/screenshots/05-room-search.png)

![Swagger API documentation](docs/screenshots/06-swagger-api-docs.png)

## Deployment notes

Set `DJANGO_SETTINGS_MODULE=config.settings.production` and provide `SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `DATABASE_URL` and (optionally) SMTP variables. Run `collectstatic` before starting Gunicorn. WhiteNoise serves static files; TLS settings are enabled by default. A managed PostgreSQL instance works with the same `DATABASE_URL` setting.

## Interview talking points

- Custom user model created at project start; roles enforced in views, querysets and API permissions.
- Object-level scoping: owners only see/edit their hotels; receptionists only bookings of assigned hotels; customers only their own.
- Derived availability instead of a stale boolean field; row locks and a GiST exclusion constraint for correctness under concurrency.
- Settings split by environment, secrets in `.env`, Docker for reproducible setup.
- Tests written alongside features, including a real multi-threaded race-condition test.
