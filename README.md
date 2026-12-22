# Online Lecture Scheduler

A role-based web application for managing instructors, courses, and online
lecture schedules. Administrators maintain the course catalog and assign
instructors to batches; instructors sign in to see only their own timetable.

The frontend is a single-page application served by FastAPI. PostgreSQL stores
users, courses, and lectures. The backend uses Psycopg 3 directly—there is no
ORM, separate frontend server, JavaScript build system, or Node.js requirement.

## Features

### Administrators

- Sign in with an administrator account created from environment variables.
- View instructor names and email addresses.
- Add courses with a name, level, optional description, and optional image.
- Schedule a batch for a course, instructor, date, and start time.
- View all scheduled lectures.
- Navigate between **Instructors**, **Courses**, and **Schedule lecture**.

### Instructors

- Register an account with a name, email, and password.
- Sign in through the same sign-in form as administrators.
- View their own timetable with course, batch, date, and start time.
- Do not see other instructors' lectures or the administrator workspace.

## Behavior and design decisions

- **Single-page interface:** `backend/static/index.html` contains login,
  registration, admin, and instructor views. JavaScript navigation uses URL
  fragments such as `#/admin/courses` and `#/instructor`; refreshing restores
  the active view from the session.
- **Role-based access:** Public registration creates instructor accounts only.
  Protected data endpoints verify the role against the user record. A signed
  session cookie stores only the user ID and role.
- **Instructor identity:** New registrations require a non-empty name and
  email. Names and emails are trimmed, and emails are normalized to lowercase.
- **Password storage:** Passwords are stored as salted PBKDF2-SHA256 hashes
  (600,000 iterations), never as plain text. Passwords are never returned by
  the API.
- **One lecture per instructor per date:** PostgreSQL enforces
  `UNIQUE (instructor_id, date)`, across all courses. A conflicting request
  returns HTTP `409`. Start time is required; duration and buffer time are not
  modeled.
- **Optional course images:** Images are optional. Uploaded images must be JPG
  or PNG, are limited to 5 MB, and are saved with a UUID filename. The backend
  checks the declared content type and file signature. Courses without an
  image store an empty string in the `image` column and display a placeholder.
- **PostgreSQL without an ORM:** SQL uses Psycopg's `%s` parameter placeholders
  for values. PostgreSQL handles identity IDs, foreign keys, case-insensitive
  email uniqueness, and lecture uniqueness.
- **Responsive interface:** Bootstrap 5.3.3 is loaded from a CDN; application
  styles are in `backend/static/app.css`. The course catalog uses three cards
  per row on desktop, two at tablet sizes, and one on narrow screens.
- **Notifications and text safety:** Success and error messages use a styled
  dialog. Dynamic user-provided text is inserted with `textContent`.
- **Visual theme:** Midnight & Cloud uses Cloud Grey `#F4F5F7`, Midnight
  Charcoal `#252B33`, Slate Blue-Grey `#64748B`, Silver Grey `#D9DEE5`, and
  Pure White `#FFFFFF`.

## Technology stack

| Area | Technology |
| --- | --- |
| Backend and API | Python, FastAPI, Uvicorn |
| Database | PostgreSQL |
| PostgreSQL driver | Psycopg 3 (`psycopg[binary]`) |
| Authentication | Starlette `SessionMiddleware`, signed session cookies |
| Password hashing | Python `hashlib.pbkdf2_hmac` with SHA-256 |
| Frontend | Plain HTML, CSS, and browser JavaScript |
| CSS framework | Bootstrap 5.3.3 via CDN |
| Image uploads | FastAPI `UploadFile`, `python-multipart` |

Python 3.10 or newer is recommended. Dependencies are listed in
[`requirements.txt`](requirements.txt); versions are not pinned. Bootstrap is
the only frontend framework, and it is served by CDN rather than installed
through npm.

## Project layout

