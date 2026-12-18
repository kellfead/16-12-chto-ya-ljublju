import functools
import os
import secrets
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path

from flask import Flask, abort, flash, jsonify, redirect, render_template, request, send_from_directory, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash


ROOT = Path(__file__).resolve().parent
DATABASE = Path(os.environ.get("HOBBY_DATABASE", ROOT / "hobbies.db"))
UPLOAD_FOLDER = Path(os.environ.get("HOBBY_UPLOAD_FOLDER", ROOT / "static" / "uploads"))
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024
app.secret_key = os.environ.get("HOBBY_SECRET_KEY") or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")


SCHEMA = """
CREATE TABLE IF NOT EXISTS hobbies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL,
    subtitle TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    image TEXT NOT NULL DEFAULT '',
    accent TEXT NOT NULL DEFAULT '#d9c9ff',
    sort_order INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('user', 'admin'))
);
"""

SEED = [
    ("Фотография", "fotografiya", "Визуальное творчество", "Уловить свет и сохранить момент", "Я снимаю город, людей и детали. Меня привлекают естественный свет, честные эмоции и небольшие истории внутри обычного кадра.", "", "#cfc1eb"),
    ("Путешествия", "puteshestviya", "Маршруты и открытия", "Новые места и короткие истории", "Люблю планировать маршруты, находить небольшие кафе и смотреть на города с точки зрения местных жителей.", "", "#efb78f"),
    ("Музыка", "muzyka", "Слушать и создавать", "Звуки для разных состояний", "Музыка помогает собраться перед важной задачей и переключиться после учебного дня. Иногда пробую делать собственные простые треки.", "", "#b9dcc6"),
    ("Спорт", "sport", "Движение и баланс", "Регулярность важнее идеальности", "Бег и силовые тренировки помогают сохранять энергию и дисциплину. Для меня спорт — способ расслабиться и чувствовать себя лучше.", "", "#e9bcc2"),
    ("Книги", "knigi", "Чтение и размышления", "Новые идеи на спокойном вечере", "Читаю художественную литературу, книги о мышлении и современные истории о работе и творчестве.", "", "#bed2e7"),
    ("Кулинария", "kulinariya", "Рецепты и эксперименты", "Еда для дома и друзей", "Экспериментирую с сезонными продуктами и простыми рецептами. Самое приятное — готовить вместе и устраивать домашний ужин.", "", "#e7d49f"),
    ("Рисование", "risovanie", "Эскизы и наблюдение", "Замечать больше обычного", "Рисую наброски на планшете и в обычном скетчбуке: детали улиц, предметы, формы и случайные идеи.", "", "#b9deda"),
]


@contextmanager
def connect_db():
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()


