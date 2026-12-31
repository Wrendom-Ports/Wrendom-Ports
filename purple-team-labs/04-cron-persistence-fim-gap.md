# Lab 4: Cron Persistence — a Real FIM Gap, Not a Hypothetical

*Purple Team Labs — Lab 4

> **Note:** this lab is fully independent of Labs 1-3. Shares no script, state, or mechanism with any of them.

## Objective

Plant a realistic cron-based persistence mechanism the way a real attacker would, using nothing but your own user account — then confront an uncomfortable, very common fact: most file-integrity monitoring (FIM) configurations watch system-level cron files (`/etc/crontab`, `/etc/cron.d/`) but never think to watch user-level crontabs, where this lab's persistence actually lives. This lab isn't a hypothetical gap you're told about — you're going to create the exact artifact, check it against a typical FIM scope, and watch it slip through.

## MITRE Mapping

- **T1053.003** (Scheduled Task/Job: Cron) — using cron as a persistence mechanism, the most common on any Linux host

## Environment/What We'll Need

Steps 1-5 of this lab need nothing but a Linux machine and cron. **Step 6 needs a real Wazuh install** to check against — if you don't already have one, this repo includes a disposable VM with Wazuh pre-installed: see [`environment/`](./environment/) for setup (`vagrant up`, `vagrant ssh`). Everything in this lab was tested inside that VM.

## Safety Scope

No root required for the attack side. This lab uses only your own user-level crontab (`crontab -e`/`crontab -l`), never `/etc/crontab` or any system-wide cron file — so nothing here touches anything outside your own account, and cleanup fully reverses it. (Reading the raw crontab file and the Wazuh config in Steps 5-6 does need `sudo`, since both are root-owned — that's expected, not a sign anything's wrong.)

## Step-by-Step Walkthrough

### 1. Create your lab directory and a "legitimate-looking" payload script

```bash
mkdir -p cron-lab
cd cron-lab
cat > heartbeat.sh <<'EOF'
#!/bin/bash
# Simulates an attacker's "check-in" persistence: a script that quietly
# re-confirms access every few minutes, the way a real implant re-establishes
# itself after a reboot or a killed process.
echo "$(date -u +%FT%TZ) persistence check-in ok" >> "$HOME/cron-lab/heartbeat.log"
EOF
chmod +x heartbeat.sh
```

(`chmod +x` makes the script executable — without this, cron can still "run" it, but it'll fail silently since the OS won't treat the file as a program.)

### 2. Plant the persistence via your user crontab

```bash
(crontab -l 2>/dev/null; echo "* * * * * $HOME/cron-lab/heartbeat.sh") | crontab -
```

