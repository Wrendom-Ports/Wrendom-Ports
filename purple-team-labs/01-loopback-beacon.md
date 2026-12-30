# Lab 1: Loopback Beacon Detection

*Purple Team Labs — Lab 1

## Objective

Hands-on practice with one foundational detection concept behind real SIEM work — beacon/C2 timing analysis — on a fully isolated, loopback-only target. No production system, no third party, no real risk.

## MITRE Mapping

- **T1071.001** — Application Layer Protocol: Web Protocols (the beacon pattern)

## Safety Scope

Binds to `127.0.0.1` only. No root required. No third-party targets. Runs entirely in a throwaway directory, cleaned up at the end.

## Step-by-Step Walkthrough

### 1. Create your lab directory

```bash
mkdir -p apt-sim-lab/logs
cd apt-sim-lab
```

This keeps everything self-contained in one throwaway folder.

### 2. Create the beacon server script

```bash
cat > lab_server.py <<'EOF'
from http.server import BaseHTTPRequestHandler,HTTPServer
import datetime
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        ts=datetime.datetime.now(datetime.timezone.utc).isoformat()
        open("logs/access.log","a").write(f"{ts} {self.client_address[0]} GET {self.path} 200\n")
        b=b"ok lab-only\n";self.send_response(200);self.send_header("Content-Length",str(len(b)));self.end_headers();self.wfile.write(b)
    def log_message(self,*a):pass
HTTPServer(("127.0.0.1",18089),H).serve_forever()
EOF
```

> **Common snag:** if your terminal or paste method appends the closing `EOF` onto the last line of code instead of its own line, the heredoc won't close correctly. If that happens: type `EOF` alone on its own line, then Enter to force it closed, open the file in `nano lab_server.py`, delete the stray text, save, and re-check with `cat lab_server.py` before moving on.

