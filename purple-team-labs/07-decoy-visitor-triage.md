# Lab 7 (Intermediate): Tool or Human? Catching a Scanner by How It Moves
 
**Status**: Complete -- live-tested end-to-end in the disposable Vagrant VM, 2027-01-02 (three separate test sources confirmed: a full scanner caught at `HIGH` confidence, a real human generating no alert, and a partially-evasive source caught at `MEDIUM`).
 
**What this lab is**: fully self-contained, and genuinely independent of every other lab in this series -- no timing, no statistics, nothing shared with Lab 5's coefficient-of-variation approach. You'll build two separate detection signals, one at a time, fully explained on its own terms, then combine them into one triage script. Together, those two signals teach two independent, non-statistical ways to tell a script from a person just from the shape of what they request and how they ask for it -- and that combining independent signals catches what evading either one alone would miss. Not every useful detection needs timing or a statistics class; sometimes the giveaway is just "nobody browses in wordlist order," or "real browsers are chatty and scripts usually aren't."
 
**Why it matters**: anyone hitting a decoy/honeypot layer is already suspicious by definition -- nobody finds it by accident. The real question for a SOC analyst is *how urgently do I need to react?* A script or scanner can escalate in seconds and deserves immediate containment. A human operator manually poking around gives you more time to watch and learn their intent. This lab builds the triage that tells the two apart, using nothing but the shape of the requests themselves.
 
**MITRE mapping**: T1595 (Active Scanning), specifically T1595.003 (Wordlist Scanning) -- automated tools enumerating a target using a static list of known paths is exactly what Signal A below is built to catch.
 
**Files you'll create in this lab, in order**:
 
**The Noise** -- fake traffic you generate so there's something to detect. Nothing in these files is the lesson; they just stand in for what a real decoy log would already contain.
 
| Step | File | What it is |
| --- | --- | --- |
| 1 | `decoy-visitor-test.jsonl` | A scanner source and a human source, both synthetic |
| 8 | `decoy-visitor-edge-test.jsonl` | One more synthetic source, built to evade Signal B specifically |
 
**The Detection** -- the actual scripts that read the noise above and decide what's in it. This is the real content of the lab.
 
| Step | File | What it is |
| --- | --- | --- |
| 2 | `crawl_order_check.py` | Signal A, standalone |
| 4 | `header_fingerprint_check.py` | Signal B, standalone |
| 6 | `decoy_visitor_triage.py` | Both signals combined -- the real deliverable |
 
Every one of these is something **you** type or run -- none of it is pre-staged or created for you. Each step below says plainly which of those two things is happening: you creating a file, or the terminal printing its response back.
 
---
 
## Part 1: Signal A — Crawl-order fingerprinting
 
**The idea**: scanning tools are almost always driven by a static wordlist file -- a plain text file listing paths to try, like `/wp-admin/`, `/.env`, `/phpmyadmin/`, one per line. The tool just reads that file top to bottom and requests each path in order. A human has no way of knowing what order a tool's wordlist file happens to be stored in, so a human's browsing never lines up with it -- they click whatever looks interesting, in whatever order they find it.
 
So: if a source's requests -- filtered down to only the ones that happen to match entries on a known recon-path list -- come back in the *same relative order that list is stored in*, that's not a coincidence. It means something is mechanically working down that list.
 
### Step 1 — You create the test traffic (`decoy-visitor-test.jsonl`)
 
Type this. It's a Python script you're feeding straight to the interpreter (the `python3 << 'PYEOF' ... PYEOF` wrapper just means "run everything between these two markers as one script"):
 
