#!/usr/bin/env python3
"""
Phase 7: Benchmark Chart Generator
Reads benchmark-results/benchmark_results.csv and produces PNG charts for the report.
Usage:
    python3 scripts/plot_benchmarks.py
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


def load_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    if not os.path.exists(CSV_PATH):
        print(f"CSV not found at {CSV_PATH}. Run the benchmark first.", file=sys.stderr)
        sys.exit(1)

    rows = load_rows(CSV_PATH)
    salted = [r for r in rows if r["variant"] == "salted_16_regions"]
    unsalted = [r for r in rows if r["variant"] == "unsalted_single_region"]

    # 1. Write Throughput: Salted vs Unsalted
    plt.figure(figsize=(8, 5))
    plt.plot([int(r["row_count"]) for r in salted],
             [float(r["write_throughput_per_sec"]) for r in salted],
             marker="o", label="Salted (16 pre-split regions)")
    if unsalted:
        plt.plot([int(r["row_count"]) for r in unsalted],
                 [float(r["write_throughput_per_sec"]) for r in unsalted],
                 marker="s", linestyle="--", label="Unsalted (single region)")
    plt.xscale("log")
    plt.xlabel("Dataset Size (rows)")
    plt.ylabel("Write Throughput (rows/sec)")
    plt.title("HBase Write Throughput: Salted vs. Unsalted Row Key")
    plt.grid(True, linestyle=":", alpha=0.6)
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "write_throughput.png"), dpi=150)
    plt.close()

    # 2. Read & Range-Scan Latency Percentiles (Salted)
    if salted:
        x = [str(int(r["row_count"])) for r in salted]
        plt.figure(figsize=(9, 5))
        plt.plot(x, [float(r["point_read_p50_ms"]) for r in salted], marker="o", label="Point Read p50")
        plt.plot(x, [float(r["point_read_p95_ms"]) for r in salted], marker="o", label="Point Read p95")
        plt.plot(x, [float(r["point_read_p99_ms"]) for r in salted], marker="o", label="Point Read p99")
        plt.plot(x, [float(r["range_scan_p50_ms"]) for r in salted], marker="^", linestyle="--", label="Range Scan p50")
        plt.plot(x, [float(r["range_scan_p95_ms"]) for r in salted], marker="^", linestyle="--", label="Range Scan p95")
        plt.plot(x, [float(r["range_scan_p99_ms"]) for r in salted], marker="^", linestyle="--", label="Range Scan p99")
        plt.xlabel("Dataset Size (rows)")
        plt.ylabel("Latency (ms)")
        plt.title("HBase Point-Read & Range-Scan Latency (p50 / p95 / p99)")
        plt.grid(True, linestyle=":", alpha=0.6)
        plt.legend()
        plt.tight_layout()
        plt.savefig(os.path.join(OUT_DIR, "read_latency_percentiles.png"), dpi=150)
        plt.close()

    print(f"Charts saved in {OUT_DIR}/")


if __name__ == "__main__":
    main()
