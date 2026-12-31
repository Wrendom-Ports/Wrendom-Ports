# Lab 5: Beacon-Interval Analysis — Catching What Timing Alone Misses

*Purple Team Labs — Lab 5

> **Note:** this lab is fully independent of Labs 1-4. Shares no script, state, or mechanism with any of them.

## Objective

Build and run a small beacon-detection pipeline from scratch: three simulated hosts generate real network traffic — one beacons on a tight, regular schedule; one beacons on the same schedule but with heavy timing jitter, the way a real C2 operator tries to look less robotic; one generates random, human-like noise. Capture all of it as a real pcap, then build a standalone analysis tool that computes the Coefficient of Variation (CoV = standard deviation / mean) of both connection timing, and payload size. The goal is to see, with real numbers instead of just an explanation, where a cadence-only check succeeds, where a jittered beacon can slip past it, and why a second independent signal is what catches it.

## MITRE Mapping

- **T1071.001 / T1573** (Application Layer Protocol / Encrypted Channel — C2 Communication)

## Environment/What We'll Need

This lab needs only `tcpdump` and Python 3's standard library — no new dependencies, nothing to install beyond what's already on the [disposable Vagrant VM](./environment/) from Lab 4 onward. Wazuh itself is **not** required for the core lab (Steps 1-8); it's only referenced in the optional "Artifact for the Real Stack" section at the end, which is conceptual rather than a hard requirement to complete this lab.

## Safety Scope

Everything runs on loopback (`127.0.0.1`) — no outbound traffic, no real inter-host communication, nothing that leaves the VM. One deliberate simplification, stated plainly rather than left for you to assume: real beacon detection groups traffic by **source IP**, since each infected host has its own. Here, all three traffic generators run from the same localhost source IP, so grouping by source wouldn't separate them at all. Instead, each simulated "host" gets its own **destination port** (5001/5002/5003) purely so the three traffic patterns stay analytically distinguishable in this single-VM lab. That's a lab convenience, not how production detection actually groups traffic — worth remembering if you ever explain this technique to someone else.

## Step-by-Step Walkthrough

### 1. Set up the lab directory

```bash
mkdir -p ~/beacon-lab
cd ~/beacon-lab
```

### 2. Create the beacon generator

This one script drives both the "tight" beacon and the "evasive" beacon — same code, different arguments. It sends the exact same fixed-size check-in payload every time, regardless of how jittered its timing is, which matters later.

```bash
cat > beacon_generator.py <<'EOF'
#!/usr/bin/env python3
"""
Simulated C2 beacon: connects to a local "listener" on a schedule with
configurable jitter, and sends the SAME fixed-size check-in payload every
time -- mirroring how real C2 implants often randomize timing but keep the
heartbeat's structure constant.

Usage: beacon_generator.py <port> <interval_seconds> <jitter_percent> <count>
"""
import random
import socket
import sys
import time

PORT, INTERVAL, JITTER_PCT, COUNT = (
    int(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4])
)

# Fixed-size, fixed-content payload -- every check-in looks identical,
# regardless of how jittered the timing is.
PAYLOAD = b"CHECKIN:host-07A3:status-ok:build-4521\n"

for i in range(COUNT):
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=2) as s:
            s.sendall(PAYLOAD)
    except OSError as e:
        print(f"check-in {i+1}/{COUNT} failed: {e}")

    jitter = INTERVAL * (JITTER_PCT / 100)
    sleep_time = random.uniform(INTERVAL - jitter, INTERVAL + jitter)
    print(f"check-in {i+1}/{COUNT} sent, next in {sleep_time:.1f}s")
    time.sleep(sleep_time)
EOF
```

### 3. Create the noise generator

Stands in for ordinary human/app traffic: fully random timing **and** a randomly-sized payload every time — no regularity on either axis.

