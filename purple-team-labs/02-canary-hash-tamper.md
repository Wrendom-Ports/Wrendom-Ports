# Lab 2: Canary-Hash Tamper Detection

*Purple Team Labs — Lab 2

> **Note:** this lab is fully independent of [Lab 1's beacon exercise](./01-loopback-beacon.md). It was originally run in the same session for convenience, but shares no script, state, or mechanism with it — don't read anything correlated between the two.

## Objective

Hands-on practice with file-integrity monitoring (FIM) — using a cryptographic hash to detect when a file has been tampered with — on a fully isolated target. No production system, no third party, no real risk.

## MITRE Mapping

- Conceptually parallels **T1565.001** — Stored Data Manipulation, though this lab is detection-only, not an actual attack

## Safety Scope

No root required. No third-party targets. Runs entirely in a throwaway directory, cleaned up at the end.

## Step-by-Step Walkthrough

### 1. Create your lab directory

```bash
mkdir -p canary-lab/evidence
cd canary-lab
```

(Deliberately a different folder name from Lab 1's `apt-sim-lab` — these two labs are fully independent, so they shouldn't share a directory. Mixing them up risks one lab's cleanup commands accidentally deleting the other's evidence.)

### 2. Create the canary file and take a baseline hash

```bash
printf 'CANARY-LAB-ONLY fictional record\n' > canary.txt
sha256sum canary.txt | tee evidence/baseline.sha256
```

The `printf` command writes the exact text in quotes into a new file: here, one line reading `CANARY-LAB-ONLY fictional record` (the `\n` just tells it to end that line with a newline, the same as pressing Enter). The `>` creates `canary.txt` and puts that line inside it — so the file is not empty, it just holds a short, obviously-fake placeholder line, since nothing about its content matters for this lab, only whether it changes later.

The canary file acts as bait, though it's worth being precise about what kind: a real [canary token](https://canarytokens.org/) (Canarytokens.org's term) usually triggers on *access* — opening a document, resolving a DNS lookup, using a fake credential — via an outbound callback, and for that to work it typically needs to look realistic and enticing, not empty. This lab's `canary.txt` tests a different mechanism: file-integrity monitoring (FIM), which detects "something has been altered in this file," NOT "was this file accessed or opened" the way a Canary Token would. The file doesn't need to look enticing here, because nothing is being lured into opening it — this lab only needs something whose hash changes if it's touched. So "canary" here describes the shared decoy spirit (a fake thing meant to reveal unauthorized interaction), not a literal implementation of a Canarytokens.org-style token. `sha256sum` takes a cryptographic fingerprint — a [SHA-256](https://csrc.nist.gov/publications/detail/fips/180/4/final) hash, part of NIST's official Secure Hash Standard (FIPS 180-4) — of the file right now, while it's still clean, and saves that fingerprint to `evidence/baseline.sha256`.

### 3. Verify the baseline checks out

```bash
sha256sum -c evidence/baseline.sha256
```

This re-hashes `canary.txt` and compares it against the saved baseline. You should see `canary.txt: OK` — confirming the baseline was captured correctly before you touch the file.

### 4. Tamper the file and confirm detection

```bash
cp canary.txt canary.bak && echo unexpected >> canary.txt
cat canary.txt
sha256sum -c evidence/baseline.sha256
```

This backs up the clean file to a file called `canary.bak`, then deliberately alters the original `canary.txt` file via the echo command (appending, not overwriting, so the original line is still in there too). The `cat` lets you see the actual change with your own eyes — you should see both the original line and the new "unexpected" line now sitting in the file together. The hash check should now report `canary.txt: FAILED` — this is the moment file-integrity monitoring is supposed to catch, and you've just watched cause and effect back to back: the content changed, and the hash caught it.

### 5. Restore and confirm recovery

```bash
mv canary.bak canary.txt && sha256sum -c evidence/baseline.sha256
```

Restores the original file from the backup. The hash check should flip back to `canary.txt: OK`.

### 6. Clean up

```bash
rm -rf evidence/baseline.sha256 canary.txt
```

Optional — nothing here needs to persist.

## Starting Over

If you get stuck partway through, this resets you to a clean slate regardless of which step you were on:

```bash
cd ~
rm -rf canary-lab
```

Safe to run even if the folder doesn't exist. Start again from Step 1.

## What It Teaches

Basic file-integrity/canary-hash monitoring — the same underlying idea as Wazuh's syscheck/FIM — and a disciplined confirm/verify/not-tested evidence standard.

## Run Log — 2026-12-29

Created the canary file with a SHA-256 baseline, tampered it, and confirmed the hash check correctly flipped to `FAILED`; restored it and confirmed the check returned to `OK`.

## Artifact for the Real Stack

An FIM scope addition for the canary file — genuinely deployable, not hypothetical:

```xml
<!-- FIM scope addition, ossec.conf <syscheck> block -->
<directories realtime="yes" report_changes="yes">/home/<user>/canary-lab/canary.txt</directories>
```

The canary file needs no custom rule — once it's in the syscheck scope, Wazuh's built-in FIM rules (55xx range) fire automatically on tamper/restore.

## Tools & Services Used

**Tools (software run during this lab):**
- `printf`, `cat` — used to create the canary file and inspect it after tampering
- `sha256sum` — used to take the baseline hash and verify it on demand
- `cp`, `mv`, `echo` — used to back up, tamper, and restore the file

**Services interacted with:**
- None. This lab is purely local filesystem operations — no network service, no listening port, nothing running in the background at any point. A deliberate contrast with Labs 1 and 3, which both stand up a local service to attack/monitor.

---

*Part of the [Purple Team Labs](./README.md) series. See also: [Lab 1 — Loopback Beacon Detection](./01-loopback-beacon.md), and the [Wave Function Collapse Framework](../WFC_FRAMEWORK.md) write-up.*