```bash
python3 << 'PYEOF'
import json, random
from datetime import datetime, timezone, timedelta
 
now = datetime.now(timezone.utc)
lines = []
 
# A static "wordlist" a scanner tool would iterate top-to-bottom, in this exact file order
KNOWN_RECON_PATHS = [
    "/.env", "/.git/config", "/wp-login.php", "/wp-admin/",
    "/phpmyadmin/", "/admin/", "/config.php", "/backup.zip", "/server-status",
]
 
# Scanner source: hits the wordlist top to bottom
t = now - timedelta(minutes=10)
for path in KNOWN_RECON_PATHS:
    t += timedelta(seconds=random.uniform(1, 3))
    lines.append(json.dumps({
        "timestamp": t.isoformat(), "source_ip": "10.10.10.50", "path": path,
        "user_agent": "python-requests/2.31.0", "headers": {"Accept": "*/*"}
    }))
 
# Human source: browses real-looking pages in a messy order, stumbles into
# /admin/ once but nowhere near wordlist order
human_paths = ["/", "/about", "/blog/post-1", "/contact", "/admin/", "/products", "/blog/post-2"]
t2 = now - timedelta(minutes=15)
for path in human_paths:
    t2 += timedelta(seconds=random.uniform(8, 90))
    lines.append(json.dumps({
        "timestamp": t2.isoformat(), "source_ip": "10.10.10.77", "path": path,
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",
        "headers": {"Accept": "text/html,application/xhtml+xml", "Accept-Language": "en-US,en;q=0.9",
                     "Accept-Encoding": "gzip, deflate, br", "Referer": "https://ghostports.com/", "Sec-Fetch-Mode": "navigate"}
    }))
 
with open("decoy-visitor-test.jsonl", "w") as f:
    f.write("\n".join(lines) + "\n")
print(f"wrote {len(lines)} lines")
PYEOF
```
 
**What that script does, broad strokes**:
- Builds a list called `KNOWN_RECON_PATHS` -- a stand-in for a real attacker's wordlist file
- Writes 9 fake hits from source `10.10.10.50`, walking that list top to bottom (the "scanner")
- Writes 7 fake hits from source `10.10.10.77`, browsing normal-looking pages in a messy order, with one accidental overlap (`/admin/`) thrown in (the "human")
- Saves all 16 lines to a new file, `decoy-visitor-test.jsonl`, in whatever directory you're currently in
 
**What you should see** (this is the terminal responding, not something you type):
 
```
wrote 16 lines
```
 
### Step 2 — You build the detector (`crawl_order_check.py`)
 
Type this to create the file. `cat > crawl_order_check.py << 'PYEOF'` means "everything until the next bare `PYEOF` gets written into a new file called `crawl_order_check.py`":
 
```python
cat > crawl_order_check.py << 'PYEOF'
#!/usr/bin/env python3
"""
crawl_order_check.py -- flags sources whose requested paths, filtered down
to only the ones on our known-recon-path list, come back in the same
order that list is stored in.
"""
import json, sys
from collections import defaultdict
 
LOG_PATH = sys.argv[1] if len(sys.argv) > 1 else "decoy-visitor-test.jsonl"
MIN_MATCHES = 4   # need at least this many wordlist-path hits before judging
 
KNOWN_RECON_PATHS = [
    "/.env", "/.git/config", "/wp-login.php", "/wp-admin/",
    "/phpmyadmin/", "/admin/", "/config.php", "/backup.zip", "/server-status",
]
PATH_INDEX = {p: i for i, p in enumerate(KNOWN_RECON_PATHS)}
 
def load_hits(path):
    hits = defaultdict(list)
    with open(path) as f:
        for line in f:
            try:
                rec = json.loads(line)
                hits[rec["source_ip"]].append((rec["timestamp"], rec["path"]))
            except (json.JSONDecodeError, KeyError):
                continue
    return hits
 
def analyze(hits):
    for ip, events in hits.items():
        events.sort(key=lambda e: e[0])
        indices = [PATH_INDEX[p] for _, p in events if p in PATH_INDEX]
        if len(indices) < MIN_MATCHES:
            continue
        if all(a <= b for a, b in zip(indices, indices[1:])):
            print(f"CRAWL_ORDER_SUSPECT srcip={ip} matched={len(indices)} order=monotonic indices={indices}")
 
if __name__ == "__main__":
    analyze(load_hits(LOG_PATH))
PYEOF
```
 
**What this script does, broad strokes**:
- Reads whatever log file you point it at (defaults to `decoy-visitor-test.jsonl`)
- For each source IP, keeps only the hits whose `path` appears on `KNOWN_RECON_PATHS`
- Checks whether those kept hits arrived in non-decreasing order against that list's own positions
- Requires at least `MIN_MATCHES` (4) such hits before it will say anything, so one coincidental overlap can't trigger a false alarm
- Prints one `CRAWL_ORDER_SUSPECT` line per source that qualifies -- silent for everyone else
 
### Step 3 — You run it against the test traffic
 
```bash
python3 crawl_order_check.py decoy-visitor-test.jsonl
```
 
**What you should see** (terminal output):
 
