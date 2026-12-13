import os

from src import create_app

app = create_app()

if __name__ == "__main__":
    if os.environ.get("WERKZEUG_RUN_MAIN") != "true":  # hindari dijalankan dua kali oleh auto-reload
        from src import skema
        skema.mulai_aplikasi()
    app.run(debug=True)
