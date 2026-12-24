#!/usr/bin/env python3
"""Hadoop Streaming Mapper: emits (sensor_id, event_date) -> (temp, hum, gas) excluding dropouts."""
import sys

for line in sys.stdin:
    line = line.rstrip("\n")
    if not line:
        continue
    parts = line.split("\t")
    if len(parts) != 13:
        continue
    # Cols: 1=event_date, 3=sensor_id, 5=temp, 6=hum, 7=gas, 11=sensor_dropout
    if parts[11] == "true":
        continue
    print(f"{parts[3]}\t{parts[1]}\t{parts[5]}\t{parts[6]}\t{parts[7]}")
