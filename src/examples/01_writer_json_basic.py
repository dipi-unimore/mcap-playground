"""Example 1 (writer): create an .mcap file writing "plain" JSON messages.

Here we don't define any schema: each channel is registered with
`schema_id=0` and payloads are simply serialized with `json.dumps`. This is
the fastest way to start using MCAP, useful for prototyping, but it gives no
guarantee about the structure of the data written (see example 2 for a
comparison with JSON Schema).

Usage:
    uv run src/examples/01_writer_json_basic.py
"""

import json
import sys
from pathlib import Path

# Make `src/` importable so `common` can be resolved when this script is
# run directly (not as part of an installed package).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcap.writer import Writer

from common.iot_sensors import generate_readings

# Destination .mcap file, written under the repo's `data/` directory.
OUTPUT_PATH = Path(__file__).parent.parent.parent / "data" / "01_iot_json_basic.mcap"


def main() -> None:
    """Generate synthetic IoT readings and write them to an .mcap file with no schema attached.

    :return: None.
    """
    # Ensure the output directory exists before writing the file.
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT_PATH, "wb") as f:
        # Create the MCAP writer bound to the output file handle.
        writer = Writer(f)
        # Start the MCAP stream (writes the header record).
        writer.start(profile="", library="mcap-playground")

        # One JSON channel per topic, with no schema attached (schema_id=0).
        # Maps topic name -> channel_id so each topic is registered only once.
        channel_ids: dict[str, int] = {}

        # Running total of written messages, used only for the final summary print.
        message_count = 0
        # Generate 20 synthetic IoT sensor readings, 5 seconds apart (see
        # common/iot_sensors.py for how each value is simulated).
        for reading in generate_readings(count=20, interval_s=5.0):
            if reading.topic not in channel_ids:
                # Register a new channel the first time we see its topic.
                channel_ids[reading.topic] = writer.register_channel(
                    topic=reading.topic,
                    message_encoding="json",
                    schema_id=0,
                )

            # Serialize the reading payload as JSON bytes.
            data = json.dumps(reading.payload).encode("utf-8")
            
            # Append the message to its channel with log/publish timestamps.
            writer.add_message(
                channel_id=channel_ids[reading.topic],
                log_time=reading.timestamp_ns,
                publish_time=reading.timestamp_ns,
                data=data,
            )
            message_count += 1

        # Finalize the MCAP file (writes summary/index records and footer).
        writer.finish()

    print(f"Wrote {message_count} messages across {len(channel_ids)} channels.")
    print(f"File created: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
