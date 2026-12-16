# Сайт увлечений

Отдельный простой Flask-сайт для учебной практики.

## Запуск

```powershell
cd hobby-site
py -m venv .venv
..\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Откройте `http://127.0.0.1:5000`.

## ngrok

После запуска Flask в другом терминале выполните:

```powershell
ngrok http 5000
```

ngrok выдаст публичную ссылку вида `https://xxxxx.ngrok-free.app`. Для постоянного домена нужен аккаунт ngrok и авторизация токеном.

## Админка

Откройте `http://127.0.0.1:5000/admin`.

Админка позволяет создавать и удалять увлечения, редактировать все поля и загружать изображения до 10 МБ.