```bash
cat > noise_generator.py <<'EOF'
#!/usr/bin/env python3
"""
Simulated human-like traffic: connects to a local "listener" at fully random
intervals with a randomly-sized payload each time -- no regularity in either
timing or payload size, the way ordinary browsing/app traffic looks.

Usage: noise_generator.py <port> <count>
"""
import random
import socket
import string
import sys
import time

PORT, COUNT = int(sys.argv[1]), int(sys.argv[2])

for i in range(COUNT):
    payload_len = random.randint(10, 200)
    payload = "".join(random.choices(string.ascii_letters + string.digits, k=payload_len)).encode()

    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=2) as s:
            s.sendall(payload)
    except OSError as e:
        print(f"hit {i+1}/{COUNT} failed: {e}")

    sleep_time = random.uniform(5, 40)
    print(f"human-like hit {i+1}/{COUNT} sent ({payload_len} bytes), next in {sleep_time:.1f}s")
    time.sleep(sleep_time)
EOF
```

### 4. Start three listeners — one per simulated "host"

```bash
python3 -m http.server 5001 > /dev/null 2>&1 &
python3 -m http.server 5002 > /dev/null 2>&1 &
python3 -m http.server 5003 > /dev/null 2>&1 &
jobs
```

### 5. Start the packet capture

```bash
sudo -v
sudo tcpdump -i lo -w capture.pcap 'tcp port 5001 or tcp port 5002 or tcp port 5003' &
```

### 6. Launch all three traffic generators at once

- Port 5001 — **tight beacon**: 15s interval, ±15% jitter, 18 check-ins
- Port 5002 — **evasive beacon**: same 15s interval, ±70% jitter, 18 check-ins
- Port 5003 — **noise**: fully random, 14 hits

```bash
python3 beacon_generator.py 5001 15 15 18 > tight.log 2>&1 &
TIGHT_PID=$!
python3 beacon_generator.py 5002 15 70 18 > evasive.log 2>&1 &
EVASIVE_PID=$!
python3 noise_generator.py 5003 14 > noise.log 2>&1 &
NOISE_PID=$!
wait $TIGHT_PID $EVASIVE_PID $NOISE_PID
echo "All generators finished."
```

This takes a few minutes — it's waiting on real, jittered sleeps, not a fixed timer.

### 7. Stop the capture cleanly

```bash
sudo pkill -INT -f "tcpdump -i lo"
sleep 1
ls -la capture.pcap
```

A SIGINT (not a hard kill) lets `tcpdump` flush and close the file properly.

### 8. Build and run the analyzer

This is the actual detection logic — and the one file in this lab worth keeping as a standalone tool, decoupled from everything else here. It reads the pcap, groups connections by destination port, and computes two independent CoV scores per target: one for inter-arrival timing, one for payload size.

```bash
cat > beacon_analyzer.py <<'EOF'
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
EOF
python3 beacon_analyzer.py
```

### 9. Clean up

```bash
cd ~
rm -rf beacon-lab
```

## Starting Over

```bash
pkill -f "http.server 500" 2>/dev/null
sudo pkill -INT -f "tcpdump -i lo" 2>/dev/null
cd ~
rm -rf beacon-lab
```

Safe to run even if nothing exists yet. Start again from Step 1.

## What It Teaches

That raw standard deviation lies to you across different scales, and **CoV (σ/μ)** is the normalized number that actually lets you compare "every 15s ±2s" against "every 300s ±40s" on equal footing. More importantly: a real adversary jitters their timing because it's a one-line change and defeats the simplest possible check — but keeping the *content and size* of every single check-in genuinely different each time is real engineering effort most malware authors skip, because almost nobody's watching for it. That gap is exactly what a second, independent signal exploits. This mirrors why production tools like RITA score beacons on multiple weak signals rather than trusting one.

## Run Log — 2026-12-31

Ran entirely inside the project's disposable Vagrant/Wazuh VM (see [`environment/`](./environment/)). All three generators ran to completion (18, 18, and 14 connections respectively), captured in a single 800-packet pcap. The analyzer's real output:

```
Target                 Conns  Timing CoV   Size CoV   Verdict
-------------------------------------------------------------
Target A (port 5001)   18     0.091        0.000      BEACON CANDIDATE (timing+size)
Target B (port 5002)   18     0.380        0.000      BEACON CANDIDATE (size only)
Target C (port 5003)   14     0.455        0.428      NOT FLAGGED
```

