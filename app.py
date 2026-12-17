import os
import sqlite3
import uuid
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_from_directory


ROOT = Path(__file__).resolve().parent
DATABASE = Path(os.environ.get("HOBBY_DATABASE", ROOT / "hobbies.db"))
UPLOAD_FOLDER = Path(os.environ.get("HOBBY_UPLOAD_FOLDER", ROOT / "static" / "uploads"))
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024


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


def connect_db():
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row
    return db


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
    return render_template("index.html", hobbies=hobbies)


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
    )


@app.get("/admin")
def admin():
    return render_template("admin.html")


@app.get("/snake")
def snake():
    return render_template("snake.html")


@app.get("/static/<path:filename>")
def static_files(filename):
    return send_from_directory(app.static_folder, filename)


@app.get("/api/hobbies")
def get_hobbies():
    with connect_db() as db:
        rows = db.execute("SELECT * FROM hobbies ORDER BY sort_order, id").fetchall()
    return jsonify([dict(row) for row in rows])


@app.post("/api/hobbies")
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
    app.run(host="127.0.0.1", port=5000, debug=True)
