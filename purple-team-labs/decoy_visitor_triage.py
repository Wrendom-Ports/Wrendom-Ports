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
