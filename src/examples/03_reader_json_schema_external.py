"""Example 3 (reader): read the .mcap file created by the writer example,
retrieving the JSON schema directly from the file to validate messages.

The writer (03_writer_json_schema_external.py) loaded its schemas from
external `.json` files under `schemas/`. This reader does NOT touch that
directory at all: exactly like example 2, the schema is self-contained in
the .mcap file (Schema record, encoding "jsonschema") and is read once per
channel from the file's summary section, then used to validate every
decoded message. This proves that once a schema is registered at write
time, the .mcap file is fully portable regardless of where the schema
originally came from (a Python dict or an external file).

Usage:
    uv run src/examples/03_reader_json_schema_external.py
"""

import json
from pathlib import Path

import jsonschema
from mcap.reader import make_reader
from mcap.well_known import SchemaEncoding

INPUT_PATH = Path(__file__).parent.parent.parent / "data" / "03_iot_json_schema_external.mcap"


def main() -> None:
    """Read the .mcap file produced by the writer example, retrieving the schemas from the
    file's summary section (never from the external ``schemas/`` files) and using them to
    validate every decoded message.

    :raises SystemExit: If the input .mcap file does not exist yet, or has no summary section.
    :return: None.
    """
    if not INPUT_PATH.exists():
        raise SystemExit(
            f"File not found: {INPUT_PATH}. Run src/examples/03_writer_json_schema_external.py first."
        )

    with open(INPUT_PATH, "rb") as f:
        # Wrap the binary file in an MCAP reader.
        reader = make_reader(f)

        # Read the summary section, which contains every schema the writer registered
        # (regardless of whether it came from a Python dict or an external .json file).
        summary = reader.get_summary()
        if summary is None:
            raise SystemExit("The file does not contain a summary section.")

        print("=== Schemas found in the file (no access to schemas/ needed) ===")
        schemas_by_id: dict[int, dict] = {}
        # Decode each JSON Schema found in the summary, indexed by schema id so it can
        # be looked up per-channel while iterating messages below.
        for schema in summary.schemas.values():
            if schema.encoding != SchemaEncoding.JSONSchema:
                continue
            schema_dict = json.loads(schema.data)
            schemas_by_id[schema.id] = schema_dict
            print(f"- {schema.name} (id={schema.id})")
            print(f"  required fields: {schema_dict.get('required')}")
        print()

        print("=== Messages (validated against the channel schema) ===")
        valid_count, invalid_count = 0, 0
        # Iterate every message across all channels, in log_time order.
        for schema, channel, message in reader.iter_messages():
            # Decode the raw JSON payload, then fetch the schema registered for the
            # message's channel (looked up by schema_id, not by topic).
            payload = json.loads(message.data)
            channel_schema = schemas_by_id.get(channel.schema_id)

            # Re-validate the payload against the schema retrieved from the file itself.
            status = "OK"
            if channel_schema is not None:
                try:
                    jsonschema.validate(payload, channel_schema)
                except jsonschema.ValidationError as exc:
                    status = f"INVALID ({exc.message})"

            if status == "OK":
                valid_count += 1
            else:
                invalid_count += 1

            print(f"[{message.log_time}] {channel.topic} -> {payload} [{status}]")

        print(f"\nValid messages: {valid_count}, invalid: {invalid_count}")


if __name__ == "__main__":
    main()
