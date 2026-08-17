QUESTIONS_SCHEMA = {
    "type": "object",
    "properties": {
        "needs_weather": {"type": "boolean"},
        "location_prompt": {"type": ["string", "null"]},
        "date_prompt": {"type": ["string", "null"]},
        "questions": {"type": "array", "items": {"type": "string"}, "maxItems": 4},
    },
    "required": ["needs_weather", "location_prompt", "date_prompt", "questions"],
}

_DAY_OUTFIT_SCHEMA = {
    "type": "object",
    "properties": {
        "day": {"type": "string"},
        "items": {"type": "array", "items": {"type": "integer"}, "minItems": 2},
        "generic_items": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["day", "items", "generic_items"],
}

OUTFITS_SCHEMA = {
    "type": "object",
    "properties": {
        "options": {
            "type": "array",
            "minItems": 3,
            "maxItems": 3,
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    # minItems: 2 -- a real outfit is at least a top half + a bottom half, never
                    # a single garment on its own.
                    "items": {"type": "array", "items": {"type": "integer"}, "minItems": 2},
                    "generic_items": {"type": "array", "items": {"type": "string"}},
                    "rationale": {"type": "string"},
                    "weather_fit": {"type": ["string", "null"]},
                    "occasion_fit": {"type": "string"},
                },
                "required": ["id", "items", "generic_items", "rationale", "weather_fit", "occasion_fit"],
            },
        },
        "packing_list": {
            "type": "object",
            "properties": {
                "day_plan": {"type": "array", "items": _DAY_OUTFIT_SCHEMA},
                "extras": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["day_plan", "extras"],
        },
    },
    "required": ["options", "packing_list"],
}
