"""JSON Schemas for the payloads published on the IoT scenario topics.

Each schema describes the expected structure of messages on an MCAP channel
and is used both when writing (to validate data before saving it) and when
reading (to validate/document the data loaded from the .mcap file).
"""

from common.iot_sensors import HUMIDITY_TOPIC, MOTION_TOPIC, TEMPERATURE_TOPIC

# JSON Schema (draft 2020-12) for temperature readings: value is bounded to a
# plausible sensor range and "additionalProperties": False rejects any unexpected field.
TEMPERATURE_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "TemperatureReading",
    "type": "object",
    "properties": {
        "device_id": {"type": "string"},
        "location": {"type": "string"},
        "value": {"type": "number", "minimum": -40, "maximum": 85},
        "unit": {"type": "string", "enum": ["C", "F"]},
    },
    "required": ["device_id", "location", "value", "unit"],
    "additionalProperties": False,
}

# JSON Schema for humidity readings: value is bounded to a 0-100% range.
HUMIDITY_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "HumidityReading",
    "type": "object",
    "properties": {
        "device_id": {"type": "string"},
        "location": {"type": "string"},
        "value": {"type": "number", "minimum": 0, "maximum": 100},
        "unit": {"type": "string", "enum": ["%RH"]},
    },
    "required": ["device_id", "location", "value", "unit"],
    "additionalProperties": False,
}

# JSON Schema for motion readings: simpler payload, no numeric range to validate.
MOTION_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "MotionReading",
    "type": "object",
    "properties": {
        "device_id": {"type": "string"},
        "location": {"type": "string"},
        "motion_detected": {"type": "boolean"},
    },
    "required": ["device_id", "location", "motion_detected"],
    "additionalProperties": False,
}

# Maps each topic to its schema, so writers and readers can iterate over the
# same mapping instead of repeating if/elif chains on the topic name.
SCHEMAS_BY_TOPIC = {
    TEMPERATURE_TOPIC: ("iot_msgs/Temperature", TEMPERATURE_SCHEMA),
    HUMIDITY_TOPIC: ("iot_msgs/Humidity", HUMIDITY_SCHEMA),
    MOTION_TOPIC: ("iot_msgs/Motion", MOTION_SCHEMA),
}
