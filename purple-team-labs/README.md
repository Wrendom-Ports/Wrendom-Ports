# Purple Team Labs

A series of hands-on, purple-team-focused labs — each one pairs a real offensive action (red) with the detection logic built to catch it (blue), run entirely in isolated, throwaway environments. No production systems, no third-party targets.

Every lab follows the same shape: a safety-scoped walkthrough you can actually run, a MITRE ATT&CK mapping, a real Wazuh decoder/rule artifact for the detection side, and a "Tools & Services Used" breakdown of exactly what touched what.

## Labs

| # | Lab | MITRE Mapping | Status |
|---|-----|----------------|--------|
| 1 | [Loopback Beacon Detection](./01-loopback-beacon.md) | T1071.001 / T1573 (C2 Communication) | ✅ Complete |
| 2 | [Canary-Hash Tamper Detection](./02-canary-hash-tamper.md) | T1565.001 (Stored Data Manipulation) | ✅ Complete |
| 3 | [Local Brute-Force Threshold Detection](./03-brute-force-threshold.md) | T1110.001 / T1110.003 (Brute Force), T1078 (Valid Accounts) | ✅ Complete |
| 4 | Cron Persistence — a Real FIM Gap, Not a Hypothetical | T1053.003 (Scheduled Task/Job: Cron) | 🔜 In progress |
| 5 | Beacon-Interval Network Analysis | T1071.001 / T1573 (C2 Communication) | 🔜 Planned |
| 6 | Manual Atomic Technique Walkthrough + auditd | T1082 / T1083 / T1552.001 | 🔜 Planned |
| 7 | Statistical Beacon Detection on the WFC Decoy Log | T1071.001 / T1573 (C2 Communication) | 🔜 Planned |

## What These Labs Are

Each lab is designed to be run start-to-finish on a disposable local environment — no real accounts, no shared infrastructure, nothing that outlives the lab's own cleanup step. The goal isn't just "run a tool" — it's understanding both sides of the same event: what the attack actually looks like on the wire/in the logs, and what specific detection logic turns that into an alert (and just as importantly, where that detection logic has blind spots).

## Series Conventions

- Custom Wazuh decoder/rule IDs in this series use the `100200`–`100299` range (Wazuh's own documented convention for custom rules, not anything proprietary).
- Every lab includes a "Starting Over" reset block and a cleanup step, so a lab can be safely abandoned mid-way and re-run from scratch.
- Every lab closes with a "Tools & Services Used" section — a plain accounting of every piece of software run and every service touched, for transparency.

---

*Part of [Wrendom-Ports](../README.md). See also the [Wave Function Collapse Framework](../WFC_FRAMEWORK.md) write-up.*
