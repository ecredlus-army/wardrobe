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
                    "items": {"type": "array", "items": {"type": "integer"}},
                    "generic_items": {"type": "array", "items": {"type": "string"}},
                    "rationale": {"type": "string"},
                    "weather_fit": {"type": ["string", "null"]},
                    "occasion_fit": {"type": "string"},
                },
                "required": ["id", "items", "generic_items", "rationale", "weather_fit", "occasion_fit"],
            },
        },
        "packing_list": {
            "type": "array",
            "items": {"type": "string"},
        },
    },
    "required": ["options", "packing_list"],
}
