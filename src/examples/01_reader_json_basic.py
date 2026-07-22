"""Example 1 (reader): read the .mcap file created by the writer example and
deserialize the JSON payloads.

Shows how to:
  - open the file and read the header and the summary section (schemas,
    channels, statistics) without scanning through every message;
  - iterate messages in log_time order with `iter_messages`;
  - manually decode each message with `json.loads`, since here the channels
    have no schema attached (see example 2 for reading with JSON Schema).

Usage:
    uv run src/examples/01_reader_json_basic.py
"""

import json
from pathlib import Path

from mcap.reader import make_reader

INPUT_PATH = Path(__file__).parent.parent.parent / "data" / "01_iot_json_basic.mcap"


def main() -> None:
    """Read the .mcap file produced by the writer example and print its summary and messages.

    :raises SystemExit: If the input .mcap file does not exist yet.
    :return: None.
    """
    if not INPUT_PATH.exists():
        raise SystemExit(
            f"File not found: {INPUT_PATH}. Run src/examples/01_writer_json_basic.py first."
        )

    with open(INPUT_PATH, "rb") as f:
        # Wrap the binary file in an MCAP reader.
        reader = make_reader(f)

        # Read the summary section (channels, schemas, statistics) using the file's
        # index, without scanning through every message.
        summary = reader.get_summary()
        if summary is not None:
            print("=== Summary ===")
            print(f"channels: {len(summary.channels)}")
            print(f"schemas:  {len(summary.schemas)}")
            print(f"messages: {summary.statistics.message_count}")
            # Per-channel breakdown: look up each channel's message count from the
            # summary statistics (indexed by channel id, not by topic name).
            for channel in summary.channels.values():
                count = summary.statistics.channel_message_counts.get(channel.id, 0)
                print(f"  - {channel.topic}: {count} messages ({channel.message_encoding})")
            print()

        print("=== Messages (ordered by log_time) ===")
        # Iterate every message across all channels, in log_time order.
        for schema, channel, message in reader.iter_messages():
            # No schema is attached to these channels, so decoding is a plain json.loads.
            payload = json.loads(message.data)
            print(f"[{message.log_time}] {channel.topic} -> {payload}")


if __name__ == "__main__":
    main()
