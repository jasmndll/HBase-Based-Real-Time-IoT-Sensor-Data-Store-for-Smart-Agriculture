#!/usr/bin/env python3
"""Hadoop Streaming Reducer: computes per-sensor daily avg temperature, humidity, and gas_ppm."""
import sys

current_key = None
count = 0
sum_t = 0.0
sum_h = 0.0
sum_g = 0.0

def emit(key, cnt, st, sh, sg):
    if key is not None and cnt > 0:
        sensor_id, event_date = key
        print(f"{sensor_id}\t{event_date}\t{cnt}\t{st/cnt:.2f}\t{sh/cnt:.2f}\t{sg/cnt:.2f}")

for line in sys.stdin:
    line = line.rstrip("\n")
    if not line:
        continue
    parts = line.split("\t")
    if len(parts) != 5:
        continue
    key = (parts[0], parts[1])
    t = float(parts[2])
    h = float(parts[3])
    g = float(parts[4])

    if key == current_key:
        count += 1
        sum_t += t
        sum_h += h
        sum_g += g
    else:
        emit(current_key, count, sum_t, sum_h, sum_g)
        current_key = key
        count = 1
        sum_t = t
        sum_h = h
        sum_g = g

emit(current_key, count, sum_t, sum_h, sum_g)
