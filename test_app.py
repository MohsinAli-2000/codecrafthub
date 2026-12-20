"""Automated tests for the CodeCraftHub API. Run with: python -m unittest -v"""

import json
import os
import tempfile
import unittest

import app as codecrafthub

COURSE = {
    "name": "Python Basics",
    "description": "Learn Python fundamentals",
    "target_date": "2027-06-30",
    "status": "Not Started",
}


class CourseApiTests(unittest.TestCase):
    def setUp(self):
        # Use a temporary data file so the tests never touch your real courses.
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        original = codecrafthub.DATA_FILE
        self.addCleanup(setattr, codecrafthub, "DATA_FILE", original)
        codecrafthub.DATA_FILE = os.path.join(folder.name, "courses.json")
        self.client = codecrafthub.app.test_client()

    def add(self, **changes):
        return self.client.post("/api/courses", json={**COURSE, **changes})

    def test_data_file_is_created_automatically(self):
        self.assertFalse(os.path.exists(codecrafthub.DATA_FILE))
        response = self.client.get("/api/courses")
        self.assertEqual((response.status_code, response.json), (200, []))
        self.assertTrue(os.path.exists(codecrafthub.DATA_FILE))

    def test_add_course(self):
        response = self.add()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["id"], 1)
        self.assertIn("created_at", response.json)
        self.assertEqual(self.add().json["id"], 2)

    def test_course_is_saved_to_file(self):
        course = self.add().json
        with open(codecrafthub.DATA_FILE, encoding="utf-8") as file:
            self.assertEqual(json.load(file), [course])

    def test_get_courses(self):
        course = self.add().json
        self.assertEqual(self.client.get("/api/courses").json, [course])
        self.assertEqual(self.client.get("/api/courses/1").json, course)

    def test_update_changes_only_the_given_fields(self):
        course = self.add().json
        response = self.client.put(
            "/api/courses/1", json={"status": "In Progress", "id": 99}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {**course, "status": "In Progress"})
        self.assertEqual(self.client.get("/api/courses/1").json, response.json)

    def test_delete_course(self):
        self.add()
        self.assertEqual(self.client.delete("/api/courses/1").status_code, 200)
        self.assertEqual(self.client.get("/api/courses/1").status_code, 404)

    def test_stats(self):
        self.add()
        self.add(status="Completed")
        self.add(status="Completed")
        self.assertEqual(self.client.get("/api/courses/stats").json, {
            "total": 3,
            "by_status": {"Not Started": 1, "In Progress": 0, "Completed": 2},
        })

    def test_missing_fields(self):
        response = self.client.post("/api/courses", json={"name": "Only a name"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("description, target_date, status", response.json["error"])

    def test_invalid_values(self):
        self.add()
        bad_values = [
            {"status": "Paused"},
            {"target_date": "31-12-2027"},
            {"target_date": "2027-02-30"},
            {"target_date": "2027-1-5"},
            {"name": "   "},
            {"name": 123},
        ]
        for bad in bad_values:
            with self.subTest(bad):
                self.assertEqual(self.add(**bad).status_code, 400)
                response = self.client.put("/api/courses/1", json=bad)
                self.assertEqual(response.status_code, 400)

    def test_invalid_body(self):
        for body in ("not json", "[]", ""):
            with self.subTest(body):
                response = self.client.post(
                    "/api/courses", data=body, content_type="application/json"
                )
                self.assertEqual(response.status_code, 400)

    def test_update_with_no_fields(self):
        self.add()
        self.assertEqual(self.client.put("/api/courses/1", json={}).status_code, 400)

    def test_course_not_found(self):
        responses = [
            self.client.get("/api/courses/999"),
            self.client.put("/api/courses/999", json={"status": "Completed"}),
            self.client.delete("/api/courses/999"),
        ]
        for response in responses:
            self.assertEqual(response.status_code, 404)
            self.assertEqual(response.json, {"error": "Course not found"})

    def test_damaged_file_returns_500_and_is_not_overwritten(self):
        with open(codecrafthub.DATA_FILE, "w", encoding="utf-8") as file:
            file.write("{broken")
        with self.assertLogs(codecrafthub.app.logger, "ERROR"):
            self.assertEqual(self.client.get("/api/courses").status_code, 500)
            self.assertEqual(self.add().status_code, 500)
        with open(codecrafthub.DATA_FILE, encoding="utf-8") as file:
            self.assertEqual(file.read(), "{broken")

    def test_write_failure_returns_500(self):
        # A folder that does not exist cannot be written to.
        codecrafthub.DATA_FILE = os.path.join(
            os.path.dirname(codecrafthub.DATA_FILE), "missing", "courses.json"
        )
        with self.assertLogs(codecrafthub.app.logger, "ERROR"):
            self.assertEqual(self.add().status_code, 500)

    def test_cors(self):
        origins = {
            "http://localhost:5500": True,
            "http://127.0.0.1:5500": True,
            "null": True,
            "https://example.com": False,
            "http://localhost.example.com": False,
        }
        for origin, allowed in origins.items():
            with self.subTest(origin):
                response = self.client.options(
                    "/api/courses/1", headers={"Origin": origin}
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    response.headers.get("Access-Control-Allow-Origin"),
                    origin if allowed else None,
                )

    def test_unknown_url_returns_json(self):
        response = self.client.get("/nope")
        self.assertEqual(response.status_code, 404)
        self.assertIn("error", response.json)


if __name__ == "__main__":
    unittest.main()
