# CodeCraftHub

CodeCraftHub is a simple learning platform where developers track the courses they want to learn. It is a REST API built with Python and Flask, and it is designed for people who are learning REST APIs for the first time.

Courses are saved in a plain JSON file, so there is no database to set up. There are no user accounts or logins.

## Features

- Add, view, update and delete courses
- A web dashboard (`index.html`) for managing courses in the browser
- Track a target completion date and a status for each course
- See how many courses are in each status
- Data is kept in `courses.json`, which is created automatically
- Clear JSON error messages for invalid requests

## What is a REST API?

A REST API lets programs work with data by sending HTTP requests to URLs. The HTTP method says what you want to do:

| Method | Meaning | Example |
|---|---|---|
| `POST` | Create | Add a course |
| `GET` | Read | View courses |
| `PUT` | Update | Change a course's status |
| `DELETE` | Delete | Remove a course |

The server answers with data, usually JSON, and a status code such as `200` (OK) or `404` (Not Found).

## Installation

You need Python 3.8 or later.

1. Go to the project folder:

   ```bash
   cd codecrafthub
   ```

2. Create and activate a virtual environment, which keeps this project's packages separate from others:

   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

   On Windows, activate it with `venv\Scripts\activate`.

3. Install the packages:

   ```bash
   pip install -r requirements.txt
   ```

## Running the application

```bash
python app.py
```

You should see:

```text
CodeCraftHub API is starting...
Data will be stored in: /path/to/courses.json
API will be available at: http://localhost:5000
```

Leave this terminal open. Press `Ctrl+C` to stop the server.

## Using the dashboard

1. Start the server as shown above.
2. Open `index.html` in your browser, either directly or with the Live Server extension in VS Code.

The dashboard calls the API at `http://localhost:5000/api/courses`. CORS is enabled for pages on `localhost` or `127.0.0.1` and for HTML files opened directly. Other websites are not allowed to use the API.

## Course fields

| Field | Set by | Rules |
|---|---|---|
| `id` | Server | Whole number, starting from 1 |
| `name` | You | Required text |
| `description` | You | Required text |
| `target_date` | You | Required, in the format `YYYY-MM-DD` |
| `status` | You | Required: `Not Started`, `In Progress` or `Completed` |
| `created_at` | Server | Time the course was added, in UTC |

## API endpoints

| Method | URL | Purpose | Success code |
|---|---|---|---|
| `POST` | `/api/courses` | Add a course | 201 |
| `GET` | `/api/courses` | Get all courses | 200 |
| `GET` | `/api/courses/<id>` | Get one course | 200 |
| `PUT` | `/api/courses/<id>` | Update a course | 200 |
| `DELETE` | `/api/courses/<id>` | Delete a course | 200 |
| `GET` | `/api/courses/stats` | Count courses by status | 200 |

Errors always look like this:

```json
{"error": "Course not found"}
```

| Code | Meaning |
|---|---|
| `400` | The data you sent is missing something or is invalid |
| `404` | The course or URL does not exist |
| `405` | The URL does not support that method |
| `500` | The server could not read or write `courses.json` |

## Testing with curl

Start the server, open a second terminal and run these commands in order. The expected results assume you start with no courses. Add `-i` after `curl` to see the status code too.

### Successful requests

**Add a course**

```bash
curl -X POST http://localhost:5000/api/courses \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Python Basics",
    "description": "Learn Python fundamentals",
    "target_date": "2027-06-30",
    "status": "Not Started"
  }'
```

Expected: `201`. Your `created_at` will be different.

```json
{
  "created_at": "2026-12-20T09:00:00+00:00",
  "description": "Learn Python fundamentals",
  "id": 1,
  "name": "Python Basics",
  "status": "Not Started",
  "target_date": "2027-06-30"
}
```

**Get all courses**

```bash
curl http://localhost:5000/api/courses
```

Expected: `200` and a list containing the course.

**Get one course**

```bash
curl http://localhost:5000/api/courses/1
```

Expected: `200` and the course.

**Update a course** (send only the fields you want to change)

```bash
curl -X PUT http://localhost:5000/api/courses/1 \
  -H "Content-Type: application/json" \
  -d '{"status": "In Progress"}'
```

Expected: `200` and the course with its new status.

**Get statistics**

```bash
curl http://localhost:5000/api/courses/stats
```

Expected: `200`

```json
{
  "by_status": {
    "Completed": 0,
    "In Progress": 1,
    "Not Started": 0
  },
  "total": 1
}
```

### Error cases

**Missing fields**

```bash
curl -X POST http://localhost:5000/api/courses \
  -H "Content-Type: application/json" \
  -d '{"name": "Incomplete course"}'
```

Expected: `400` and `Missing required fields: description, target_date, status`

**Invalid status**

```bash
curl -X PUT http://localhost:5000/api/courses/1 \
  -H "Content-Type: application/json" \
  -d '{"status": "Paused"}'
```

Expected: `400` and `Invalid status. Must be one of: Not Started, In Progress, Completed`

**Invalid date**

```bash
curl -X PUT http://localhost:5000/api/courses/1 \
  -H "Content-Type: application/json" \
  -d '{"target_date": "30-06-2027"}'
```

Expected: `400` and `Invalid target_date. Use a real date in the format YYYY-MM-DD`

**Course not found**

```bash
curl http://localhost:5000/api/courses/999
```

Expected: `404` and `Course not found`

### Delete the course

```bash
curl -X DELETE http://localhost:5000/api/courses/1
```

Expected: `200`, the message `Course deleted` and the deleted course.

## Automated tests

```bash
python -m unittest -v
```

These tests use a temporary file, so they do not change your own courses. The server does not need to be running.

## Troubleshooting

| Problem | What to do |
|---|---|
| `ModuleNotFoundError: No module named 'flask'` | Activate the virtual environment, then run `pip install -r requirements.txt` |
| `Address already in use` | Another program is using port 5000. Stop it, or change `port=5000` at the bottom of `app.py` |
| `Connection refused` from curl | The server is not running. Start it with `python app.py` |
| `Request body must be a JSON object` | Check the quotes and commas in your JSON, and include the `Content-Type: application/json` header |
| `Could not read the data file` | `courses.json` is damaged or not readable. Fix it, or move it away and the app will create a new empty one |
| curl commands fail in Windows Command Prompt | Use Git Bash or WSL, because Command Prompt handles single quotes differently |

## Project structure

```text
codecrafthub/
├── app.py             # The Flask application and all endpoints
├── index.html         # The dashboard web page
├── test_app.py        # Automated tests
├── requirements.txt   # Python packages the project needs
├── courses.json       # Your courses (created when the app first runs)
├── .gitignore         # Files Git should not track
└── README.md          # This guide
```
