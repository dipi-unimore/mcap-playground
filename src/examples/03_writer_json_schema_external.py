"""Example 3 (writer): create an .mcap file with JSON messages described by
JSON Schemas loaded from external files, one per topic.

Compared to example 2, here the schemas are not Python dicts hardcoded in
`common/schemas.py`, but standalone `.json` documents under `schemas/`,
loaded from disk at runtime with `json.load`. This makes the schemas
editable and versionable independently of the code, and shareable with
other tools that consume plain JSON Schema files.

Once loaded, everything else works exactly like example 2:
  - register a schema (encoding "jsonschema") for each topic with
    `writer.register_schema`, and attach it to the channel via
    `writer.register_channel(..., schema_id=...)`;
  - validate every payload with the `jsonschema` library BEFORE writing it,
    so malformed data is rejected immediately instead of ending up in the
    file.

See the paired reader example to confirm that, once written, the schema is
fully embedded in the .mcap file: reading it back does NOT require access to
the `schemas/` directory (see 03_reader_json_schema_external.py).

Usage:
    uv run src/examples/03_writer_json_schema_external.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import jsonschema
from mcap.well_known import MessageEncoding, SchemaEncoding
from mcap.writer import Writer

from common.iot_sensors import (
    HUMIDITY_TOPIC,
    MOTION_TOPIC,
    TEMPERATURE_TOPIC,
    generate_readings,
)

# Directory holding the external JSON Schema documents, one per topic.
SCHEMAS_DIR = Path(__file__).parent.parent / "schemas"
# Destination .mcap file, written under the repo's `data/` directory.
OUTPUT_PATH = Path(__file__).parent.parent.parent / "data" / "03_iot_json_schema_external.mcap"

# Maps each topic to the schema name to register and the external file that
# holds its JSON Schema definition.
SCHEMA_FILES_BY_TOPIC = {
    TEMPERATURE_TOPIC: ("iot_msgs/Temperature", "temperature.schema.json"),
    HUMIDITY_TOPIC: ("iot_msgs/Humidity", "humidity.schema.json"),
    MOTION_TOPIC: ("iot_msgs/Motion", "motion.schema.json"),
}

# Payload intentionally not compliant with the schema (value is a string
# instead of a number), to show how validation catches it before it gets
# written to the file.
INVALID_READING_PAYLOAD = {
    "device_id": "temp-sensor-01",
    "location": "server-room",
    "value": "not-a-number",
    "unit": "C",
}


def load_schema(filename: str) -> dict:
    """Load a single JSON Schema document from the ``schemas/`` directory.

    :param filename: Name of the schema file to load, relative to :data:`SCHEMAS_DIR`.
    :return: The parsed JSON Schema as a dict.
    """
    # Read and parse the external JSON Schema document (plain json.load, no MCAP
    # involvement yet: registering it happens later, in main()).
    with open(SCHEMAS_DIR / filename, "r", encoding="utf-8") as f:
        return json.load(f)


def load_all_schemas() -> dict[str, tuple[str, dict]]:
    """Load every schema declared in :data:`SCHEMA_FILES_BY_TOPIC` from its external file.

    Loading happens before the writer is opened, so a malformed schema file fails fast.

    :return: Mapping from topic to ``(schema_name, schema)``, mirroring the shape of
        :data:`common.schemas.SCHEMAS_BY_TOPIC` but sourced from ``schemas/*.json``.
    """
    return {
        topic: (schema_name, load_schema(filename))
        for topic, (schema_name, filename) in SCHEMA_FILES_BY_TOPIC.items()
    }


def validate_and_write(
    writer: Writer,
    channel_ids: dict[str, int],
    schemas_by_topic: dict[str, tuple[str, dict]],
    topic: str,
    timestamp_ns: int,
    payload: dict,
) -> bool:
    """Validate a payload against its topic's JSON Schema and, if valid, append it to the writer.

    On validation failure, the payload is not written and a ``[REJECTED]`` line is printed
    instead, describing why ``jsonschema`` rejected it.

    :param writer: Open MCAP writer the message is appended to when validation succeeds.
    :param channel_ids: Mapping from topic to the channel id registered for it.
    :param schemas_by_topic: Mapping from topic to ``(schema_name, schema)``, as returned by
        :func:`load_all_schemas`.
    :param topic: Topic the payload belongs to; used to look up its schema and channel id.
    :param timestamp_ns: Timestamp, in nanoseconds, used for both ``log_time`` and
        ``publish_time``.
    :param payload: JSON-serializable payload to validate and write.
    :return: True if the payload was valid and written, False if it was rejected.
    """
    # Look up the schema loaded for this topic and validate the payload against it
    # BEFORE writing anything to the file.
    _, schema = schemas_by_topic[topic]
    try:
        jsonschema.validate(payload, schema)
    except jsonschema.ValidationError as exc:
        print(f"[REJECTED] {topic}: {exc.message}")
        return False
    # Append the validated message to its channel, with log/publish timestamps.
    writer.add_message(
        channel_id=channel_ids[topic],
        log_time=timestamp_ns,
        publish_time=timestamp_ns,
        data=json.dumps(payload).encode("utf-8"),
    )
    return True


def main() -> None:
    """Load JSON Schemas from external files, register one per topic, then validate and write
    synthetic IoT readings, demonstrating that an intentionally invalid message is rejected
    instead of being written.

    :return: None.
    """
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    # Load every schema from schemas/*.json up front, before touching the writer.
    schemas_by_topic = load_all_schemas()

    with open(OUTPUT_PATH, "wb") as f:
        # Create the MCAP writer bound to the output file handle.
        writer = Writer(f)
        # Start the MCAP stream (writes the header record).
        writer.start(profile="", library="mcap-playground")

        # Register a JSON Schema and a channel for each topic.
        schema_ids: dict[str, int] = {}
        channel_ids: dict[str, int] = {}
        for topic, (schema_name, schema) in schemas_by_topic.items():
            # Register the JSON Schema (loaded from schemas/*.json above); returns the
            # schema_id used to attach it to one or more channels.
            schema_ids[topic] = writer.register_schema(
                name=schema_name,
                encoding=SchemaEncoding.JSONSchema,
                data=json.dumps(schema).encode("utf-8"),
            )
            # Register the channel for this topic, attaching the schema via schema_id.
            channel_ids[topic] = writer.register_channel(
                topic=topic,
                message_encoding=MessageEncoding.JSON,
                schema_id=schema_ids[topic],
            )

        # Running totals used only for the final summary print.
        written, rejected = 0, 0
        # Generate 20 synthetic IoT sensor readings, 5 seconds apart (see
        # common/iot_sensors.py for how each value is simulated).
        readings = list(generate_readings(count=20, interval_s=5.0))
        for reading in readings:
            if validate_and_write(
                writer, channel_ids, schemas_by_topic, reading.topic, reading.timestamp_ns, reading.payload
            ):
                written += 1
            else:
                rejected += 1

        # Also try to write an invalid message: it gets blocked by
        # validation instead of silently corrupting the file. Its timestamp is placed
        # 5s after the last generated reading, so it sorts after them in log_time order.
        last_timestamp_ns = readings[-1].timestamp_ns + 5_000_000_000
        if validate_and_write(
            writer, channel_ids, schemas_by_topic, TEMPERATURE_TOPIC, last_timestamp_ns, INVALID_READING_PAYLOAD
        ):
            written += 1
        else:
            rejected += 1

        # Finalize the MCAP file (writes summary/index records and footer).
        writer.finish()

    print(f"\nWrote {written} valid messages, rejected {rejected}.")
    print(f"Schemas loaded from: {SCHEMAS_DIR}")
    print(f"File created: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
