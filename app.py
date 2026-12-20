"""CodeCraftHub: a simple REST API for tracking courses you want to learn.

Courses are stored in a plain JSON file (courses.json), so no database is needed.
"""

import json
import os
import re
import threading
from datetime import datetime, timezone

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

app = Flask(__name__)

# Keep courses.json next to this file, wherever the app is started from.
DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "courses.json")

REQUIRED_FIELDS = ["name", "description", "target_date", "status"]
VALID_STATUSES = ["Not Started", "In Progress", "Completed"]

# Web pages allowed to call this API: any port on this computer, or an HTML file
# opened directly in the browser (which sends the origin "null").
ALLOWED_ORIGINS = re.compile(r"https?://(localhost|127\.0\.0\.1)(:\d+)?|null")

# Flask can handle several requests at once. This lock lets only one of them
# change the file at a time, so that no update is lost.
file_lock = threading.Lock()


class StorageError(Exception):
    """Raised when courses.json cannot be read or written."""


# ---------------------------------------------------------------------------
# Reading and writing the JSON file
# ---------------------------------------------------------------------------

def save_courses(courses):
    """Write the full list of courses to courses.json."""
    temp_file = DATA_FILE + ".tmp"
    try:
        # Write to a temporary file first, then swap it in. If the app stops
        # halfway through, the original courses.json is still intact.
        with open(temp_file, "w", encoding="utf-8") as file:
            json.dump(courses, file, indent=2)
        os.replace(temp_file, DATA_FILE)
    except OSError as error:
        raise StorageError("Could not write to the data file") from error


def initialize_data_file():
    """Create courses.json with an empty list if it does not exist yet."""
    if not os.path.exists(DATA_FILE):
        save_courses([])


def load_courses():
    """Return the list of courses stored in courses.json."""
    initialize_data_file()
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as file:
            courses = json.load(file)
    except (OSError, ValueError) as error:  # ValueError covers invalid JSON
        raise StorageError("Could not read the data file") from error

    if not isinstance(courses, list):
        raise StorageError("The data file must contain a list of courses")
    return courses


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def find_course(courses, course_id):
    """Return the course with this id, or None if there is no match."""
    for course in courses:
        if course["id"] == course_id:
            return course
    return None


def is_valid_date(value):
    """Return True if value is a real date written as YYYY-MM-DD."""
    try:
        # Converting back and comparing rejects short forms such as 2026-1-5.
        return datetime.strptime(value, "%Y-%m-%d").strftime("%Y-%m-%d") == value
    except ValueError:
        return False


def validate_course(data, partial=False):
    """Return an error message, or None if the data is valid.

    With partial=True (used for updates), fields may be left out, but at least
    one must be present.
    """
    if not isinstance(data, dict):
        return "Request body must be a JSON object"

    if partial:
        if not any(field in data for field in REQUIRED_FIELDS):
            return "Provide at least one field to update: " + ", ".join(REQUIRED_FIELDS)
    else:
        missing = [field for field in REQUIRED_FIELDS if field not in data]
        if missing:
            return "Missing required fields: " + ", ".join(missing)

    for field in REQUIRED_FIELDS:
        if field in data and (not isinstance(data[field], str) or not data[field].strip()):
            return f"Field '{field}' must be a non-empty string"

    if "target_date" in data and not is_valid_date(data["target_date"]):
        return "Invalid target_date. Use a real date in the format YYYY-MM-DD"

    if "status" in data and data["status"] not in VALID_STATUSES:
        return "Invalid status. Must be one of: " + ", ".join(VALID_STATUSES)

    return None


def error_response(message, status_code):
    """Build a JSON error, so every error has the same shape."""
    return jsonify({"error": message}), status_code


# ---------------------------------------------------------------------------
# CORS: lets the dashboard (index.html) call this API from a browser
# ---------------------------------------------------------------------------

@app.after_request
def add_cors_headers(response):
    """Tell the browser that pages from allowed origins may use the API."""
    response.headers["Vary"] = "Origin"
    origin = request.headers.get("Origin", "")
    if ALLOWED_ORIGINS.fullmatch(origin):
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return response


# ---------------------------------------------------------------------------
# API endpoints
# ---------------------------------------------------------------------------

@app.post("/api/courses")
def add_course():
    """Create a new course."""
    data = request.get_json(silent=True)  # None if the body is not valid JSON
    problem = validate_course(data)
    if problem:
        return error_response(problem, 400)

    with file_lock:
        courses = load_courses()
        course = {
            # One more than the highest existing id, or 1 for the first course.
            "id": max((item["id"] for item in courses), default=0) + 1,
            "name": data["name"].strip(),
            "description": data["description"].strip(),
            "target_date": data["target_date"],
            "status": data["status"],
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        courses.append(course)
        save_courses(courses)

    return jsonify(course), 201  # 201 means "Created"


@app.get("/api/courses")
def get_courses():
    """Return every course."""
    return jsonify(load_courses())


@app.get("/api/courses/stats")
def get_stats():
    """Return the total number of courses and the number in each status."""
    courses = load_courses()
    by_status = {status: 0 for status in VALID_STATUSES}
    for course in courses:
        by_status[course["status"]] += 1
    return jsonify({"total": len(courses), "by_status": by_status})


# <int:course_id> only matches whole numbers, so it never clashes with /stats.
@app.get("/api/courses/<int:course_id>")
def get_course(course_id):
    """Return one course."""
    course = find_course(load_courses(), course_id)
    if course is None:
        return error_response("Course not found", 404)
    return jsonify(course)


@app.put("/api/courses/<int:course_id>")
def update_course(course_id):
    """Update one or more fields of a course."""
    data = request.get_json(silent=True)
    problem = validate_course(data, partial=True)
    if problem:
        return error_response(problem, 400)

    with file_lock:
        courses = load_courses()
        course = find_course(courses, course_id)
        if course is None:
            return error_response("Course not found", 404)

        # Only copy the editable fields, so id and created_at cannot be changed.
        for field in REQUIRED_FIELDS:
            if field in data:
                course[field] = data[field].strip()
        save_courses(courses)

    return jsonify(course)


@app.delete("/api/courses/<int:course_id>")
def delete_course(course_id):
    """Delete a course."""
    with file_lock:
        courses = load_courses()
        course = find_course(courses, course_id)
        if course is None:
            return error_response("Course not found", 404)
        courses.remove(course)
        save_courses(courses)

    return jsonify({"message": "Course deleted", "course": course})


# ---------------------------------------------------------------------------
# Error handlers
# ---------------------------------------------------------------------------

@app.errorhandler(StorageError)
def handle_storage_error(error):
    """Report file problems as a 500 (server error)."""
    app.logger.error("%s: %s", error, error.__cause__)
    return error_response(str(error), 500)


@app.errorhandler(HTTPException)
def handle_http_error(error):
    """Return Flask's built-in errors (404, 405...) as JSON instead of HTML."""
    return error_response(error.description, error.code)


if __name__ == "__main__":
    initialize_data_file()
    print("CodeCraftHub API is starting...")
    print(f"Data will be stored in: {DATA_FILE}")
    print("API will be available at: http://localhost:5000")
    app.run(host="127.0.0.1", port=5000)
