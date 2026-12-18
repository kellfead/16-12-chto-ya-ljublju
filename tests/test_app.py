import io
import sqlite3
import tempfile
import unittest
from pathlib import Path

import app as hobby_app
from werkzeug.security import generate_password_hash


class HobbySiteTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        hobby_app.DATABASE = root / "test.db"
        hobby_app.UPLOAD_FOLDER = root / "uploads"
        hobby_app.initialize_database()
        db = sqlite3.connect(hobby_app.DATABASE)
        try:
            db.execute(
                "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                ("test-admin", generate_password_hash("secure-admin-password"), "admin"),
            )
            db.commit()
        finally:
            db.close()
        self.client = hobby_app.app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def login_as(self, username, password):
        return self.client.post("/login", data={"username": username, "password": password})

    def test_home_and_all_seven_hobby_pages_are_rendered(self):
        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertEqual(home.get_data(as_text=True).count('class="mini-card"'), 7)
        for hobby in self.client.get("/api/hobbies").get_json():
            self.assertEqual(self.client.get(f"/hobby/{hobby['slug']}").status_code, 200)

    def test_anonymous_visitor_cannot_access_admin_or_mutation_apis(self):
        self.assertEqual(self.client.get("/admin").status_code, 302)
        self.assertEqual(self.client.post("/api/upload").status_code, 401)
        self.assertEqual(
            self.client.post("/api/hobbies", json={"title": "X", "slug": "x", "category": "X"}).status_code,
            401,
        )

    def test_registration_creates_user_role_and_never_grants_admin(self):
        response = self.client.post(
            "/register",
            data={"username": "student", "password": "student-password"},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.login_as("student", "student-password")
        self.assertEqual(self.client.get("/admin").status_code, 403)
        self.assertEqual(self.client.post("/api/upload").status_code, 403)
        self.assertEqual(
            self.client.post("/api/hobbies", json={"title": "X", "slug": "x", "category": "X"}).status_code,
            403,
        )

    def test_admin_can_access_admin_and_upload_images(self):
        self.login_as("test-admin", "secure-admin-password")
        self.assertEqual(self.client.get("/admin").status_code, 200)
        response = self.client.post(
            "/api/upload",
            data={"image": (io.BytesIO(b"fake image"), "test.png")},
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue((hobby_app.UPLOAD_FOLDER / response.get_json()["url"].rsplit("/", 1)[1]).exists())

    def test_registration_does_not_allow_admin_role_parameter(self):
        self.client.post(
            "/register",
            data={"username": "student2", "password": "student-password", "role": "admin"},
        )
        db = sqlite3.connect(hobby_app.DATABASE)
        try:
            role = db.execute("SELECT role FROM users WHERE username = 'student2'").fetchone()[0]
        finally:
            db.close()
        self.assertEqual(role, "user")


if __name__ == "__main__":
    unittest.main()