**Confirmed finding:** Target B — the evasive beacon with ±70% timing jitter — genuinely beat the timing check (0.380 sits above the 0.30 threshold). It was only caught because its payload stayed **perfectly identical** every single check-in (size CoV exactly 0.000). A detector relying on timing regularity alone would have missed it entirely. Target C, the actual human-like noise, was correctly left unflagged on both axes. The written JSON log:

```json
{"timestamp": "2026-12-31T14:06:31Z", "target": "Target A (port 5001)", "port": 5001, "connections": 18, "timing_cov": 0.091, "size_cov": 0.0, "verdict": "beacon_candidate", "reason": "timing+size"}
{"timestamp": "2026-12-31T14:06:31Z", "target": "Target B (port 5002)", "port": 5002, "connections": 18, "timing_cov": 0.38, "size_cov": 0.0, "verdict": "beacon_candidate", "reason": "size_only"}
{"timestamp": "2026-12-31T14:06:31Z", "target": "Target C (port 5003)", "port": 5003, "connections": 14, "timing_cov": 0.455, "size_cov": 0.428, "verdict": "not_flagged", "reason": "none"}
```

## Artifact for the Real Stack

Wazuh doesn't do CoV-based beacon scoring natively — that's genuinely a Zeek/RITA/Elastic-beaconing kind of job, same honesty Lab 4 had about its own gap. What Wazuh *can* do is ingest this analyzer's JSON output as a custom log source and alert on it, which is how a real SOC would actually operationalize a homegrown detection script without rebuilding Wazuh's engine:

```xml
<!-- ossec.conf: monitor the analyzer's own output -->
<localfile>
  <log_format>json</log_format>
  <location>/home/vagrant/beacon-lab/analysis_results.log</location>
</localfile>
```

```xml
<!-- local_rules.xml: alert when the analyzer flags a beacon candidate -->
<group name="beacon_analyzer">
  <rule id="100100" level="10">
    <decoded_as>json</decoded_as>
    <field name="verdict">beacon_candidate</field>
    <description>Beacon analyzer flagged $(target) as a beacon candidate (reason: $(reason))</description>
  </rule>
</group>
```

**Worth noting:** this config is presented as a reasoned sketch, not live-validated against this VM's Wazuh install the way Lab 4's finding was confirmed with `grep`. Testing it for real would mean pointing `<localfile>` at the analyzer's log path and confirming an alert actually fires via `wazuh-logtest` — a good candidate for a future hands-on pass if this lab gets revisited.

## Tools & Services Used

**Tools (software run during this lab):**
- `tcpdump` — captures and reads back the real network traffic both generating and analyzing the beacon behavior
- Python 3 standard library (`socket`, `statistics`, `json`, `subprocess`, `re`, `time`) — builds the traffic generators and the analyzer; no third-party packages required
- `python3 -m http.server` — disposable listeners standing in for three simulated hosts
- Bash job control (`&`, `wait`, `jobs`, `kill`) — runs and manages the three generators and the capture concurrently

**Services interacted with:**
- Nothing third-party or networked — everything runs on loopback inside the disposable VM
- The local Wazuh manager is referenced conceptually in the Artifact section only; this lab's core steps don't require it

## A Standalone Tool

`beacon_analyzer.py` has no dependency on this lab's own traffic generators or setup — point it at any pcap and a dictionary of destination ports/hosts to check, and it scores them the same way. It's kept in this repo as [`beacon_analyzer.py`](./beacon_analyzer.py), separate from the lab narrative, for anyone who wants the detection tool on its own.

---

*Part of the [Purple Team Labs](./README.md) series. See also: [Lab 1 — Loopback Beacon Detection](./01-loopback-beacon.md), [Lab 2 — Canary-Hash Tamper Detection](./02-canary-hash-tamper.md), [Lab 3 — Local Brute-Force Threshold Detection](./03-brute-force-threshold.md), [Lab 4 — Cron Persistence and FIM Gap](./04-cron-persistence-fim-gap.md), and the [Wave Function Collapse Framework](../WFC_FRAMEWORK.md) write-up.*
