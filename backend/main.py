from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles


def create_app(base_dir: Path) -> FastAPI:
    app = FastAPI()
    data_dir = base_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    # --- future tasks insert new @app.get/@app.post routes above this line ---

    images_dir = base_dir / "images"
    if images_dir.exists():
        app.mount("/images", StaticFiles(directory=images_dir), name="images")

    frontend_dir = base_dir / "frontend"
    if frontend_dir.exists():
        app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")

    return app


app = create_app(Path(__file__).resolve().parent.parent)