```
CRAWL_ORDER_SUSPECT srcip=10.10.10.50 matched=9 order=monotonic indices=[0, 1, 2, 3, 4, 5, 6, 7, 8]
```
 
Only the scanner gets flagged, even though the human also technically visited `/admin/` once -- one incidental hit doesn't meet the `MIN_MATCHES` threshold, and it's nowhere near being part of an ordered sequence. That threshold matters: without it, a human who happens to stumble into one or two recon-adjacent paths would trip a false alarm.
 
**Signal A's blind spot**: a careful attacker could randomize the order they walk through their own wordlist specifically to defeat this. That's exactly why this lab doesn't stop here.
 
---
 
## Part 2: Signal B — Header/User-Agent fingerprinting
 
**The idea**: a real browser sends a rich, fairly verbose set of HTTP headers on every request -- `Accept-Language`, `Accept-Encoding`, `Referer` (where you came from), `Sec-Fetch-Mode`, and a User-Agent string that (for historical reasons) always contains the word "Mozilla," even in Chrome or Safari. Scripts and scanning tools almost never bother setting any of that unless they're deliberately impersonating a browser -- by default, `curl` and Python's `requests` library send bare-bones headers and an honest, self-identifying User-Agent like `python-requests/2.31.0`.
 
### Step 4 — You build the detector (`header_fingerprint_check.py`)
 
```python
cat > header_fingerprint_check.py << 'PYEOF'
#!/usr/bin/env python3
"""
header_fingerprint_check.py -- flags sources whose requests look too
thin/generic to be a real browser, based only on headers and User-Agent.
"""
import json, sys
 
LOG_PATH = sys.argv[1] if len(sys.argv) > 1 else "decoy-visitor-test.jsonl"
 
BROWSER_HEADERS = ["Accept-Language", "Accept-Encoding", "Referer", "Sec-Fetch-Mode"]
MIN_BROWSER_HEADERS = 2
TOOL_UA_SIGNATURES = ["python-requests", "curl/", "go-http-client", "wget/", "nmap", "masscan"]
 
def load_latest_per_source(path):
    latest = {}
    with open(path) as f:
        for line in f:
            try:
                rec = json.loads(line)
                latest[rec["source_ip"]] = rec
            except (json.JSONDecodeError, KeyError):
                continue
    return latest
 
def analyze(records):
    for ip, rec in records.items():
        ua, headers = rec.get("user_agent", ""), rec.get("headers", {})
        browser_header_count = sum(1 for h in BROWSER_HEADERS if h in headers)
        is_tool_ua = any(sig in ua.lower() for sig in TOOL_UA_SIGNATURES)
        missing_mozilla = "mozilla" not in ua.lower()
        if browser_header_count < MIN_BROWSER_HEADERS or is_tool_ua or missing_mozilla:
            reasons = []
            if browser_header_count < MIN_BROWSER_HEADERS:
                reasons.append(f"only {browser_header_count}/{len(BROWSER_HEADERS)} browser headers")
            if is_tool_ua:
                reasons.append("known tool UA signature")
            if missing_mozilla:
                reasons.append("UA missing 'Mozilla' token")
            print(f"THIN_HEADERS_SUSPECT srcip={ip} ua=\"{ua}\" reasons={'; '.join(reasons)}")
 
if __name__ == "__main__":
    analyze(load_latest_per_source(LOG_PATH))
PYEOF
```
 
**What this script does, broad strokes**:
- Reads the same log file, but only keeps the *most recent* hit per source IP (one representative request is enough for this signal)
- Counts how many of four "browser-typical" headers are present
- Checks the User-Agent string against a short list of known scripting-tool signatures, and checks whether it's missing the word "Mozilla" entirely
- Flags a source if it's thin on headers, **or** matches a known tool signature, **or** has no "Mozilla" token -- any one of the three is enough
 
### Step 5 — You run it against the same test traffic
 
```bash
python3 header_fingerprint_check.py decoy-visitor-test.jsonl
```
 
**What you should see** (terminal output):
 
```
THIN_HEADERS_SUSPECT srcip=10.10.10.50 ua="python-requests/2.31.0" reasons=only 0/4 browser headers; known tool UA signature; UA missing 'Mozilla' token
```
 
Again, only the scanner -- nothing printed for the human at all.
 
**Signal B's blind spot**: headers and User-Agent strings are trivial to fake. `curl -A "Mozilla/5.0 ..."` takes one flag. An attacker who bothers to impersonate a browser defeats this signal completely on its own.
 
