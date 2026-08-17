import json
import shutil
import subprocess
from datetime import date

from . import history_store, schemas, wardrobe_store, weather as weather_module


class ClaudeCLIError(Exception):
    pass


def _run_claude(executable: str, prompt: str, schema: dict, timeout: int) -> dict:
    proc = subprocess.run(
        [executable, "-p", prompt, "--output-format", "json", "--json-schema", json.dumps(schema), "--allowedTools", ""],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if proc.returncode != 0:
        raise ClaudeCLIError(f"claude exited {proc.returncode}: {proc.stderr.strip()}")
    envelope = json.loads(proc.stdout)
    if envelope.get("is_error"):
        raise ClaudeCLIError(str(envelope.get("result", "unknown Claude CLI error")))
    return json.loads(envelope["result"])


def call_claude(prompt: str, schema: dict, timeout: int = 120) -> dict:
    # Resolve the executable once via shutil.which, not a bare "claude" string: on Windows,
    # subprocess.run's PATH resolution (unlike a real shell) does not consult PATHEXT, so an
    # npm-global install's claude.cmd would silently fail to launch. shutil.which does consult
    # PATHEXT and will find claude.cmd/.exe/.bat as appropriate for the platform.
    executable = shutil.which("claude")
    if executable is None:
        raise ClaudeCLIError("claude CLI not found on PATH")
    try:
        return _run_claude(executable, prompt, schema, timeout)
    except (subprocess.TimeoutExpired, ClaudeCLIError, json.JSONDecodeError, KeyError, OSError) as first_error:
        try:
            return _run_claude(executable, prompt, schema, timeout)
        except (subprocess.TimeoutExpired, ClaudeCLIError, json.JSONDecodeError, KeyError, OSError) as second_error:
            raise ClaudeCLIError(
                f"Claude CLI failed twice: first={first_error!r}, second={second_error!r}"
            ) from second_error


def build_questions_prompt(scenario: str, wardrobe_summary: str, history_summary: str) -> str:
    return (
        "You are a personal styling assistant helping pick an outfit from the user's real wardrobe.\n\n"
        f"Wardrobe on hand (by category):\n{wardrobe_summary}\n\n"
        f"Recent past choices (most recent last):\n{history_summary}\n\n"
        f"Scenario the user described:\n{scenario}\n\n"
        "Decide what, if anything, you need to ask before suggesting outfits. Ask at most 4 questions "
        "total. If the scenario is a trip, appointment, or event where weather at a specific place and "
        "time would change what to wear, set needs_weather to true and fill in location_prompt (a short "
        "question asking where) and date_prompt (a short question asking which dates) -- these two count "
        "toward your 4-question budget. Put any other clarifying questions (formality, indoor/outdoor, "
        "laundry status, etc.) in the questions array. If the scenario is ordinary day-to-day dressing "
        "and no real ambiguity remains, return needs_weather=false, both prompts null, and an empty "
        "questions array."
    )


def _describe_trip_length(trip_start: str | None, trip_end: str | None) -> str:
    if not trip_start or not trip_end:
        return "This is a multi-day trip (exact dates unknown)."
    try:
        start = date.fromisoformat(trip_start)
        end = date.fromisoformat(trip_end)
        days = (end - start).days + 1
    except ValueError:
        return f"This is a trip from {trip_start} to {trip_end}."
    return f"This trip spans {days} day{'s' if days != 1 else ''}, from {trip_start} to {trip_end}."


def build_outfits_prompt(
    scenario: str,
    qna: list[dict],
    weather: dict | None,
    wardrobe_items: list[dict],
    history_summary: str,
    is_trip_like: bool = False,
    trip_start: str | None = None,
    trip_end: str | None = None,
) -> str:
    qna_text = "\n".join(f"Q: {item['question']}\nA: {item['answer']}" for item in qna) or "(none)"
    weather_text = weather_module.summarize_for_prompt(weather) if weather else "(no weather data available)"
    items_text = "\n".join(
        f"id={item['id']} | {item['category']} | {item.get('color') or 'unknown color'} | "
        f"{item.get('brand') or 'unknown brand'} | {item.get('fit_notes') or ''}"
        for item in wardrobe_items
    )
    if is_trip_like:
        packing_instruction = (
            f"{_describe_trip_length(trip_start, trip_end)} Also return a packing_list object with:\n"
            "- day_plan: one entry per day (split into more entries if the scenario or clarifying "
            "answers mention distinct events on the same day, e.g. 'Day 2 - conference' and "
            "'Day 2 - dinner'). Each entry needs a short day label, the wardrobe item ids that make "
            "up that FULL day's outfit (same rule as above: a complete top+bottom look, never a "
            "single garment), and any generic items that day's look needs.\n"
            "- extras: a flat list of non-outfit items to pack (toiletries, chargers, documents, "
            "adapters), naming quantities in the text where it matters (e.g. 'socks (3 pairs)').\n"
            "Reuse real wardrobe items across multiple days where reasonable -- the traveler owns one "
            "of each real item, not a fresh copy per day, so the same blazer or pants can reappear."
        )
    else:
        packing_instruction = "This is not a trip: return packing_list with an empty day_plan and empty extras."
    return (
        "You are a personal styling assistant. Suggest outfits using ONLY the real wardrobe items listed "
        "below by their id -- never invent an id. You may also suggest generic items (e.g. shoes, "
        "outerwear, accessories) as plain text when the wardrobe has no cataloged item for a category the "
        "outfit needs.\n\n"
        f"Wardrobe items:\n{items_text}\n\n"
        f"Scenario:\n{scenario}\n\n"
        f"Clarifying answers:\n{qna_text}\n\n"
        f"Weather:\n{weather_text}\n\n"
        f"Recent past choices (most recent last):\n{history_summary}\n\n"
        "Return exactly 3 distinct outfit options. Each option MUST be a complete, wearable outfit -- "
        "cover both the top half and bottom half of the body (e.g. a blouse/top WITH pants), optionally "
        "layered with a blazer. Never return a single garment by itself as a full option. For each, list "
        "the wardrobe item ids used, any generic items as short text, a one-sentence rationale, how it "
        "suits the weather (or null if no weather data), and how it suits the occasion.\n\n"
        f"{packing_instruction}"
    )


def ask_questions(scenario: str, wardrobe_items: list[dict], history: list[dict]) -> dict:
    prompt = build_questions_prompt(
        scenario, wardrobe_store.category_summary(wardrobe_items), history_store.recent_history_summary(history)
    )
    return call_claude(prompt, schemas.QUESTIONS_SCHEMA)


def ask_outfits(
    scenario: str,
    qna: list[dict],
    weather: dict | None,
    wardrobe_items: list[dict],
    history: list[dict],
    is_trip_like: bool = False,
    trip_start: str | None = None,
    trip_end: str | None = None,
) -> dict:
    prompt = build_outfits_prompt(
        scenario,
        qna,
        weather,
        wardrobe_items,
        history_store.recent_history_summary(history),
        is_trip_like,
        trip_start,
        trip_end,
    )
    return call_claude(prompt, schemas.OUTFITS_SCHEMA)
