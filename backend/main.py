import datetime
import os
import secrets
from contextlib import closing
from pathlib import Path
from typing import Optional
from urllib.parse import quote

import psycopg
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from database import get_db_connection, hash_pw, init_db, verify_pw
from image_utils import MAX_IMAGE_SIZE, is_valid_image, safe_image_filename


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

init_db()

app = FastAPI(title="Online Lecture Scheduler")
app.add_middleware(
    SessionMiddleware,
    secret_key=os.environ.get("SESSION_SECRET") or secrets.token_urlsafe(32),
    same_site="lax",
    https_only=os.environ.get("COOKIE_HTTPS_ONLY", "").lower() == "true",
)


def require_role(request: Request, role: str) -> int:
    user_id = request.session.get("user_id")
    if request.session.get("role") != role or not isinstance(user_id, int):
        raise HTTPException(status_code=403, detail="Forbidden")

    with closing(get_db_connection()) as connection:
        user = connection.execute(
            "SELECT role FROM users WHERE id = %s", (user_id,)
        ).fetchone()
    if user is None or user["role"] != role:
        request.session.clear()
        raise HTTPException(status_code=403, detail="Forbidden")
    return user_id


@app.post("/register", status_code=201)
async def register(
    name: str = Form(..., min_length=1, max_length=150),
    email: str = Form(..., min_length=3, max_length=254),
    password: str = Form(..., min_length=8, max_length=256),
):
    normalized_name = name.strip()
    if not normalized_name:
        raise HTTPException(status_code=400, detail="Name is required")

    normalized_email = email.strip().lower()
    if not normalized_email:
        raise HTTPException(status_code=400, detail="Email is required")

    with closing(get_db_connection()) as connection:
        try:
            connection.execute(
                """
                INSERT INTO users (name, email, password, role)
                VALUES (%s, %s, %s, 'instructor')
                """,
                (normalized_name, normalized_email, hash_pw(password)),
            )
            connection.commit()
        except psycopg.IntegrityError as exc:
            raise HTTPException(status_code=409, detail="Email already exists") from exc
    return {"message": "Instructor account created"}