---
 
## Part 3: Combining both into one triage script
 
Each signal has a real, named weakness on its own -- A can be beaten by randomizing request order, B can be beaten by faking headers. Beating *both at once* is a lot more work for an attacker, which is exactly why combining them is worth the extra step.
 
### Step 6 — You build the combined script (`decoy_visitor_triage.py`)
 
```python
cat > decoy_visitor_triage.py << 'PYEOF'
#!/usr/bin/env python3
"""
decoy_visitor_triage.py -- combines crawl-order fingerprinting (Signal A)
and header/UA fingerprinting (Signal B). A source tripping both is a much
stronger case for "this is tooling" than either signal alone.
"""
import json, sys
from collections import defaultdict
 
LOG_PATH = sys.argv[1] if len(sys.argv) > 1 else "decoy-visitor-test.jsonl"
 
MIN_MATCHES = 4
KNOWN_RECON_PATHS = [
    "/.env", "/.git/config", "/wp-login.php", "/wp-admin/",
    "/phpmyadmin/", "/admin/", "/config.php", "/backup.zip", "/server-status",
]
PATH_INDEX = {p: i for i, p in enumerate(KNOWN_RECON_PATHS)}
 
BROWSER_HEADERS = ["Accept-Language", "Accept-Encoding", "Referer", "Sec-Fetch-Mode"]
MIN_BROWSER_HEADERS = 2
TOOL_UA_SIGNATURES = ["python-requests", "curl/", "go-http-client", "wget/", "nmap", "masscan"]
 
def load(path):
    events = defaultdict(list)
    with open(path) as f:
        for line in f:
            try:
                rec = json.loads(line)
                events[rec["source_ip"]].append(rec)
            except (json.JSONDecodeError, KeyError):
                continue
    return events
 
def crawl_order_hit(recs):
    indices = [PATH_INDEX[r["path"]] for r in recs if r.get("path") in PATH_INDEX]
    if len(indices) < MIN_MATCHES:
        return None
    if all(a <= b for a, b in zip(indices, indices[1:])):
        return f"crawl_order(matched={len(indices)})"
    return None
 
def thin_headers_hit(recs):
    rec = recs[-1]
    ua, headers = rec.get("user_agent", ""), rec.get("headers", {})
    browser_header_count = sum(1 for h in BROWSER_HEADERS if h in headers)
    is_tool_ua = any(sig in ua.lower() for sig in TOOL_UA_SIGNATURES)
    missing_mozilla = "mozilla" not in ua.lower()
    if browser_header_count < MIN_BROWSER_HEADERS or is_tool_ua or missing_mozilla:
        return f"thin_headers(ua={ua!r})"
    return None
 
def analyze(events):
    for ip, recs in events.items():
        recs.sort(key=lambda r: r["timestamp"])
        signals = [s for s in (crawl_order_hit(recs), thin_headers_hit(recs)) if s]
        if signals:
            verdict = "HIGH" if len(signals) == 2 else "MEDIUM"
            print(f"DECOY_VISITOR_SUSPECT srcip={ip} confidence={verdict} signals={','.join(signals)}")
 
if __name__ == "__main__":
    analyze(load(LOG_PATH))
PYEOF
```
 
**What this script does, broad strokes**:
- Runs both of the previous checks, unchanged, against every source in the log
- If **both** signals agree on a source, reports it as `confidence=HIGH`
- If only **one** signal agrees, reports it as `confidence=MEDIUM`
- Says nothing at all about a source that trips neither
 
### Step 7 — You run it against the same test traffic
 
```bash
python3 decoy_visitor_triage.py decoy-visitor-test.jsonl
```
 
**What you should see** (terminal output):
 
```
DECOY_VISITOR_SUSPECT srcip=10.10.10.50 confidence=HIGH signals=crawl_order(matched=9),thin_headers(ua='python-requests/2.31.0')
```
 
Both signals agree, so this gets `HIGH` confidence -- the strongest case the script can make. Nothing is printed for the human source at all.
 
**Now the proof that combining actually matters.**
 
### Step 8 — You create a second, evasive test file (`decoy-visitor-edge-test.jsonl`)
 
This one source bothered to fake a real browser's headers and User-Agent, but still mechanically worked down the recon wordlist in order:
 
