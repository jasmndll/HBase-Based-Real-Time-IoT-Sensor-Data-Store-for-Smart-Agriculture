#!/usr/bin/env python3
"""
Phase 7: Benchmark Chart Generator
Reads benchmark-results/benchmark_results.csv and produces PNG charts with:
- Y-axis starting at 0
- Min/Max error bars across the 5 repeats
- Environment subtitle: "HBase 2.1.2, standalone, single node, local filesystem"
"""
import csv
import os
import sys

try:
    import matplotlib.pyplot as plt
except ImportError:
    print("matplotlib not installed. Install with: pip3 install matplotlib", file=sys.stderr)
    sys.exit(1)

CSV_PATH = os.path.join("benchmark-results", "benchmark_results.csv")
OUT_DIR = "benchmark-results"
SUBTITLE = "HBase 2.1.2, standalone, single node, local filesystem (median & min/max of 5 runs)"


def load_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def yerr_minmax(rows, med_col, min_col, max_col):
    lows = [max(0.0, float(r[med_col]) - float(r[min_col])) for r in rows]
    highs = [max(0.0, float(r[max_col]) - float(r[med_col])) for r in rows]
    return [lows, highs]


def main():
    if not os.path.exists(CSV_PATH):
        print(f"CSV not found at {CSV_PATH}. Run the benchmark first.", file=sys.stderr)
        sys.exit(1)

    rows = load_rows(CSV_PATH)
    salted = [r for r in rows if r["source"] == "synthetic" and r["variant"] == "salted_16_regions"]
    presplit = [r for r in rows if r["source"] == "synthetic" and r["variant"] == "unsalted_presplit_16"]
    unsalted = [r for r in rows if r["source"] == "synthetic" and r["variant"] == "unsalted_single_region"]
    replay = [r for r in rows if r["source"] == "replay"]

    # 1. Write Throughput: Synthetic Salted vs Unsalted Presplit vs Unsalted Single (+ Replay marker)
    fig, ax = plt.subplots(figsize=(9, 5.5))
    if salted:
        ax.errorbar(
            [int(r["row_count"]) for r in salted],
            [float(r["write_throughput_per_sec"]) for r in salted],
            yerr=yerr_minmax(salted, "write_throughput_per_sec", "write_throughput_min", "write_throughput_max"),
            fmt="-o", capsize=4, label=f"Synthetic Salted (16 regions, {salted[0]['sensor_count']} sensors)",
        )
    if presplit:
        ax.errorbar(
            [int(r["row_count"]) for r in presplit],
            [float(r["write_throughput_per_sec"]) for r in presplit],
            yerr=yerr_minmax(presplit, "write_throughput_per_sec", "write_throughput_min", "write_throughput_max"),
            fmt="-.^", capsize=4, label=f"Synthetic Unsalted Presplit (16 regions, {presplit[0]['sensor_count']} sensors)",
        )
    if unsalted:
        ax.errorbar(
            [int(r["row_count"]) for r in unsalted],
            [float(r["write_throughput_per_sec"]) for r in unsalted],
            yerr=yerr_minmax(unsalted, "write_throughput_per_sec", "write_throughput_min", "write_throughput_max"),
            fmt="--s", capsize=4, label=f"Synthetic Unsalted (1 region, {unsalted[0]['sensor_count']} sensors)",
        )
    if replay:
        ax.errorbar(
            [int(r["row_count"]) for r in replay],
            [float(r["write_throughput_per_sec"]) for r in replay],
            yerr=yerr_minmax(replay, "write_throughput_per_sec", "write_throughput_min", "write_throughput_max"),
            fmt="D", color="green", capsize=4, markersize=7, label="Real Replay (unsalted, 3 sensors)",
        )

    ax.set_xscale("log")
    ax.set_ylim(bottom=0)
    ax.set_xlabel("Dataset Size (rows)")
    ax.set_ylabel("Write Throughput (rows/sec)")
    fig.suptitle("HBase Write Throughput: Synthetic (Salted vs. Unsalted) & Real Replay", fontsize=12, fontweight="bold")
    ax.set_title(SUBTITLE, fontsize=9, color="#444444")
    ax.grid(True, linestyle=":", alpha=0.6)
    ax.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "write_throughput.png"), dpi=150)
    plt.close(fig)

    # 2. Read & Range-Scan Latency (p50 with min/max error bars + p95/p99)
    if salted:
        x = [str(int(r["row_count"])) for r in salted]
        fig, ax = plt.subplots(figsize=(9, 5.5))
        ax.errorbar(
            x,
            [float(r["point_read_p50_ms"]) for r in salted],
            yerr=yerr_minmax(salted, "point_read_p50_ms", "point_read_p50_min_ms", "point_read_p50_max_ms"),
            fmt="-o", capsize=4, label="Point Read p50 (min/max bars)",
        )
        ax.plot(x, [float(r["point_read_p95_ms"]) for r in salted], marker="o", alpha=0.7, label="Point Read p95")
        ax.plot(x, [float(r["point_read_p99_ms"]) for r in salted], marker="o", alpha=0.7, label="Point Read p99")
        ax.errorbar(
            x,
            [float(r["range_scan_p50_ms"]) for r in salted],
            yerr=yerr_minmax(salted, "range_scan_p50_ms", "range_scan_p50_min_ms", "range_scan_p50_max_ms"),
            fmt="--^", capsize=4, label="Range Scan p50 (min/max bars)",
        )
        ax.plot(x, [float(r["range_scan_p95_ms"]) for r in salted], marker="^", linestyle="--", alpha=0.7, label="Range Scan p95")
        ax.plot(x, [float(r["range_scan_p99_ms"]) for r in salted], marker="^", linestyle="--", alpha=0.7, label="Range Scan p99")

        ax.set_ylim(bottom=0)
        ax.set_xlabel("Synthetic Dataset Size (rows)")
        ax.set_ylabel("Latency (ms)")
        fig.suptitle("HBase Point-Read & Range-Scan Latency (p50 / p95 / p99, Synthetic Salted)", fontsize=12, fontweight="bold")
        ax.set_title(SUBTITLE, fontsize=9, color="#444444")
        ax.grid(True, linestyle=":", alpha=0.6)
        ax.legend()
        plt.tight_layout()
        plt.savefig(os.path.join(OUT_DIR, "read_latency_percentiles.png"), dpi=150)
        plt.close(fig)

    print(f"Charts saved in {OUT_DIR}/")


if __name__ == "__main__":
    main()
