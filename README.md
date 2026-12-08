# TransitGo — NFC Bus Pass & Route Management System

TransitGo is a Django web application backed by **Supabase PostgreSQL** and deployed on **Render** that provides an advance bus pass subscription and NFC boarding validation system for daily commuters (students and employees) and bus transit operators.

---

## Live Deployment & Repository
- **Live Deployment (HTTPS)**: https://transitgo-tunacao-carldave-g8.onrender.com
- **GitHub Repository**: https://github.com/carl-dave/transitgo-Tunacao-CarlDave-G8

---

## Test Accounts (Test Passwords Only)

| Role | Username | Password |
| :--- | :--- | :--- |
| **Operator** | `operator_demo` | `TransitGo123!` |
| **Commuter** | `commuter_demo` | `TransitGo123!` |

---

## Implemented Features

### Standard Features (PD1)
- **Account Registration** with role selection (`Commuter` / `Operator`), email uniqueness validation, password strength indicator, and strong password generator
- **Login / Logout** authentication with automatic role-based redirect
- **Role-Based Dashboards** (`Commuter Dashboard` & `Operator Dashboard`)
- **Editable User Profile** (first name, last name, email, contact number)

### Core Feature (PD2 Vertical Slice — `passes`)
- **Bus Routes & Departure Schedules (Operator CRUD)**: Operators create, edit, and delete bus routes with route codes (`R1`, `R2A`, `R3A`, `R4`, `R7`), origin/destination stops, tiered pricing (**Weekly**, **Monthly**, **Yearly**), and departure schedules.
- **Advance Transit Pass Purchase & NFC Card Binding (Commuter CRUD)**:
  - **Create**: Browse active routes, choose Weekly (7-day), Monthly (30-day), or Yearly (365-day) pass, bind a physical NFC Card UID, and receive a unique generated **Pass ID** (`TG-YYYY-XXXXXX`).
  - **Read**: View digital pass cards, active/expired/cancelled pass history filters, departure timetables, and expiry/renewal notifications.
  - **Update & Renew**: Update linked NFC Card UID or auto-renewal preferences, or extend validity via **Renew**.
  - **Cancel & Delete**: Cancel active passes or delete pass records (strictly scoped to the owning commuter).
- **NFC Boarding Validation (Operator)**: Verify commuter NFC Card UID taps against a selected route, validating active status, start/expiry dates, and route assignment, with every scan logged in `BoardingLog`.

### Hardening & Security (PD3)
- Atomic database transactions (`@transaction.atomic`) on pass purchase and renewal
- Model-level `MinValueValidator` checks on route and pass prices (`>= 0.01`)
- Post/Redirect/Get (PRG) pattern on NFC boarding validation to prevent duplicate scan submissions on refresh
- Custom `templates/404.html` and `templates/500.html` error pages when `DEBUG = False`

---

## Tech Stack
- **Backend**: Django 6.1.3 (Python 3), Gunicorn
- **Database**: PostgreSQL (Supabase Session Pooler via `dj-database-url` & `psycopg[binary]`)
- **Static Files**: WhiteNoise (`CompressedManifestStaticFilesStorage`)
- **Frontend**: Django Templates + Tailwind CSS
- **Hosting**: Render (HTTPS)

---

## Deployment Steps Followed (Render + Supabase)
1. **Production Settings (`transitgo/settings.py`)**:
   - Configured `DEBUG`, `SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, and `DATABASE_URL` via environment variables (`python-dotenv` + `dj-database-url`).
   - Added `RENDER_EXTERNAL_HOSTNAME` handling for `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`.
   - Configured `WhiteNoiseMiddleware`, `STATIC_ROOT`, and `CompressedManifestStaticFilesStorage`, plus HTTPS proxy headers (`SECURE_PROXY_SSL_HEADER`) and secure cookie/SSL flags when `DEBUG=False`.
   - Added `Procfile` (`web: gunicorn transitgo.wsgi:application`) and `render.yaml`, and updated `requirements.txt` with `gunicorn` and `whitenoise`.
2. **Database Provisioning (Supabase)**:
   - Used Supabase PostgreSQL via Session Pooler (`pooler.supabase.com:5432`) with SSL enabled.
3. **Render Web Service Setup**:
   - Connected GitHub repository `transitgo-Tunacao-CarlDave-G8` (`main` branch).
   - Set **Build Command**: `pip install -r requirements.txt && python manage.py collectstatic --no-input && python manage.py migrate`.
   - Set **Start Command**: `gunicorn transitgo.wsgi:application`.
   - Added Render Environment Variables: `DEBUG=False`, generated `SECRET_KEY`, and Supabase `DATABASE_URL`.
4. **Verification**:
   - Verified public HTTPS access, custom 404 page on invalid routes, WhiteNoise static files, login/logout, role dashboards, and end-to-end Core Feature persistence in an incognito browser session.

---

## Local Setup Steps

1. **Clone the repository**:
   ```bash
   git clone https://github.com/carl-dave/transitgo-Tunacao-CarlDave-G8.git
   cd transitgo-Tunacao-CarlDave-G8
   ```
2. **Create and activate a virtual environment**:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
3. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```
4. **Configure `.env`** (copy from `.env.example`):
   ```env
   SECRET_KEY=your-django-secret-key
   DEBUG=True
   ALLOWED_HOSTS=127.0.0.1,localhost
   CSRF_TRUSTED_ORIGINS=http://127.0.0.1:8000,http://localhost:8000
   DATABASE_URL=postgresql://postgres.<project-ref>:<password>@aws-1-ap-northeast-1.pooler.supabase.com:5432/postgres
   ```
5. **Run migrations, tests, and local server**:
   ```powershell
   python manage.py migrate
   python manage.py test
   python manage.py runserver
   ```