```bash
python3 << 'PYEOF'
import json
from datetime import datetime, timezone, timedelta
 
now = datetime.now(timezone.utc)
lines = []
KNOWN_RECON_PATHS = ["/.env", "/.git/config", "/wp-login.php", "/wp-admin/", "/phpmyadmin/"]
t = now - timedelta(minutes=5)
for path in KNOWN_RECON_PATHS:
    t += timedelta(seconds=2)
    lines.append(json.dumps({
        "timestamp": t.isoformat(), "source_ip": "10.10.10.91", "path": path,
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/118.0.0.0 Safari/537.36",
        "headers": {"Accept-Language": "en-US,en;q=0.9", "Accept-Encoding": "gzip, deflate, br"}
    }))
 
with open("decoy-visitor-edge-test.jsonl", "w") as f:
    f.write("\n".join(lines) + "\n")
PYEOF
```
 
**What that script does, broad strokes**: writes 5 hits from a single source, `10.10.10.91`, using a real Chrome User-Agent and enough browser headers to clear Signal B's threshold -- but still walking the wordlist in exact order, because faking that too would take deliberate extra effort this source didn't bother with.
 
### Step 9 — You run the same triage script against this new file
 
```bash
python3 decoy_visitor_triage.py decoy-visitor-edge-test.jsonl
```
 
**What you should see** (terminal output):
 
```
DECOY_VISITOR_SUSPECT srcip=10.10.10.91 confidence=MEDIUM signals=crawl_order(matched=5)
```
 
This source faked its way past Signal B entirely -- but it still couldn't fake Signal A. That's the whole point of combining two independent signals: `HIGH` confidence means both agree and you should act fast; `MEDIUM` means one signal still caught something real even though the other got evaded, and it's still worth a look -- just not an automatic, page-the-analyst response on its own.
 
---
 
**Artifact for the real stack**: pointed at the real decoy log, this assumes the real log captures `path`, `user_agent`, and `headers` per hit (not just `timestamp`/`source_ip`) -- worth confirming against the actual WFC decoy layer's log format before wiring this in for real:
 
```xml
<localfile>
  <log_format>full_command</log_format>
  <command>/var/ossec/scripts/decoy_visitor_triage.py /home/ghostports/wfc-decoy/logs/decoy.jsonl</command>
  <alias>decoy visitor triage (crawl-order + header fingerprint)</alias>
  <frequency>1800</frequency>
</localfile>
```
 
```xml
<decoder name="wfc-decoy-visitor-suspect">
  <prematch>^DECOY_VISITOR_SUSPECT srcip=</prematch>
</decoder>
<decoder name="wfc-decoy-visitor-suspect-fields">
  <parent>wfc-decoy-visitor-suspect</parent>
  <regex>srcip=(\S+) confidence=(\S+) signals=(.+)$</regex>
  <order>srcip, confidence, signals</order>
</decoder>
```
 
```xml
<group name="wfc_lab,">
  <rule id="100240" level="6">
    <decoded_as>wfc-decoy-visitor-suspect</decoded_as>
    <field name="confidence">^MEDIUM$</field>
    <description>Decoy visitor triage: one signal matched (worth a look) from $(srcip)</description>
    <mitre><id>T1595</id><id>T1595.003</id></mitre>
  </rule>
  <rule id="100241" level="10">
    <decoded_as>wfc-decoy-visitor-suspect</decoded_as>
    <field name="confidence">^HIGH$</field>
    <description>Decoy visitor triage: both signals matched (high confidence automated tooling) from $(srcip)</description>
    <mitre><id>T1595</id><id>T1595.003</id></mitre>
  </rule>
</group>
```
 
**Tuning note**: `MIN_MATCHES = 4` and `MIN_BROWSER_HEADERS = 2` are starting guesses against a 9-entry demo wordlist -- a real recon wordlist often has hundreds of entries, so `MIN_MATCHES` should scale with the real list's size. Also worth allowlisting known-legitimate automated traffic (your own uptime monitors, search engine crawlers) before trusting this to page anyone, since those are automated too and would otherwise trip Signal B.
 
**Next step**: with Labs 1-7 now covering regular-interval beaconing, jitter-tolerant statistical detection, canary-hash tampering, brute-force thresholds, cron persistence gaps, the auditd watch-rule gap, and now structural decoy-visitor triage, the next and final new direction for this series is Lab 8: Pass-the-Hash on Linux (via Samba + Impacket, no Windows/AD required) -- a credential-based technique, rounding the series out beyond timing- and behavior-based detection.
 

