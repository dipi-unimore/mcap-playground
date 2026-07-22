"""Simulated readings generator for an IoT building-monitoring scenario.

Three sensors publish on three distinct topics:
  - /iot/sensors/temperature
  - /iot/sensors/humidity
  - /iot/sensors/motion

This module is shared by the writer examples (with and without JSON Schema)
so that the generated data is identical and the two approaches are directly
comparable.
"""

import random
import time
from dataclasses import dataclass
from typing import Iterator

TEMPERATURE_TOPIC = "/iot/sensors/temperature"
HUMIDITY_TOPIC = "/iot/sensors/humidity"
MOTION_TOPIC = "/iot/sensors/motion"


@dataclass(frozen=True)
class SensorReading:
    topic: str
    timestamp_ns: int
    payload: dict


def generate_readings(
    count: int = 20, interval_s: float = 5.0, seed: int = 42
) -> Iterator[SensorReading]:
    """Simulate sampling cycles for the temperature, humidity and motion sensors, with
    increasing timestamps spaced by ``interval_s``.

    :param count: Number of sampling cycles to generate.
    :param interval_s: Interval, in seconds, between two consecutive sampling cycles.
    :param seed: Seed for the pseudo-random number generator, so runs are reproducible.
    :return: An iterator of :class:`SensorReading`, one per topic per sampling cycle (motion
        readings are emitted only on some cycles, with 20% probability).
    """
    # Seeded RNG so consecutive runs (writer with/without schema) generate the exact
    # same sequence of values, making the .mcap files directly comparable.
    rng = random.Random(seed)
    # All timestamps are derived from this single start time, `interval_ns` apart.
    start_ns = time.time_ns()
    interval_ns = int(interval_s * 1_000_000_000)
    # Starting point for the random walk below (each cycle drifts from the previous value,
    # instead of being fully random, so the series looks like a real sensor).
    temperature_c = 21.0
    humidity_pct = 45.0

    for i in range(count):
        # Shared timestamp for every reading emitted in this sampling cycle.
        timestamp_ns = start_ns + i * interval_ns

        # Random walk step: drift the temperature by a small random delta and emit it.
        temperature_c += rng.uniform(-0.3, 0.3)
        yield SensorReading(
            topic=TEMPERATURE_TOPIC,
            timestamp_ns=timestamp_ns,
            payload={
                "device_id": "temp-sensor-01",
                "location": "server-room",
                "value": round(temperature_c, 2),
                "unit": "C",
            },
        )

        # Random walk step: drift the humidity by a small random delta and emit it.
        humidity_pct += rng.uniform(-1.0, 1.0)
        yield SensorReading(
            topic=HUMIDITY_TOPIC,
            timestamp_ns=timestamp_ns,
            payload={
                "device_id": "hum-sensor-01",
                "location": "server-room",
                "value": round(humidity_pct, 2),
                "unit": "%RH",
            },
        )

        # Motion is sparse rather than continuous: only emit a reading on ~20% of
        # cycles, and only a "detected" event (no "no motion" reading is produced).
        if rng.random() < 0.2:
            yield SensorReading(
                topic=MOTION_TOPIC,
                timestamp_ns=timestamp_ns,
                payload={
                    "device_id": "motion-sensor-01",
                    "location": "entrance",
                    "motion_detected": True,
                },
            )
