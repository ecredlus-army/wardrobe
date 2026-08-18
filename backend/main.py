import uuid
from datetime import date, datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import claude_client, history_store, profile_store, settings_store, wardrobe_store, weather


class SettingsRequest(BaseModel):
    home_location: str


class QnaItem(BaseModel):
    question: str
    answer: str


class ScenarioRequest(BaseModel):
    scenario: str


class OutfitsRequest(BaseModel):
    scenario: str
    qna: list[QnaItem] = []
    needs_weather: bool = False
    location: str | None = None
    date_start: str | None = None
    date_end: str | None = None


class SelectRequest(BaseModel):
    scenario: str
    qna: list[QnaItem] = []
    weather: dict | None = None
    options: list[dict]
    packing_list: dict = {}
    selected_option_id: int | None = None
    note: str | None = None


class FavoriteRequest(BaseModel):
    favorite: bool


class ProfileRequest(BaseModel):
    profile: str


class WardrobeItemUpdate(BaseModel):
    category: str | None = None
    brand: str | None = None
    color: str | None = None
    closure: str | None = None
    pockets: str | None = None
    lining: str | None = None
    size: str | None = None
    fabric: str | None = None
    style_code: str | None = None
    season_code: str | None = None
    fit_notes: str | None = None
    flags: str | None = None
    dry_clean_only: bool | None = None


