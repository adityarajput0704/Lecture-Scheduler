# Online Lecture Scheduler

A small web application for managing courses and scheduling online lectures.
Administrators manage instructor accounts, courses, and lecture batches.
Instructors sign in to see only the lectures assigned to them.

The application is a single-page interface served by FastAPI. It uses SQLite
through Python's built-in `sqlite3` module; it does not use an ORM, a JavaScript
build system, or a separate frontend server.

## Features

### Administrators

- Sign in with an administrator account created from environment variables.
- View instructor names and email addresses.
- Add courses with a name, level, optional description, and optional image.
- Schedule a course batch for an instructor, date, and start time.
- View all scheduled lectures.
- Navigate between **Instructors**, **Courses**, and **Schedule lecture** in
  the admin navigation.

### Instructors

- Create an instructor account with a name, email, and password.
- Sign in through the same sign-in form as administrators.
- View their own timetable with the course, batch, date, and start time.
- Do not see other instructors' lectures or the administrator workspace.

## Important behavior and design decisions

- **One-page frontend:** `backend/static/index.html` contains the login,
  registration, administrator, and instructor views. JavaScript navigation
  uses URL fragments such as `#/admin/courses` and `#/instructor`; refreshing a
  page restores the session and current view.
- **Role-based access:** New public registrations always create instructor
  accounts. Administrator and instructor endpoints check the authenticated
  user's role. A signed session cookie stores the user ID and role.
- **Instructor identity:** New instructor registrations require a non-empty
  name and email address. Email addresses are trimmed and stored in lowercase.
  Existing databases are migrated without deleting users; because old
  accounts did not collect names, those accounts appear as **Name not provided**.
  There is currently no profile-edit screen; fill in legacy names directly in
  the `users` table if they need to be displayed.
- **Password storage:** Passwords are stored as salted PBKDF2-SHA256 hashes
  (600,000 iterations), never as plain text. Passwords are not included in API
  responses.
- **Scheduling rule:** An instructor can have at most one lecture on a given
  date across all courses. SQLite enforces this with
  `UNIQUE (instructor_id, date)`. A conflicting schedule returns HTTP `409`.
  Start time is required; lecture duration and buffer time are not modeled.
- **Optional course images:** Courses can be created without an image. Uploaded
  images must be JPG or PNG, are limited to 5 MB, and are saved with a UUID
  filename. The image type is checked using both the declared content type and
  file signature. Courses without images use a frontend placeholder; the
  existing `image` database column stores an empty string for them.
- **SQLite without an ORM:** SQL uses placeholders for user-supplied values.
  Foreign-key enforcement is enabled for each database connection.
- **Responsive interface:** Bootstrap 5.3.3 is loaded from a CDN; application
  styling is in `backend/static/app.css`. The course catalog uses three cards
  per row on desktop, two on tablet-sized screens, and one on narrow screens.
- **Notifications:** Success and error messages use a styled dialog rather
  than browser alert boxes. Dynamic user-provided text is inserted with
  `textContent`.
- **Visual theme:** The Midnight & Cloud palette uses Cloud Grey `#F4F5F7`,
  Midnight Charcoal `#252B33`, Slate Blue-Grey `#64748B`, Silver Grey
  `#D9DEE5`, and Pure White `#FFFFFF`.

## Technology stack

| Area | Technology |
| --- | --- |
| Backend and API | Python, FastAPI, Uvicorn |
| Database | SQLite via the built-in `sqlite3` module |
| Authentication | Starlette `SessionMiddleware`, signed session cookies |
| Password hashing | Python `hashlib.pbkdf2_hmac` with SHA-256 |
| Frontend | Plain HTML, CSS, and browser JavaScript |
| CSS framework | Bootstrap 5.3.3 via CDN |
| Image uploads | FastAPI `UploadFile`, `python-multipart` |

Python 3.10 or newer is recommended. The dependency list is in
[`requirements.txt`](requirements.txt); package versions are not pinned.
There is no Node.js/npm installation or frontend build step.

## Project layout

```text
.
├── README.md
├── requirements.txt
└── backend/
    ├── main.py             # FastAPI app, routes, auth, and static mounts
    ├── database.py         # SQLite connections, password hashing, migrations
    ├── schema.sql          # Tables, indexes, and database constraints
    ├── database.db         # Created on first run; persistent application data
    ├── static/
    │   ├── index.html      # Single-page interface and frontend behavior
    │   └── app.css         # Application styles and theme tokens
    └── uploads/            # Uploaded course images; created on startup
```

`database.db` and uploaded images are runtime data. Back them up before
deployments or manual database changes.

## Installation and local setup

### macOS and Linux

Run these commands from the project root:

```sh
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Set the initial administrator credentials and a stable session secret in the
same terminal that will run the server:

```sh
export ADMIN_EMAIL="admin@example.com"
export ADMIN_PASSWORD="replace-with-a-strong-password"
export SESSION_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
```

Start the application from `backend/`:

```sh
cd backend
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) in a browser. FastAPI's
interactive API documentation is available at
[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

### Windows PowerShell

Run from the project root:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

$env:ADMIN_EMAIL = "admin@example.com"
$env:ADMIN_PASSWORD = "replace-with-a-strong-password"
$env:SESSION_SECRET = (python -c "import secrets; print(secrets.token_urlsafe(32))")

Set-Location backend
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Then open [http://127.0.0.1:8000](http://127.0.0.1:8000).

### Administrator account setup

Set both `ADMIN_EMAIL` and `ADMIN_PASSWORD` before starting the application to
create the initial administrator. If only one is set, startup fails with a
configuration error. The account is inserted only if that email is not already
present; changing these environment variables later does **not** change an
existing administrator's password.

The application has no built-in default administrator credentials. Keep the
real password and `SESSION_SECRET` private; do not put them in this README or
commit them to source control.

## Configuration

| Environment variable | Purpose | Default / behavior |
| --- | --- | --- |
| `ADMIN_EMAIL` | Email for initial administrator creation | Unset; optional, but must be set with `ADMIN_PASSWORD` |
| `ADMIN_PASSWORD` | Password for initial administrator creation | Unset; optional, but must be set with `ADMIN_EMAIL` |
| `SESSION_SECRET` | Key used to sign session cookies | Randomly generated at startup if unset |
| `COOKIE_HTTPS_ONLY` | Mark the session cookie secure for HTTPS | `false`; set to `true` when serving over HTTPS |
| `DATABASE_PATH` | SQLite database file location | `backend/database.db` |

The application does not load a `.env` file automatically; export variables in
the shell or configure them through the hosting environment. Set a stable
`SESSION_SECRET` for normal use. If it is omitted, restarting the application
generates a different key and existing sessions will no longer validate.

`DATABASE_PATH` can point to another SQLite file. Prefer an absolute path and
ensure its parent directory exists before starting the app.

## Database and migrations

The database schema is defined in [`backend/schema.sql`](backend/schema.sql).
At startup, `database.py` runs the schema and performs small additive
migrations:

- Adds `users.name` to older databases, defaulting existing records to an
  empty name without removing their accounts.
- Adds nullable `lectures.start_time` to older databases. Such legacy
  lectures are displayed as **Time not set**.

These migrations run automatically; do not delete the database to apply them.
The key tables are:

### `users`

- `name`: instructor's full name; existing administrator rows may have an empty
  name.
- `email`: unique and case-insensitive.
- `password`: salted password hash.
- `role`: restricted to `admin` or `instructor`.

### `courses`

- `name`, `level`, and `description`.
- `image`: UUID-based stored filename, or an empty string when no image was
  uploaded.

### `lectures`

- References one course and one instructor.
- Stores `batch_name`, ISO date, and optional `start_time` for compatibility
  with older records.
- Has a unique constraint on `(instructor_id, date)` and an index for
  instructor/date lookups.
- Course and instructor foreign keys cascade on deletion.

## API overview

Form submissions use URL-encoded or multipart form data as appropriate. All
protected data routes use the session cookie and enforce roles server-side.

| Method and path | Access | Purpose |
| --- | --- | --- |
| `POST /register` | Public | Create an instructor with `name`, `email`, and `password` |
| `POST /login` | Public | Sign in with `email` and `password`; sets session |
| `POST /logout` | Session | Clear the current session |
| `GET /session` | Session | Return the current role; returns `401` when signed out |
| `GET /instructors` | Admin | List instructor IDs, names, and emails |
| `GET /courses` | Admin | List courses and optional image URLs |
| `POST /courses` | Admin | Create a course; optional `image` file |
| `POST /lectures` | Admin | Schedule a lecture |
| `GET /lectures` | Admin | List all lectures |
| `GET /my-lectures` | Instructor | List only the signed-in instructor's lectures |
| `GET /uploads/{filename}` | Public static file | Serve an uploaded course image |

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

### Course creation fields

- `name` — required, up to 150 characters.
- `level` — required, up to 80 characters.
- `description` — optional, up to 2,000 characters.
- `image` — optional JPG or PNG file, up to 5 MB.

When an image is supplied but invalid, the API returns HTTP `400`. If no image
is supplied, the course is still created and `image_url` is `null`.

### Lecture creation fields

- `course_id` — required course ID.
- `batch_name` — required, up to 150 characters.
- `instructor_id` — required instructor ID.
- `date` — required date (`YYYY-MM-DD`).
- `start_time` — required time (`HH:MM`).

If the instructor already has a lecture on the selected date, the API returns
HTTP `409` with a clear conflict message. The unique database constraint
protects this rule even if two requests arrive concurrently.

## Current scope

The application supports creating instructor accounts, courses, and lectures,
and listing them in the appropriate views. Account, course, and lecture edit
or delete operations are not currently provided.

## Security and deployment notes

- `SessionMiddleware` uses signed cookies with `SameSite=Lax`. The cookie
  contents are signed, not encrypted; the app stores only the user ID and role
  in the session.
- Set a strong, stable `SESSION_SECRET` and enable `COOKIE_HTTPS_ONLY=true`
  when the application is served over HTTPS.
- `--reload` is for local development. Use a production process manager and
  HTTPS for deployment.
- The Bootstrap stylesheet is downloaded from jsDelivr, so the browser needs
  network access to load Bootstrap. The application-specific styles are served
  locally.
- Protect and back up the SQLite database and `backend/uploads/` directory.
