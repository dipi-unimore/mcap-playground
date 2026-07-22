"""Example 2 (writer): create an .mcap file with JSON messages described by a
JSON Schema per channel.

Compared to example 1, here we:
  - register a schema (encoding "jsonschema") for each topic with
    `writer.register_schema`, and attach it to the channel via
    `writer.register_channel(..., schema_id=...)`;
  - validate every payload with the `jsonschema` library BEFORE writing it,
    so malformed data is rejected immediately instead of ending up in the
    file.

This is the main advantage over the "plain" JSON of example 1: the schema is
embedded in the file itself (a reader can retrieve it without needing
external documentation, see the reader example below) and can be used to
validate data both when writing and when reading.

Usage:
    uv run src/examples/02_writer_json_schema.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import jsonschema
from mcap.well_known import MessageEncoding, SchemaEncoding
from mcap.writer import Writer

from common.iot_sensors import TEMPERATURE_TOPIC, generate_readings
from common.schemas import SCHEMAS_BY_TOPIC

OUTPUT_PATH = Path(__file__).parent.parent.parent / "data" / "02_iot_json_schema.mcap"

# Payload intentionally not compliant with the schema (value is a string
# instead of a number), to show how validation catches it before it gets
# written to the file.
INVALID_READING_PAYLOAD = {
    "device_id": "temp-sensor-01",
    "location": "server-room",
    "value": "not-a-number",
    "unit": "C",
}


def validate_and_write(
    writer: Writer,
    channel_ids: dict[str, int],
    topic: str,
    timestamp_ns: int,
    payload: dict,
) -> bool:
    """Validate a payload against its topic's JSON Schema and, if valid, append it to the writer.

    On validation failure, the payload is not written and a ``[REJECTED]`` line is printed
    instead, describing why ``jsonschema`` rejected it.

    :param writer: Open MCAP writer the message is appended to when validation succeeds.
    :param channel_ids: Mapping from topic to the channel id registered for it.
    :param topic: Topic the payload belongs to; used to look up its schema in
        :data:`SCHEMAS_BY_TOPIC` and its channel id in ``channel_ids``.
    :param timestamp_ns: Timestamp, in nanoseconds, used for both ``log_time`` and
        ``publish_time``.
    :param payload: JSON-serializable payload to validate and write.
    :return: True if the payload was valid and written, False if it was rejected.
    """
    # Look up the JSON Schema registered for this topic and validate the payload
    # against it BEFORE writing anything to the file.
    _, schema = SCHEMAS_BY_TOPIC[topic]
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
    """Register a JSON Schema per topic, then validate and write synthetic IoT readings,
    demonstrating that an intentionally invalid message is rejected instead of being written.

    :return: None.
    """
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT_PATH, "wb") as f:
        # Create the MCAP writer bound to the output file handle.
        writer = Writer(f)
        # Start the MCAP stream (writes the header record).
        writer.start(profile="", library="mcap-playground")

        # Register a JSON Schema and a channel for each topic.
        schema_ids: dict[str, int] = {}
        channel_ids: dict[str, int] = {}
        for topic, (schema_name, schema) in SCHEMAS_BY_TOPIC.items():
            # Register the JSON Schema document; returns the schema_id used to attach
            # it to one or more channels.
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
            if validate_and_write(writer, channel_ids, reading.topic, reading.timestamp_ns, reading.payload):
                written += 1
            else:
                rejected += 1

        # Also try to write an invalid message: it gets blocked by
        # validation instead of silently corrupting the file. Its timestamp is placed
        # 5s after the last generated reading, so it sorts after them in log_time order.
        last_timestamp_ns = readings[-1].timestamp_ns + 5_000_000_000
        if validate_and_write(writer, channel_ids, TEMPERATURE_TOPIC, last_timestamp_ns, INVALID_READING_PAYLOAD):
            written += 1
        else:
            rejected += 1

        # Finalize the MCAP file (writes summary/index records and footer).
        writer.finish()

    print(f"\nWrote {written} valid messages, rejected {rejected}.")
    print(f"File created: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