```text
.
├── README.md
├── requirements.txt
└── backend/
    ├── main.py             # FastAPI app, routes, authentication, static mounts
    ├── database.py         # PostgreSQL connections and password hashing
    ├── schema.sql          # PostgreSQL tables, indexes, and constraints
    ├── static/
    │   ├── index.html      # Single-page interface and frontend behavior
    │   └── app.css         # Application styles and theme tokens
    └── uploads/            # Uploaded course images; created on startup
```

PostgreSQL stores the application's structured data in the configured server.
Uploaded files remain in `backend/uploads/`; back up that directory along with
the PostgreSQL database.

## Installation and local setup

### 1. Install and start PostgreSQL

Install PostgreSQL for your operating system and make sure its server is
running. Use an existing database or create a dedicated role and database. For
a local server, open `psql` as a PostgreSQL administrator:

```sh
psql -U postgres -d postgres
```

Then create the application role and database (choose a strong password when
prompted):

```sql
CREATE ROLE lecture_scheduler LOGIN;
\password lecture_scheduler
CREATE DATABASE lecture_scheduler OWNER lecture_scheduler;
\q
```

If your PostgreSQL service uses a different host, port, role, or database,
adjust the connection URL in the next step. For a hosted service, use the
provider's PostgreSQL connection URL and required SSL options.

### 2. Create a Python environment and install dependencies

Run these commands from the project root.

#### macOS and Linux

```sh
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

#### Windows PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 3. Configure the application

Set these variables in the same terminal that will start Uvicorn. Example for
macOS/Linux:

```sh
export DATABASE_URL="postgresql://lecture_scheduler:your_password@localhost:5432/lecture_scheduler"
export ADMIN_EMAIL="admin@example.com"
export ADMIN_PASSWORD="replace-with-a-strong-password"
export SESSION_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
```

Example for Windows PowerShell:

```powershell
$env:DATABASE_URL = "postgresql://lecture_scheduler:your_password@localhost:5432/lecture_scheduler"
$env:ADMIN_EMAIL = "admin@example.com"
$env:ADMIN_PASSWORD = "replace-with-a-strong-password"
$env:SESSION_SECRET = (python -c "import secrets; print(secrets.token_urlsafe(32))")
```

If a password contains URL-reserved characters, percent-encode it in
`DATABASE_URL`. Keep the actual connection URL, admin password, and session
secret out of source control. The application does not load a `.env` file
automatically.

### 4. Start the application

Run from the `backend/` directory:

```sh
cd backend
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). FastAPI's interactive
documentation is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

## Configuration

| Environment variable | Purpose | Default / behavior |
| --- | --- | --- |
| `DATABASE_URL` | PostgreSQL connection URL | Required; app startup fails if unset |
| `ADMIN_EMAIL` | Email for initial administrator creation | Optional, but must be set with `ADMIN_PASSWORD` |
| `ADMIN_PASSWORD` | Password for initial administrator creation | Optional, but must be set with `ADMIN_EMAIL` |
| `SESSION_SECRET` | Key used to sign session cookies | Randomly generated at startup if unset |
| `COOKIE_HTTPS_ONLY` | Mark the session cookie secure for HTTPS | `false`; set to `true` when serving over HTTPS |

The initial administrator is inserted only if the email is not already present.
Changing `ADMIN_EMAIL` or `ADMIN_PASSWORD` later does **not** change an existing
administrator's password. There are no built-in administrator credentials.

Set a stable `SESSION_SECRET` for normal use. If it is omitted, restarting the
app generates a new key and existing sessions will no longer validate.

## PostgreSQL schema and data

[`backend/schema.sql`](backend/schema.sql) creates the tables and indexes on
startup with `CREATE ... IF NOT EXISTS`. The app uses PostgreSQL identity
columns for IDs and Psycopg dictionary rows for named field access.

### `users`

- `name`: instructor's full name.
- `email`: stored in lowercase; a unique index on `LOWER(email)` enforces
  case-insensitive uniqueness.