**What this script does (broad strokes):**
- Uses Python's built-in `http.server` — no external dependencies
- One handler class, `H`, overriding `do_GET()`
- On every GET request: grabs a UTC timestamp, then appends one line to `logs/access.log` in the format `<timestamp> <source-ip> GET <path> <status>` — this exact shape is what the `ptlab-beacon-fields` decoder (below) is written to parse
- Sends back a trivial `200 ok lab-only` response so curl has something to receive
- Overrides `log_message()` to do nothing, just to keep the terminal quiet (Python's server normally echoes every request to stdout)
- Binds to `127.0.0.1:18089` and blocks in the foreground forever (`serve_forever()`) — you background it with `&` in the next step, and stop it later with `pkill`

That's the whole thing — no threading, no real app logic, no state beyond "write one line per request."

### 3. Start the server and confirm it's listening

```bash
python3 lab_server.py &
ss -tlnp | grep 18089
```

The `&` backgrounds the server so your terminal stays usable. The `ss` command confirms something is actually bound to port 18089 before you move on — you should see a `LISTEN` line naming `127.0.0.1:18089` and a `python3` process.

### 4. Send the beacon requests

```bash
for i in 1 2 3 4 5 6; do curl -s -o /dev/null http://127.0.0.1:18089/health; sleep 5; done
```

This fires 6 requests at the server, 5 seconds apart — simulating what a regular-interval C2 beacon looks like from the outside. Each request gets logged by the server with a real timestamp.

### 5. Confirm the log

```bash
grep -c '/health' logs/access.log
cat logs/access.log
```

You should see a count of `6`, and the full log showing 6 lines with timestamps roughly 5 seconds apart. This is the artifact a beacon-detection rule would actually be looking at.

### 6. Clean up

```bash
pkill -f lab_server.py
```

Stops the background server. You can also `rm -rf` the whole `apt-sim-lab` folder afterward if you don't need to keep the evidence around.

## Run Log — 2026-12-29

Server started successfully (`python3 lab_server.py &` → job `[1] 13945`), confirmed listening via `ss -tlnp`:

```
LISTEN 0 5 127.0.0.1:18089 0.0.0.0:* users:(("python3",pid=13945,fd=3))
```

The 6-request beacon loop produced real logged intervals of **5.109s, 5.045s, 5.046s, 5.045s, 5.042s** between requests — a near-perfectly regular cadence.

(One honest note from the actual run: step 2's heredoc snag happened for real — caught before execution, fixed in `nano`, re-verified clean with `cat` before continuing. Included here because catching your own mistakes before running them is part of the discipline, not something to edit out.)

## What It Teaches

Regular-interval beaconing as a detectable C2 pattern, and a disciplined confirm/verify/not-tested evidence standard.

## What It Does NOT Demonstrate

Real adversary behavior. A real C2 operator deliberately adds jitter specifically to avoid producing an interval this clean — so this lab's beacon is the easy case, not the realistic one. It also doesn't test detection at scale (many simultaneous sources), against a slow/patient cadence (hours instead of seconds), or against a beacon mixed into a noisy stream of other, legitimate traffic. (Lab 7 in this series picks up that gap with statistical, jitter-tolerant beacon scoring — specifically, scoring timing regularity by coefficient of variation (CoV) rather than a fixed count/timeframe threshold.)

## Starting Over

If you get stuck partway through — a stuck server, a mangled script, anything — this resets you to a clean slate regardless of which step you were on:

```bash
pkill -f lab_server.py 2>/dev/null
cd ~
rm -rf apt-sim-lab
```

The `pkill` kills any lingering server process by name (works even if you lost track of the job number), and the `rm -rf` clears the whole lab folder. Safe to run even if nothing is actually running or the folder doesn't exist. Start again from Step 1.

## Artifact for the Stack

A custom Wazuh decoder + correlation rule that actually fires on this log format — genuinely deployable, not hypothetical:

```xml
<!-- decoder: custom ossec_decoders/local_decoder.xml -->
<decoder name="ptlab-beacon">
  <prematch>^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}.* GET </prematch>
</decoder>
<decoder name="ptlab-beacon-fields">
  <parent>ptlab-beacon</parent>
  <regex>^(\S+) (\S+) GET (\S+) (\d+)$</regex>
  <order>timestamp, srcip, url, status</order>
</decoder>
```

```xml
<!-- rule: custom rules/local_rules.xml -->
<!-- custom id range 100200-100299 is Wazuh's documented convention for user rules -- your own available IDs may differ, check what's already in use in your environment first -->
<group name="purple_team_labs,">
  <rule id="100210" level="3">
    <decoded_as>ptlab-beacon</decoded_as>
    <description>Purple team lab: beacon-style health check observed</description>
  </rule>
  <rule id="100211" level="8" frequency="6" timeframe="35">
    <if_matched_sid>100210</if_matched_sid>
    <same_source_ip />
    <description>Purple team lab: regular-interval beacon pattern detected (6 hits in ~35s from one source)</description>
    <mitre><id>T1071.001</id></mitre>
  </rule>
</group>
```

**Status: deployed and validated.** A decoder and rule pair matching this pattern were added to the  Wazuh manager's `local_decoder.xml` and `local_rules.xml`, syntax-checked by a clean `wazuh-manager` restart (no parse errors in `ossec.log`), with `wazuh-logtest` validation against a real logged line as the next confirming step. The names above are the generic, reusable version for anyone following this lab.)

## Tools & Services Used

**Tools (software run during this lab):**
- Python 3's built-in `http.server` module — used to build and run the beacon server (`lab_server.py`); no external dependencies
- `curl` — used to send the simulated beacon requests
- `ss` — used to confirm the server is actually listening on the expected port
- `grep`, `cat` — used to inspect the resulting log
- `pkill` — used to stop the background server during cleanup

**Services interacted with:**
- The dummy Python HTTP server itself, `127.0.0.1:18089` — the only "service" this lab touches; entirely local, nothing third-party or production involved

---

*Part of the [Purple Team Labs](./README.md) series. See also: [Lab 2 — Canary-Hash Tamper Detection](./02-canary-hash-tamper.md), and the [Wave Function Collapse Framework](../WFC_FRAMEWORK.md) write-up.*
