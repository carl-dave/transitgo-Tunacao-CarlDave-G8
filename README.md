# TransitGo — NFC Bus Pass & Route Management System

TransitGo is a Django web application backed by **Supabase PostgreSQL** that provides an advance bus pass subscription and NFC boarding validation system for daily commuters (students and employees) and transit operators.

---

## Core Feature Implemented (Project Development 2)

### Transit Pass Purchase, Management & NFC Boarding Validation (`passes`)
- **Bus Routes & Departure Schedules (Operator CRUD)**: Operators create, edit, and delete bus routes with route codes, origin/destination stops, tiered pricing (**Weekly**, **Monthly**, **Yearly**), and departure schedules.
- **Advance Transit Pass Purchase & NFC Card Binding (Commuter CRUD)**:
  - **Create**: Commuters browse active routes, select a Weekly (7-day), Monthly (30-day), or Yearly (365-day) pass, bind their physical NFC Card UID, and receive a unique generated **Pass ID** (e.g., `TG-2026-A8F3C1`).
  - **Read**: View digital pass cards, active/expired/cancelled pass history, departure timetables, and expiry/renewal notifications on the Commuter Dashboard and My Passes page.
  - **Update & Renew**: Update linked NFC Card UID or auto-renewal preferences, or extend pass validity via **Renew**.
  - **Cancel & Delete**: Cancel active passes or delete pass records (strictly scoped to the owning commuter).
- **NFC Boarding Validation (Operator)**: Operators select an active bus route and verify a commuter's NFC Card UID tap in real time. Every scan checks pass status, validity dates, and assigned route, persisting an audit record in `BoardingLog`.

---

## Standard Features (Project Development 1)
- Account Registration with role selection (`Commuter` / `Operator`)
- Login / Logout authentication
- Role-Based Dashboards (`Commuter Dashboard` & `Operator Dashboard`)
- Editable User Profile with photo upload support

---

## Tech Stack
- **Backend**: Django 6.1.3 (Python 3.15)
- **Database**: PostgreSQL (Supabase via `dj-database-url` & `psycopg[binary]`)
- **Frontend**: Django Templates + Tailwind CSS

---

## Local Setup Steps

1. **Clone the repository and switch to `main` (or `develop`)**:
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

4. **Configure environment variables**:
   Copy `.env.example` to `.env` and fill in your Supabase Session Pooler `DATABASE_URL`:
   ```env
   SECRET_KEY=your-django-secret-key
   DEBUG=True
   ALLOWED_HOSTS=127.0.0.1,localhost
   DATABASE_URL=postgresql://postgres.<project-ref>:<password>@aws-1-ap-northeast-1.pooler.supabase.com:5432/postgres
   ```

5. **Run database migrations**:
   ```powershell
   python manage.py migrate
   ```

6. **Run the development server**:
   ```powershell
   python manage.py runserver
   ```
   Open `http://127.0.0.1:8000/` in your browser.

7. **Run automated tests**:
   ```powershell
   python manage.py test
   ```