def create_app(base_dir: Path) -> FastAPI:
    app = FastAPI()
    data_root = base_dir / "data"
    data_root.mkdir(parents=True, exist_ok=True)

    # Multi-profile support: each profile (e.g. "leena", "eric") has its own
    # wardrobe/settings/history under data/profiles/<id>/. This is a local,
    # single-user-at-a-time app -- not a hosted multi-tenant service -- so
    # "current profile" is a single piece of server-side state you switch
    # via a picker, rather than a parameter threaded through every request.
    def current_profile_id() -> str:
        return profile_store.load_current_profile(
            data_root / "current_profile.json", profile_store.load_profiles(data_root / "profiles.json")
        )

    def profile_dir() -> Path:
        d = data_root / "profiles" / current_profile_id()
        d.mkdir(parents=True, exist_ok=True)
        return d

    # StaticFiles serves index.html/styles.css/app.js with no Cache-Control
    # header, so browsers apply their own heuristic caching and can keep
    # serving a stale copy of the frontend indefinitely after it changes.
    # Forcing revalidation on every load (via the existing ETag/Last-Modified
    # StaticFiles already sets) keeps this a local dev-friendly no-op most of
    # the time -- a 304 when nothing changed -- while guaranteeing an edited
    # file is picked up on the very next reload instead of silently not.
    @app.middleware("http")
    async def no_cache_frontend_assets(request, call_next):
        response = await call_next(request)
        if request.url.path in ("/", "/index.html", "/styles.css", "/app.js"):
            response.headers["Cache-Control"] = "no-cache"
        return response

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/profiles")
    def get_profiles():
        return profile_store.load_profiles(data_root / "profiles.json")

    @app.get("/api/profile")
    def get_profile():
        return {"profile": current_profile_id()}

    @app.post("/api/profile")
    def post_profile(req: ProfileRequest):
        valid_ids = {profile["id"] for profile in profile_store.load_profiles(data_root / "profiles.json")}
        if req.profile not in valid_ids:
            raise HTTPException(status_code=404, detail=f"No profile '{req.profile}'")
        profile_store.save_current_profile(data_root / "current_profile.json", req.profile)
        return {"profile": req.profile}

    @app.get("/api/wardrobe")
    def get_wardrobe():
        return wardrobe_store.load_wardrobe(profile_dir() / "wardrobe.json")

    @app.patch("/api/wardrobe/{item_id}")
    def patch_wardrobe_item(item_id: int, req: WardrobeItemUpdate):
        # exclude_unset (not exclude_none): a field explicitly sent as null clears it,
        # but a field the client never mentioned is left untouched.
        updates = req.model_dump(exclude_unset=True)
        updated = wardrobe_store.update_item(profile_dir() / "wardrobe.json", item_id, updates)
        if updated is None:
            raise HTTPException(status_code=404, detail=f"No wardrobe item with id {item_id}")
        return updated

    @app.get("/api/settings")
    def get_settings():
        return settings_store.load_settings(profile_dir() / "settings.json")

    @app.post("/api/settings")
    def post_settings(req: SettingsRequest):
        try:
            geo = weather.geocode(req.home_location)
        except weather.WeatherError as error:
            raise HTTPException(status_code=400, detail=str(error))
        return settings_store.save_settings(profile_dir() / "settings.json", geo["name"], geo["lat"], geo["lon"])

    @app.post("/api/questions")
    def post_questions(req: ScenarioRequest):
        items = wardrobe_store.load_wardrobe(profile_dir() / "wardrobe.json")
        history = history_store.load_history(profile_dir() / "history.json")
        try:
            return claude_client.ask_questions(req.scenario, items, history)
        except claude_client.ClaudeCLIError as error:
            raise HTTPException(status_code=502, detail=str(error))

    @app.post("/api/outfits")
    def post_outfits(req: OutfitsRequest):
        items = wardrobe_store.load_wardrobe(profile_dir() / "wardrobe.json")
        history = history_store.load_history(profile_dir() / "history.json")
        weather_payload = None

        if req.needs_weather and req.location and req.date_start and req.date_end:
            try:
                geo = weather.geocode(req.location)
                weather_payload = weather.get_weather_for_range(
                    geo["lat"],
                    geo["lon"],
                    date.fromisoformat(req.date_start),
                    date.fromisoformat(req.date_end),
                    today=date.today(),
                )
            except weather.WeatherError as error:
                weather_payload = {"error": str(error)}
        elif not req.needs_weather:
            settings = settings_store.load_settings(profile_dir() / "settings.json")
            if settings:
                try:
                    today = date.today()
                    weather_payload = weather.get_weather_for_range(
                        settings["lat"], settings["lon"], today, today, today=today
                    )
                except weather.WeatherError:
                    weather_payload = None

        qna = [item.model_dump() for item in req.qna]
        # weather_payload may be {"error": "..."} when the lookup failed; that dict is
        # truthy, so it must never be handed to Claude as if it were real weather data --
        # only a successful, error-free payload gets summarized into the prompt.
        weather_for_prompt = weather_payload if weather_payload and "error" not in weather_payload else None
        try:
            result = claude_client.ask_outfits(
                req.scenario,
                qna,
                weather_for_prompt,
                items,
                history,
                is_trip_like=req.needs_weather,
                trip_start=req.date_start if req.needs_weather else None,
                trip_end=req.date_end if req.needs_weather else None,
            )
        except claude_client.ClaudeCLIError as error:
            raise HTTPException(status_code=502, detail=str(error))

        if len(result["options"]) != 3:
            raise HTTPException(status_code=502, detail="Claude did not return exactly 3 outfit options")

        return {
            "weather": weather_payload,
            "options": result["options"],
            "packing_list": result.get("packing_list") or {"day_plan": [], "extras": []},
        }

    @app.post("/api/select")
    def post_select(req: SelectRequest):
        entry = req.model_dump()
        entry["id"] = uuid.uuid4().hex[:12]
        entry["timestamp"] = datetime.now(timezone.utc).isoformat()
        entry["favorite"] = False
        history_store.append_history(profile_dir() / "history.json", entry)
        return {"ok": True, "entry": entry}

    @app.get("/api/history")
    def get_history():
        return list(reversed(history_store.load_history(profile_dir() / "history.json")))

    @app.post("/api/history/{entry_id}/favorite")
    def post_history_favorite(entry_id: str, req: FavoriteRequest):
        updated = history_store.set_favorite(profile_dir() / "history.json", entry_id, req.favorite)
        if updated is None:
            raise HTTPException(status_code=404, detail=f"No history entry with id '{entry_id}'")
        return updated

    @app.get("/api/favorites")
    def get_favorites():
        history = history_store.load_history(profile_dir() / "history.json")
        return list(reversed([entry for entry in history if entry.get("favorite")]))

    # --- future tasks insert new @app.get/@app.post routes above this line ---

    images_dir = base_dir / "images"
    if images_dir.exists():
        app.mount("/images", StaticFiles(directory=images_dir), name="images")

    frontend_dir = base_dir / "frontend"
    if frontend_dir.exists():
        app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")

    return app


app = create_app(Path(__file__).resolve().parent.parent)