@app.post("/login")
async def login(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
):
    with closing(get_db_connection()) as connection:
        user = connection.execute(
            "SELECT id, password, role FROM users WHERE email = %s",
            (email.strip().lower(),),
        ).fetchone()

    if user is None or not verify_pw(password, user["password"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    request.session.clear()
    request.session["user_id"] = user["id"]
    request.session["role"] = user["role"]
    return {"message": "Logged in successfully", "role": user["role"]}


@app.post("/logout")
async def logout(request: Request):
    request.session.clear()
    return {"message": "Logged out successfully"}


@app.get("/session")
async def get_session(request: Request):
    user_id = request.session.get("user_id")
    role = request.session.get("role")
    if not isinstance(user_id, int) or role not in ("admin", "instructor"):
        request.session.clear()
        raise HTTPException(status_code=401, detail="Not signed in")

    with closing(get_db_connection()) as connection:
        user = connection.execute(
            "SELECT role FROM users WHERE id = %s", (user_id,)
        ).fetchone()
    if user is None or user["role"] != role:
        request.session.clear()
        raise HTTPException(status_code=401, detail="Not signed in")
    return {"role": role}


@app.get("/instructors")
async def list_instructors(request: Request):
    require_role(request, "admin")
    with closing(get_db_connection()) as connection:
        instructors = connection.execute(
            """
            SELECT id, name, email FROM users
            WHERE role = 'instructor'
            ORDER BY lower(name), email
            """
        ).fetchall()
    return [dict(instructor) for instructor in instructors]


@app.get("/courses")
async def list_courses(request: Request):
    require_role(request, "admin")
    with closing(get_db_connection()) as connection:
        courses = connection.execute(
            """
            SELECT id, name, level, description,
                   image_data IS NOT NULL AS has_image
            FROM courses
            ORDER BY name
            """
        ).fetchall()
    return [
        {
            "id": course["id"],
            "name": course["name"],
            "level": course["level"],
            "description": course["description"],
            "image_url": (
                f"/courses/{course['id']}/image" if course["has_image"] else None
            ),
        }
        for course in courses
    ]


@app.get("/courses/{course_id}/image")
async def get_course_image(course_id: int):
    with closing(get_db_connection()) as connection:
        course = connection.execute(
            """
            SELECT image_data, image_filename, image_mime_type
            FROM courses
            WHERE id = %s
            """,
            (course_id,),
        ).fetchone()

    if course is None or course["image_data"] is None:
        raise HTTPException(status_code=404, detail="Course image not found")

    image_data = bytes(course["image_data"])
    if not is_valid_image(course["image_mime_type"], image_data):
        raise HTTPException(status_code=500, detail="Stored course image is invalid")

    image_filename = safe_image_filename(course["image_filename"] or "course-image")
    return Response(
        content=image_data,
        media_type=course["image_mime_type"],
        headers={
            "Content-Disposition": (
                f"inline; filename*=UTF-8''{quote(image_filename, safe='')}"
            ),
            "X-Content-Type-Options": "nosniff",
        },
    )


@app.post("/courses", status_code=201)
async def create_course(
    request: Request,
    name: str = Form(..., min_length=1, max_length=150),
    level: str = Form(..., min_length=1, max_length=80),
    description: str = Form("", max_length=2000),
    image: Optional[UploadFile] = File(None),
):
    require_role(request, "admin")
    image_bytes: Optional[bytes] = None
    image_filename: Optional[str] = None
    image_mime_type: Optional[str] = None

    if image is not None:
        try:
            uploaded_bytes = await image.read(MAX_IMAGE_SIZE + 1)
        finally:
            await image.close()

        if image.filename:
            if not is_valid_image(image.content_type, uploaded_bytes):
                raise HTTPException(
                    status_code=400,
                    detail="Upload a valid JPG or PNG image no larger than 5 MB",
                )
            image_bytes = uploaded_bytes
            image_filename = safe_image_filename(image.filename)
            image_mime_type = image.content_type
        elif uploaded_bytes:
            raise HTTPException(
                status_code=400,
                detail="Upload a valid JPG or PNG image",
            )

    try:
        with closing(get_db_connection()) as connection:
            cursor = connection.execute(
                """
                INSERT INTO courses
                    (name, level, description, image_data, image_filename, image_mime_type)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    name.strip(),
                    level.strip(),
                    description.strip(),
                    image_bytes,
                    image_filename,
                    image_mime_type,
                ),
            )
            course_id = cursor.fetchone()["id"]
            connection.commit()
    except psycopg.IntegrityError as exc:
        raise HTTPException(status_code=400, detail="Course creation failed") from exc

    return {"id": course_id, "message": "Course created successfully"}


@app.post("/lectures", status_code=201)
async def create_lecture(
    request: Request,
    course_id: int = Form(...),
    batch_name: str = Form(..., min_length=1, max_length=150),
    instructor_id: int = Form(...),
    lecture_date: datetime.date = Form(..., alias="date"),
    start_time: datetime.time = Form(...),
):
    require_role(request, "admin")
    with closing(get_db_connection()) as connection:
        instructor = connection.execute(
            "SELECT 1 FROM users WHERE id = %s AND role = 'instructor'",
            (instructor_id,),
        ).fetchone()
        if instructor is None:
            raise HTTPException(status_code=400, detail="Instructor not found")

        try:
            connection.execute(
                """
                INSERT INTO lectures
                    (course_id, batch_name, instructor_id, date, start_time)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    course_id,
                    batch_name.strip(),
                    instructor_id,
                    lecture_date,
                    start_time,
                ),
            )
            connection.commit()
        except psycopg.IntegrityError as exc:
            connection.rollback()
            conflict = connection.execute(
                "SELECT 1 FROM lectures WHERE instructor_id = %s AND date = %s",
                (instructor_id, lecture_date),
            ).fetchone()
            if conflict is not None:
                raise HTTPException(
                    status_code=409,
                    detail="This instructor already has a lecture on that date",
                ) from exc
            raise HTTPException(status_code=400, detail="Course not found") from exc
    return {"message": "Lecture created successfully"}


@app.get("/lectures")
async def list_lectures(request: Request):
    require_role(request, "admin")
    with closing(get_db_connection()) as connection:
        lectures = connection.execute(
            """
            SELECT l.id, l.course_id, c.name AS course_name, l.batch_name,
                   l.instructor_id, u.email AS instructor_email, l.date,
                   l.start_time
            FROM lectures AS l
            JOIN courses AS c ON c.id = l.course_id
            JOIN users AS u ON u.id = l.instructor_id
            ORDER BY l.date, l.start_time, c.name, l.batch_name
            """
        ).fetchall()
    return [dict(lecture) for lecture in lectures]


@app.get("/my-lectures")
async def my_lectures(request: Request):
    instructor_id = require_role(request, "instructor")
    with closing(get_db_connection()) as connection:
        lectures = connection.execute(
            """
            SELECT l.id, c.name AS course_name, l.batch_name, l.date,
                   l.start_time
            FROM lectures AS l
            JOIN courses AS c ON c.id = l.course_id
            WHERE l.instructor_id = %s
            ORDER BY l.date, l.start_time, c.name, l.batch_name
            """,
            (instructor_id,),
        ).fetchall()
    return [dict(lecture) for lecture in lectures]


app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