- `password`: salted password hash.
- `role`: restricted to `admin` or `instructor`.

### `courses`

- `name`, `level`, and `description`.
- `image`: UUID-based uploaded filename, or an empty string when the course
  has no image.

### `lectures`

- References one course and one instructor.
- Stores `batch_name`, `date` as PostgreSQL `DATE`, and `start_time` as
  PostgreSQL `TIME`.
- Has a unique constraint on `(instructor_id, date)` and an index for
  instructor/date lookups.
- Course and instructor foreign keys cascade on deletion.

### SQLite data is not imported

This conversion starts with an empty PostgreSQL database as requested. The
application does not read or copy data from the old `backend/database.db`.
That SQLite file is left untouched, but it is no longer used by the app. The
new PostgreSQL database is created from `schema.sql` on startup, and the admin
account is created from `ADMIN_EMAIL` and `ADMIN_PASSWORD`.

The application does not currently include an automated SQLite-to-PostgreSQL
data migration or general schema migration framework. Back up the PostgreSQL
database before manually changing its schema.

## API overview

Form submissions use URL-encoded or multipart form data as appropriate. Data
routes that require authentication also enforce the role server-side.

| Method and path | Access | Purpose |
| --- | --- | --- |
| `POST /register` | Public | Create an instructor with `name`, `email`, and `password` |
| `POST /login` | Public | Sign in with `email` and `password`; sets session |
| `POST /logout` | Session | Clear the current session |
| `GET /session` | Session | Return the current role; returns `401` when signed out |
| `GET /instructors` | Admin | List instructor IDs, names, and emails |
| `GET /courses` | Admin | List courses and optional image URLs |
| `POST /courses` | Admin | Create a course; `image` file is optional |
| `POST /lectures` | Admin | Schedule a lecture |
| `GET /lectures` | Admin | List all lectures |
| `GET /my-lectures` | Instructor | List only the signed-in instructor's lectures |
| `GET /uploads/{filename}` | Public static file | Serve an uploaded course image |

### Course creation fields

- `name` — required, up to 150 characters.
- `level` — required, up to 80 characters.
- `description` — optional, up to 2,000 characters.
- `image` — optional JPG or PNG file, up to 5 MB.

For invalid images, the API returns HTTP `400`. Without an image, the course
is still created and its `image_url` is `null`.

### Lecture creation fields

- `course_id` — required course ID.
- `batch_name` — required, up to 150 characters.
- `instructor_id` — required instructor ID.
- `date` — required date (`YYYY-MM-DD`).
- `start_time` — required time (`HH:MM`).

A second lecture for the same instructor and date returns HTTP `409`. The
unique PostgreSQL constraint enforces this rule even for simultaneous requests.

### Common error responses

- `400 Bad Request` — blank name/email after trimming, invalid image, missing
  instructor, or invalid course reference.
- `401 Unauthorized` — invalid login credentials or no valid session for
  `GET /session`.
- `403 Forbidden` — a signed-in user tries to access a route for another role.
- `409 Conflict` — duplicate instructor email or a second lecture for the same
  instructor and date.
- `422 Unprocessable Entity` — missing form fields or values that fail FastAPI
  validation, such as a password shorter than eight characters.

## Security and deployment notes

- `SessionMiddleware` uses signed cookies with `SameSite=Lax`. Cookie contents
  are signed, not encrypted; the app stores only the user ID and role in the
  session.
- Use a strong, stable `SESSION_SECRET` and enable `COOKIE_HTTPS_ONLY=true`
  when serving over HTTPS.
- `--reload` is for local development. Use a production process manager and
  HTTPS for deployment. Configure PostgreSQL networking, credentials, backups,
  and SSL according to your hosting environment.
- Bootstrap is downloaded from jsDelivr, so the browser needs network access
  to load it. Application-specific styles are served locally.
- Back up the PostgreSQL database and `backend/uploads/` directory.