This is exactly how a real attacker does it non-interactively (no `crontab -e` text editor needed, which matters for scripted/automated intrusions): `crontab -l` lists your current crontab (if any — `2>/dev/null` silences the error on a brand-new account with none), appends one new line via `echo`, and pipes the combined result back into `crontab -` to install it. The `* * * * *` schedule means "every minute" — unrealistically frequent for a real attacker (who'd want something quieter, like every 15-30 minutes), but convenient for testing this in a few minutes rather than a few hours.

### 3. Confirm the cron job is installed

```bash
crontab -l
```

You should see your new line listed. This is the attacker's view: the persistence is live, scheduled, and will survive your session ending (and, on a real target, a reboot).

### 4. Wait a couple of minutes, then confirm it's actually firing

```bash
sleep 125
cat heartbeat.log
```

You should see 2 (or more) timestamped "persistence check-in ok" lines — proof the cron daemon is actually executing your planted script on schedule, exactly as a real implant's re-activation would.

### 5. Find out where this persistence actually lives on disk

```bash
sudo cat /var/spool/cron/crontabs/$(whoami)
```

This needs `sudo` — the file is root-owned and tightly permissioned, even though it's technically *your* crontab. This is the real file cron reads from — your `crontab -l`/`crontab -e` commands are just a friendly interface over this plain text file. **This is the file FIM needs to be watching if it wants to catch this.**

### 6. Check whether a typical FIM scope would have caught this

```bash
sudo grep -i cron /var/ossec/etc/ossec.conf
```

Run this against your Wazuh agent/manager config. If this comes back with nothing — no output at all — that's the gap confirmed directly: your syscheck scope doesn't mention cron anywhere, not even the common system-level paths, let alone the user-level crontab directory this lab's persistence lives in.

### 7. Clean up

```bash
crontab -r
cd ~
rm -rf cron-lab
```

`crontab -r` removes your entire user crontab outright (safe here since this lab is the only thing in it — on a real system, check `crontab -l` first so you don't wipe something else of yours).

## Starting Over

```bash
crontab -r 2>/dev/null
cd ~
rm -rf cron-lab
```

Safe to run even if nothing exists yet. Start again from Step 1.

## What It Teaches

That "we have FIM" is not the same as "we have FIM watching the right paths." Cron is one of the most common, well-documented persistence techniques there is (T1053.003 is near the top of every "what attackers actually do" list) — and yet cron paths in general, let alone user-level crontabs specifically, are routinely absent from real-world FIM configurations, because default installs ship with a conservative syscheck scope and assume someone will deliberately add anything beyond it.

## Run Log — 2026-12-30

Ran this lab inside the project's disposable Vagrant/Wazuh VM (see [`environment/`](./environment/)). Planted the cron persistence and confirmed it fired correctly: 6 timestamped check-ins at clean 1-minute intervals over roughly 5 minutes. Read the raw crontab file at `/var/spool/cron/crontabs/vagrant` directly (via `sudo`) and confirmed the planted entry sits there in plain text.

**Confirmed finding:** `sudo grep -i cron /var/ossec/etc/ossec.conf` against this VM's fresh, default Wazuh install returned **zero matches** — not `/etc/crontab`, not `/etc/cron.d/`, not `/var/spool/cron/crontabs/`. The default syscheck scope doesn't watch cron anywhere at all, out of the box. This is a stronger version of the gap than the lab originally anticipated: it's not just that user crontabs specifically get missed — a stock install misses cron entirely, full stop, until someone deliberately adds it.

## Artifact for the Real Stack

A genuinely deployable fix — closing exactly the gap this lab demonstrates:

```xml
<!-- FIM scope addition, ossec.conf <syscheck> block -->
<directories realtime="yes" report_changes="yes" restrict="^[a-zA-Z0-9_-]+$">/var/spool/cron/crontabs</directories>
<directories realtime="yes" report_changes="yes">/etc/cron.d,/etc/crontab</directories>
```

The `restrict` attribute on the first line limits monitoring to filenames matching that pattern (ordinary usernames) — a small hardening touch so the rule doesn't choke on any unexpected file that shows up in that directory. The second line covers the system-level cron locations too, since this lab's finding showed neither was present by default. Once both are in scope, Wazuh's built-in FIM rules (the same 55xx range Lab 2 relies on) fire automatically whenever any crontab — user or system — is added to or modified, no custom rule needed, just the scope addition itself.

**Worth noting:** this is the one lab in the series where the "finding" isn't something built and demonstrated in a sandbox — it's a direct, actionable gap-check you can run against your own real Wazuh deployment in Step 6, and a real config change in the Artifact section above that you can actually apply.

## Tools & Services Used

**Tools (software run during this lab):**
- `crontab` — used to install, list, and remove the lab's persistence mechanism
- `cat`, `grep`, `chmod`, `sudo` — used to build the payload script, inspect the raw crontab file, and check the FIM scope
- `cron` (the daemon itself) — executes the planted job on schedule; nothing in this lab calls it directly, it runs in the background the whole time

**Services interacted with:**
- The local cron daemon (`cron`/`crond`) — entirely local, user-scoped, nothing third-party or networked involved
- The local Wazuh manager (read-only, config inspection only — nothing in this lab writes to it)

---

*Part of the [Purple Team Labs](./README.md) series. See also: [Lab 1 — Loopback Beacon Detection](./01-loopback-beacon.md), [Lab 2 — Canary-Hash Tamper Detection](./02-canary-hash-tamper.md), [Lab 3 — Local Brute-Force Threshold Detection](./03-brute-force-threshold.md), and the [Wave Function Collapse Framework](../WFC_FRAMEWORK.md) write-up.*