def initialize_database():
    with connect_db() as db:
        db.executescript(SCHEMA)
        if db.execute("SELECT COUNT(*) FROM hobbies").fetchone()[0] == 0:
            db.executemany(
                """INSERT INTO hobbies
                (title, slug, category, subtitle, description, image, accent, sort_order)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                [(*item, index) for index, item in enumerate(SEED, start=1)],
            )


initialize_database()


def ensure_admin_account():
    username = os.environ.get("HOBBY_ADMIN_USERNAME", "admin").strip()
    password = os.environ.get("HOBBY_ADMIN_PASSWORD")
    generated_password = password is None
    if generated_password:
        password = secrets.token_urlsafe(18)
    if len(password) < 12:
        raise RuntimeError("HOBBY_ADMIN_PASSWORD must contain at least 12 characters.")

    with connect_db() as db:
        if db.execute("SELECT 1 FROM users WHERE role = 'admin' LIMIT 1").fetchone():
            return
        existing = db.execute("SELECT role FROM users WHERE username = ?", (username,)).fetchone()
        if existing:
            raise RuntimeError(
                f"Cannot bootstrap admin: username {username!r} is already registered as {existing['role']}."
            )
        db.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (?, ?, 'admin')",
            (username, generate_password_hash(password)),
        )
    if generated_password:
        print(f"Initial admin account: username={username} password={password}")


def admin_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("role") != "admin":
            if request.path.startswith("/api/"):
                status = 401 if not session.get("user_id") else 403
                message = "Требуется вход администратора." if status == 401 else "Доступ разрешён только администраторам."
                return jsonify({"error": message}), status
            if not session.get("user_id"):
                return redirect(url_for("login", next=request.path))
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def safe_next_url(target):
    return target.startswith("/") and not target.startswith("//") and not target.startswith("/api/")


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def hobby_payload():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, "Ожидается JSON."
    required = ("title", "slug", "category")
    if any(not str(data.get(field, "")).strip() for field in required):
        return None, "Заполните название, адрес и категорию."
    slug = str(data["slug"]).strip().lower().replace(" ", "-")
    try:
        sort_order = int(data.get("sort_order", 0))
    except (TypeError, ValueError):
        return None, "Порядок должен быть числом."
    return {
        "title": str(data["title"]).strip(),
        "slug": slug,
        "category": str(data["category"]).strip(),
        "subtitle": str(data.get("subtitle", "")).strip(),
        "description": str(data.get("description", "")).strip(),
        "image": str(data.get("image", "")).strip(),
        "accent": str(data.get("accent", "#d9c9ff")).strip(),
        "sort_order": sort_order,
    }, None


@app.get("/")
def home():
    with connect_db() as db:
        hobbies = [dict(row) for row in db.execute("SELECT * FROM hobbies ORDER BY sort_order, id").fetchall()]
    return render_template("index.html", hobbies=hobbies, current_user=session.get("username"), role=session.get("role"))


@app.get("/hobby/<slug>")
def hobby_page(slug):
    with connect_db() as db:
        hobbies = [dict(row) for row in db.execute("SELECT * FROM hobbies ORDER BY sort_order, id").fetchall()]
        hobby = next((item for item in hobbies if item["slug"] == slug), None)
    if hobby is None:
        return "Страница не найдена", 404
    index = hobbies.index(hobby)
    previous_hobby = hobbies[index - 1] if index > 0 else hobbies[-1]
    next_hobby = hobbies[index + 1] if index < len(hobbies) - 1 else hobbies[0]
    return render_template(
        "hobby.html",
        hobbies=hobbies,
        hobby=hobby,
        position=index + 1,
        total=len(hobbies),
        previous_hobby=previous_hobby,
        next_hobby=next_hobby,
        current_user=session.get("username"),
        role=session.get("role"),
    )


@app.get("/admin")
@admin_required
def admin():
    return render_template("admin.html", session_username=session.get("username"))


@app.get("/snake")
def snake():
    return render_template("snake.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if len(username) < 3 or len(username) > 40:
            flash("Имя пользователя должно содержать от 3 до 40 символов.", "error")
        elif len(password) < 8:
            flash("Пароль должен содержать не менее 8 символов.", "error")
        else:
            with connect_db() as db:
                try:
                    db.execute(
                        "INSERT INTO users (username, password_hash, role) VALUES (?, ?, 'user')",
                        (username, generate_password_hash(password)),
                    )
                except sqlite3.IntegrityError:
                    flash("Это имя пользователя уже занято.", "error")
                else:
                    flash("Аккаунт создан. Теперь войдите.", "success")
                    return redirect(url_for("login"))
    return render_template("auth.html", mode="register")


@app.route("/login", methods=["GET", "POST"])
def login():
    target = request.args.get("next", "")
    if request.method == "POST":
        target = request.form.get("next", "")
        username = request.form.get("username", "").strip()
        with connect_db() as db:
            user = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if not user or not check_password_hash(user["password_hash"], request.form.get("password", "")):
            flash("Неверное имя пользователя или пароль.", "error")
        else:
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]
            if safe_next_url(target) and (user["role"] == "admin" or target != "/admin"):
                return redirect(target)
            return redirect(url_for("admin") if user["role"] == "admin" else url_for("home"))
    return render_template("auth.html", mode="login", next_url=target if safe_next_url(target) else "")


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


@app.get("/static/<path:filename>")
def static_files(filename):
    return send_from_directory(app.static_folder, filename)


@app.get("/api/hobbies")
def get_hobbies():
    with connect_db() as db:
        rows = db.execute("SELECT * FROM hobbies ORDER BY sort_order, id").fetchall()
    return jsonify([dict(row) for row in rows])


@app.post("/api/hobbies")
@admin_required
def create_hobby():
    payload, error = hobby_payload()
    if error:
        return jsonify({"error": error}), 400
    with connect_db() as db:
        try:
            cursor = db.execute(
                """INSERT INTO hobbies
                (title, slug, category, subtitle, description, image, accent, sort_order)
                VALUES (:title, :slug, :category, :subtitle, :description, :image, :accent, :sort_order)""",
                payload,
            )
            row = db.execute("SELECT * FROM hobbies WHERE id = ?", (cursor.lastrowid,)).fetchone()
        except sqlite3.IntegrityError:
            return jsonify({"error": "Такой адрес страницы уже используется."}), 400
    return jsonify(dict(row)), 201


@app.route("/api/hobbies/<int:hobby_id>", methods=["PUT", "DELETE"])
@admin_required
def update_hobby(hobby_id):
    if request.method == "DELETE":
        with connect_db() as db:
            cursor = db.execute("DELETE FROM hobbies WHERE id = ?", (hobby_id,))
        if cursor.rowcount == 0:
            return jsonify({"error": "Увлечение не найдено."}), 404
        return jsonify({"message": "Удалено"})

    payload, error = hobby_payload()
    if error:
        return jsonify({"error": error}), 400
    with connect_db() as db:
        try:
            cursor = db.execute(
                """UPDATE hobbies SET title=:title, slug=:slug, category=:category,
                subtitle=:subtitle, description=:description, image=:image,
                accent=:accent, sort_order=:sort_order WHERE id=:id""",
                dict(payload, id=hobby_id),
            )
            if cursor.rowcount == 0:
                return jsonify({"error": "Увлечение не найдено."}), 404
            row = db.execute("SELECT * FROM hobbies WHERE id = ?", (hobby_id,)).fetchone()
        except sqlite3.IntegrityError:
            return jsonify({"error": "Такой адрес страницы уже используется."}), 400
    return jsonify(dict(row))


@app.post("/api/upload")
@admin_required
def upload_image():
    file = request.files.get("image")
    if not file or not file.filename:
        return jsonify({"error": "Выберите файл."}), 400
    extension = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if extension not in ALLOWED_EXTENSIONS:
        return jsonify({"error": "Допустимые форматы: JPG, PNG, WEBP, GIF."}), 400
    UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}.{extension}"
    file.save(UPLOAD_FOLDER / filename)
    return jsonify({"url": f"/static/uploads/{filename}"}), 201


@app.get("/api/health")
def health():
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    ensure_admin_account()
    app.run(host="127.0.0.1", port=5000, debug=False)
