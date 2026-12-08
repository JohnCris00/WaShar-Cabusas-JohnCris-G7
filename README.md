# WaShar

Car wash finder and time-slot reservation system. Full-stack Django (templates) + PostgreSQL/Supabase.

## Phase 1: Account feature
Registration, login/logout, role-based dashboards (Vehicle owner / Shop operator), and profile view/edit.

## Setup
```bash
python -m venv venv
venv\Scripts\activate          # Windows  (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env         # then fill in your database credentials and SECRET_KEY
python manage.py makemigrations accounts
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```
Supabase: use the connection details from Project Settings > Database and set `DB_SSLMODE=require`.

## Routes
| URL | Access |
|---|---|
| `/register/`, `/login/` | Public |
| `/dashboard/` | Logged in; redirects by role |
| `/dashboard/customer/` | Vehicle owners only |
| `/dashboard/operator/` | Shop operators only |
| `/profile/`, `/profile/edit/` | Logged in (own profile only) |

## Phase 2: Core Feature – Slot Reservation

Vehicle owners search for car wash shops, choose a service, date, and 30-minute time slot, and book a reservation. Shop operators manage their shops and services, and confirm, reject, or complete reservations.

**Validation & Business Rules:**
- Authenticated access only; records are linked to user accounts and scoped by role.
- No past dates; bookings must fit within shop opening hours.
- Enforces slot capacity per shop and prevents overlapping bookings per customer.

### Routes

| URL | Access |
|---|---|
| `/shops/find/`, `/reservations/book/<shop_id>/`, `/reservations/mine/` | Vehicle owners |
| `/shops/mine/`, `/reservations/manage/` | Shop operators |

### Local Setup

```bash
git clone https://github.com/JohnCris00/WaShar-Cabusas-JohnCris-G7.git
cd WaShar-Cabusas-JohnCris-G7
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py runserver
```

## Phase 3: Hardening

Custom 404, 403 and 500 pages, model validators, `PROTECT` on reservation foreign keys, atomic booking with a row lock on the shop, and automated tests.

### Running the tests

```bash
python manage.py test
```

Tests run on an in-memory SQLite database, so they don't touch Supabase and need no `.env` database values. To run only the reservation tests:

```bash
python manage.py test reservations
```

## Deployment

**Live site:** https://washar-cabusas-johncris-g7.onrender.com

The site runs on Render's free plan, so the first load after inactivity can take about a minute.

### Test accounts
| Role | Username | Password |
|---|---|---|
| Vehicle owner | demo_customer | (your test password) |
| Shop operator | demo_operator | (your test password) |

### Deployment steps
1. Added `gunicorn` and `whitenoise` to `requirements.txt`, and production settings to `config/settings.py` (static files with WhiteNoise, CSRF trusted origins, HTTPS cookies).
2. Created a Render Web Service from the `main` branch of this repository.
3. Build command: `pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate`
4. Start command: `gunicorn config.wsgi:application`
5. Set these environment variables in Render's Environment tab: `SECRET_KEY`, `DEBUG=False`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_SSLMODE=require` (Supabase PostgreSQL).
6. Migrations run automatically during each build against the hosted Supabase database.