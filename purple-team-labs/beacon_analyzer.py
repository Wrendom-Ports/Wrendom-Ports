#!/usr/bin/env python3
"""
Beacon timing + payload-size analyzer.

For each of three targets (standing in for three separate internal hosts --
see the lab writeup for why we use separate ports instead of separate source
IPs on this single-VM lab), computes:

  - Coefficient of Variation (CoV = stdev / mean) of inter-arrival times
    between connections -- the "timing regularity" signal
  - CoV of payload sizes on the client->server leg of each connection --
    the "payload regularity" signal

A low CoV on EITHER signal is suspicious; real tools (e.g. RITA) combine
multiple weak signals rather than trusting one number alone.

Results are also written to analysis_results.log as one JSON object per
line -- the format a real SIEM (Wazuh included) would ingest via a custom
log source, decoder, and rule.
"""
import json
import re
import statistics
import subprocess
import time

PCAP = "capture.pcap"
RESULTS_LOG = "analysis_results.log"
TARGETS = {
    5001: "Target A (port 5001)",
    5002: "Target B (port 5002)",
    5003: "Target C (port 5003)",
}

TIMING_COV_THRESHOLD = 0.30
SIZE_COV_THRESHOLD = 0.10
MIN_CONNECTIONS = 8


def run_tcpdump(extra_filter):
    cmd = ["sudo", "tcpdump", "-r", PCAP, "-tt", "-n", extra_filter]
    result = subprocess.run(cmd, capture_output=True, text=True)
    return result.stdout.splitlines()


def collect_syn_timestamps():
    lines = run_tcpdump("tcp[tcpflags] & tcp-syn != 0 and tcp[tcpflags] & tcp-ack == 0")
    by_port = {}
    pattern = re.compile(r"^(\d+\.\d+)\s+IP\s+\S+\s+>\s+\S+\.(\d+):")
    for line in lines:
        m = pattern.match(line)
        if m:
            ts, port = float(m.group(1)), int(m.group(2))
            by_port.setdefault(port, []).append(ts)
    return by_port


def collect_payload_sizes():
    lines = run_tcpdump("tcp[tcpflags] & tcp-push != 0")
    by_port = {}
    pattern = re.compile(r"^\d+\.\d+\s+IP\s+\S+\s+>\s+\S+\.(\d+):.*length (\d+)")
    for line in lines:
        m = pattern.match(line)
        if m:
            port, length = int(m.group(1)), int(m.group(2))
            if port in TARGETS and length > 0:
                by_port.setdefault(port, []).append(length)
    return by_port


def cov(values):
    if len(values) < 2:
        return None
    mean = statistics.mean(values)
    if mean == 0:
        return None
    return statistics.stdev(values) / mean


def main():
    timestamps = collect_syn_timestamps()
    sizes = collect_payload_sizes()

    header = f"{'Target':<22} {'Conns':<6} {'Timing CoV':<12} {'Size CoV':<10} Verdict"
    print(header)
    print("-" * len(header))

    results = []

    for port, label in TARGETS.items():
        times = sorted(timestamps.get(port, []))
        payload_sizes = sizes.get(port, [])

        if len(times) < 3:
            print(f"{label:<22} {len(times):<6} -- not enough connections to analyze --")
            continue

        intervals = [b - a for a, b in zip(times, times[1:])]
        timing_cov = cov(intervals)
        size_cov = cov(payload_sizes)

        timing_flag = timing_cov is not None and timing_cov < TIMING_COV_THRESHOLD
        size_flag = size_cov is not None and size_cov < SIZE_COV_THRESHOLD
        enough = len(times) >= MIN_CONNECTIONS

        if enough and (timing_flag or size_flag):
            verdict = "beacon_candidate"
            if timing_flag and size_flag:
                reason = "timing+size"
            elif timing_flag:
                reason = "timing_only"
            else:
                reason = "size_only"
        else:
            verdict = "not_flagged"
            reason = "none"

        tcov_str = f"{timing_cov:.3f}" if timing_cov is not None else "n/a"
        scov_str = f"{size_cov:.3f}" if size_cov is not None else "n/a"
        display_verdict = verdict.replace("_", " ").upper()
        if reason != "none":
            display_verdict += f" ({reason.replace('_', ' ')})"
        print(f"{label:<22} {len(times):<6} {tcov_str:<12} {scov_str:<10} {display_verdict}")

        results.append({
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "target": label,
            "port": port,
            "connections": len(times),
            "timing_cov": round(timing_cov, 3) if timing_cov is not None else None,
            "size_cov": round(size_cov, 3) if size_cov is not None else None,
            "verdict": verdict,
            "reason": reason,
        })

    with open(RESULTS_LOG, "a") as f:
        for r in results:
            f.write(json.dumps(r) + "\n")
    print(f"\nWrote {len(results)} result(s) to {RESULTS_LOG}")


if __name__ == "__main__":
    main()
