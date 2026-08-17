from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import settings_store, wardrobe_store, weather


class SettingsRequest(BaseModel):
    home_location: str


def create_app(base_dir: Path) -> FastAPI:
    app = FastAPI()
    data_dir = base_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/wardrobe")
    def get_wardrobe():
        return wardrobe_store.load_wardrobe(data_dir / "wardrobe.json")

    @app.get("/api/settings")
    def get_settings():
        return settings_store.load_settings(data_dir / "settings.json")

    @app.post("/api/settings")
    def post_settings(req: SettingsRequest):
        try:
            geo = weather.geocode(req.home_location)
        except weather.WeatherError as error:
            raise HTTPException(status_code=400, detail=str(error))
        return settings_store.save_settings(data_dir / "settings.json", geo["name"], geo["lat"], geo["lon"])

    # --- future tasks insert new @app.get/@app.post routes above this line ---

    images_dir = base_dir / "images"
    if images_dir.exists():
        app.mount("/images", StaticFiles(directory=images_dir), name="images")

    frontend_dir = base_dir / "frontend"
    if frontend_dir.exists():
        app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")

    return app


app = create_app(Path(__file__).resolve().parent.parent)
