# Purple Team Labs

A series of hands-on, purple-team-focused labs — each one pairs a real offensive action (red) with the detection logic built to catch it (blue), run entirely in isolated, throwaway environments. No production systems, no third-party targets.

Every lab follows the same shape: a safety-scoped walkthrough you can actually run, a MITRE ATT&CK mapping, a real Wazuh decoder/rule artifact for the detection side, and a "Tools & Services Used" breakdown of exactly what touched what.

## Labs

| # | Lab | MITRE Mapping | Status |
|---|-----|----------------|--------|
| 1 | [Loopback Beacon Detection](./01-loopback-beacon.md) | T1071.001 / T1573 (C2 Communication) | ✅ Complete |
| 2 | [Canary-Hash Tamper Detection](./02-canary-hash-tamper.md) | T1565.001 (Stored Data Manipulation) | ✅ Complete |
| 3 | [Local Brute-Force Threshold Detection](./03-brute-force-threshold.md) | T1110.001 / T1110.003 (Brute Force), T1078 (Valid Accounts) | ✅ Complete |
| 4 | [Cron Persistence — a Real FIM Gap, Not a Hypothetical](./04-cron-persistence-fim-gap.md) | T1053.003 (Scheduled Task/Job: Cron) | ✅ Complete |
| 5 | [Beacon-Interval Analysis — Catching What Cadence Alone Misses](./05-beacon-interval-analysis.md) | T1071.001 / T1573 (C2 Communication) | ✅ Complete |
| 6 | Manual Atomic Technique Walkthrough + auditd | T1082 / T1083 / T1552.001 | 🔜 Planned |
| 7 | Statistical Beacon Detection on the WFC Decoy Log | T1071.001 / T1573 (C2 Communication) | 🔜 Planned |

## What These Labs Are

Each lab is designed to be run start-to-finish on a disposable local environment — no real accounts, no shared infrastructure, nothing that outlives the lab's own cleanup step. The goal isn't just "run a tool" — it's understanding both sides of the same event: what the attack actually looks like on the wire/in the logs, and what specific detection logic turns that into an alert (and just as importantly, where that detection logic has blind spots).

## Series Conventions

## Series Conventions

- Custom Wazuh decoder/rule IDs in this series use the `100200`–`100299` range (Wazuh's own documented convention for custom rules, not anything proprietary).
- Every lab includes a "Starting Over" reset block and a cleanup step, so a lab can be safely abandoned mid-way and re-run from scratch.
- Every lab closes with a "Tools & Services Used" section — a plain accounting of every piece of software run and every service touched, for transparency.
- Labs reach for an industry-standard tool when one actually fits the job — `hydra` for brute force in Lab 3, no reason to reinvent that — but when a lab's detection idea doesn't have an off-the-shelf tool built for it, a new one gets built, and kept as its own file in the repo when it's genuinely useful beyond that one lab (`beacon_analyzer.py` from Lab 5, for instance).

## Running These Labs Yourself

Labs 1-3 need nothing beyond Python 3, Flask, and `hydra` — any Linux machine, VM, or even WSL will run them as-is.

Lab 4 onward checks against a real Wazuh install (specifically, whether certain paths are in its FIM/syscheck scope), so from here on you'll get the most out of these labs with Wazuh actually installed somewhere.

**The easiest way to get a ready environment:** this repo includes a disposable VM setup under [`environment/`](./environment/), using [Vagrant](https://www.vagrantup.com/). It builds a clean Ubuntu VM with Wazuh, Python/Flask, and hydra already installed — nothing touches your own machine.

```bash
cd purple-team-labs/environment
vagrant up          # first run: ~5-10 minutes, installs everything
vagrant ssh          # log into the lab VM
```

Your lab files are synced in at `~/purple-team-labs` inside the VM, so you can edit a lab on your host machine and re-run it inside the VM immediately.

Since the whole point of these labs is to run them, inspect the result, then reset — save a clean checkpoint right after your first `vagrant up`, and restore it instead of rebuilding from scratch each time:

```bash
vagrant snapshot save clean       # do this once, right after provisioning
vagrant snapshot restore clean    # do this after each lab, instead of vagrant destroy
```

`vagrant destroy` tears the whole thing down completely if you're done for good.

**Prerequisites:** [VirtualBox](https://www.virtualbox.org/) and [Vagrant](https://www.vagrantup.com/downloads) installed on your own machine. Everything else is handled by the provisioning script. If VirtualBox prompts about UEFI Secure Boot during install, see [`environment/README.md`](./environment/README.md) for a full walkthrough of that one-time step.

---

*Part of [Wrendom-Ports](../README.md). See also the [Wave Function Collapse Framework](../WFC_FRAMEWORK.md) write-up.*
