"""
LLM tool definitions (OpenAI-compatible function-calling schema).

These are the only tools the LLM can call. All return values come from
backend state — the LLM never fabricates parking data.
"""

PARKING_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_lot_status",
            "description": (
                "Get the current status of a specific parking lot, including "
                "occupancy, queue length, traffic, and all three model prices."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "lot_id": {
                        "type": "string",
                        "description": "The unique lot identifier (e.g. 'BHMBCCMKT01')",
                    }
                },
                "required": ["lot_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_nearby_lots",
            "description": (
                "Get all parking lots within a specified radius of a location, "
                "with their current prices and occupancy."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "latitude":  {"type": "number", "description": "User latitude"},
                    "longitude": {"type": "number", "description": "User longitude"},
                    "radius_km": {"type": "number", "description": "Search radius in km (default 2.0)"},
                },
                "required": ["latitude", "longitude"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "recommend_parking",
            "description": (
                "Recommend the best parking lot for a user based on their location "
                "and preference mode. Returns the top recommendation with a score "
                "and structured reason codes."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "latitude":  {"type": "number"},
                    "longitude": {"type": "number"},
                    "mode": {
                        "type": "string",
                        "enum": ["cheapest", "closest", "best_value", "most_available"],
                        "description": "Preference mode for ranking lots",
                    },
                    "radius_km": {"type": "number", "description": "Search radius in km"},
                },
                "required": ["latitude", "longitude"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compare_lots",
            "description": "Compare two or more parking lots side by side.",
            "parameters": {
                "type": "object",
                "properties": {
                    "lot_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of lot IDs to compare (2–5 lots)",
                    }
                },
                "required": ["lot_ids"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_current_price",
            "description": "Get the current pricing for a specific lot from all three models.",
            "parameters": {
                "type": "object",
                "properties": {
                    "lot_id": {"type": "string"}
                },
                "required": ["lot_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "explain_price",
            "description": (
                "Get a detailed breakdown of why a specific lot has its current price. "
                "Returns demand components, competitor context, and rerouting info."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "lot_id": {"type": "string"}
                },
                "required": ["lot_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "find_cheapest_parking",
            "description": "Find the cheapest available parking lot within a radius.",
            "parameters": {
                "type": "object",
                "properties": {
                    "latitude":  {"type": "number"},
                    "longitude": {"type": "number"},
                    "radius_km": {"type": "number"},
                },
                "required": ["latitude", "longitude"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "find_closest_parking",
            "description": "Find the closest available parking lot to the user's location.",
            "parameters": {
                "type": "object",
                "properties": {
                    "latitude":  {"type": "number"},
                    "longitude": {"type": "number"},
                    "radius_km": {"type": "number"},
                },
                "required": ["latitude", "longitude"],
            },
        },
    },
]
