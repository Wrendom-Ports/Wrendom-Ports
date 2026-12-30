# Lab 3: Local Brute-Force Threshold Detection

*Purple Team Labs — Lab 3

> **Note:** this lab is fully independent of [Lab 1](./01-loopback-beacon.md) and [Lab 2](./02-canary-hash-tamper.md). Shares no script, state, or mechanism with either.

## Objective

Hands-on practice on both sides of a brute-force attack: running a real password-attack tool (`hydra`) against a dummy login service until it actually finds the correct password, then building the threshold-based Wazuh detection that catches both the attack itself and the successful compromise that follows it.

## MITRE Mapping

- **T1110** (Brute Force) — specifically **T1110.001** (Password Guessing) and **T1110.003** (Password Spraying), both demonstrated below
- **T1078** (Valid Accounts) — once hydra finds the correct password, it has a genuinely valid credential it could reuse, the same way a real attacker's successful brute force hands them legitimate (if stolen) access

## Safety Scope

Loopback only. `hydra` is pointed exclusively at a dummy local Flask service you control, with a fake credential set — no real accounts, no third-party target, no root required.

## Step-by-Step Walkthrough

### 1. Create your lab directory and the dummy login service

```bash
mkdir -p brute-lab
cd brute-lab
cat > login_lab.py <<'EOF'
from flask import Flask, request
import datetime
app = Flask(__name__)

VALID_USER = "admin"
VALID_PASS = "dragon"

@app.route("/login", methods=["POST"])
def login():
    ts = datetime.datetime.now(datetime.timezone.utc).isoformat()
    user = request.form.get("user", "unknown")
    pw = request.form.get("pass", "")
    ip = request.remote_addr
    if user == VALID_USER and pw == VALID_PASS:
        with open("login_lab.log", "a") as f:
            f.write(f"{ts} SUCCESS login user={user} ip={ip}\n")
        return "ok", 200
    with open("login_lab.log", "a") as f:
        f.write(f"{ts} FAIL login attempt user={user} ip={ip}\n")
    return "denied", 401
EOF
```

The script above, `login_lab.py`, is a minimal Flask web app with exactly one endpoint, `/login`. Unlike a pure "always reject" stub, this one has a real (fake) valid credential baked in — `VALID_USER`/`VALID_PASS` — and actually checks the submitted username and password against it. Get it right, and it logs a `SUCCESS` line and returns `"ok", 200`. Get it wrong, and it logs a `FAIL` line the same as before and returns `"denied", 401`. Nothing here touches a real account — the "valid" credential only exists inside this one throwaway script — but it means hydra has an actual password to find, not just an endless wall of rejections.

### 2. Install hydra (if you don't already have it)

```bash
sudo apt install hydra
```

`hydra` is a real, widely-used password-cracking/brute-force tool — the same category of tool an actual attacker would reach for against an exposed login form. Using it here, against our own dummy target only, is the genuine red-team side of this exercise, not a stand-in for it.

### 3. Start the dummy login service

```bash
python3 login_lab.py &
```

Starts the Flask app in the background (`&`), listening on `127.0.0.1:18090`. Backgrounding it keeps your terminal free for the next steps while it keeps running and logging.

### 4. Build a small password wordlist

```bash
printf 'password1\nletmein\nadmin123\nqwerty\nwelcome1\nsummer2026\nP@ssw0rd\niloveyou\ndragon\nmonkey\n' > wordlist.txt
```

Ten common, fake throwaway passwords — with the real one, `dragon`, deliberately buried 9th rather than placed first, so hydra has to actually work through the list rather than getting lucky immediately. Real attacker wordlists are the same idea at far larger scale (thousands to millions of entries) — trimmed here so the lab runs in seconds instead of minutes.

### 5. Run hydra — Password Guessing (one user, many passwords)

```bash
hydra -f -t 1 -l admin -P wordlist.txt 127.0.0.1 -s 18090 http-post-form "/login:user=^USER^&pass=^PASS^:F=denied"
```

This is **T1110.001** (Password Guessing): you pick one specific, known or likely-valid username and try many candidate passwords against it. `-l admin` fixes the username to `admin` (lowercase `-l` = one fixed login name). `-P wordlist.txt` feeds in the password list from Step 4, trying each one in turn against that same account. `-f` tells hydra to stop as soon as it finds a working credential, instead of grinding through the rest of the list pointlessly. `-t 1` runs one attempt at a time instead of hydra's default of several in parallel, so the attempts happen in a predictable, one-at-a-time order you can actually follow. `127.0.0.1 -s 18090` targets our dummy service's address and port. `http-post-form "/login:user=^USER^&pass=^PASS^:F=denied"` tells hydra exactly how to attack a web login form: which endpoint (`/login`), how to fill in the fields (hydra substitutes each attempt into `^USER^`/`^PASS^`), and what text in the response means "this attempt failed" (`F=denied` — matching the literal `"denied"` our Flask app returns on a wrong password).

This time, hydra actually succeeds. Working through the wordlist in order, the first 8 passwords all fail — but the 9th, `dragon`, matches `VALID_PASS`. Right in your terminal, hydra will print something like:

```
[18090][http-post-form] host: 127.0.0.1   login: admin   password: dragon
```

That line is the actual "we got in" moment of a brute-force attack — a genuinely valid credential, found by a real attack tool, not a demonstration of what finding one would look like. With `-f` set, hydra stops immediately after printing it.

### 6. Run hydra — Password Spraying (many users, one password)

```bash
printf 'admin\nroot\nservice\nbackup\nguest\n' > userlist.txt
hydra -L userlist.txt -p password1 127.0.0.1 -s 18090 http-post-form "/login:user=^USER^&pass=^PASS^:F=denied"
```

This is **T1110.003** (Password Spraying) — the inverse pattern from Step 5. Instead of one username with many passwords, this tries one single, commonly-used password (`password1`) across a whole list of usernames. `-L userlist.txt` (capital `-L`) feeds in multiple usernames instead of one; `-p password1` (lowercase `-p`) now fixes the password instead of the username. Real attackers favor this pattern specifically to avoid account lockouts — hitting one account with 10 wrong passwords in a row often trips a lockout policy, but trying the same single password once against 10 different accounts usually doesn't.

This run won't succeed — `password1` isn't the real password, only `dragon` is, and only for `admin`. That's realistic too: a spray doesn't always land, and failing here isn't a flaw in the lab, it's an honest outcome of the technique.

Side by side, the flag pattern is the whole story:
- Guessing: `-l <one user>` + `-P <password list>` → fixed user, many passwords
- Spraying: `-L <user list>` + `-p <one password>` → many users, fixed password

Both commands attack the same dummy `/login` endpoint, using the same `http-post-form "..."` syntax — only the `-l`/`-P` vs `-L`/`-p` flags change, and that single swap is what flips the technique.

### 7. Confirm the log file exists

```bash
ls -la login_lab.log
```

Before searching inside a file, it's worth confirming it's actually there and has content. `ls -la` lists the file with details: its permissions, size in bytes, and when it was last modified. A non-zero size and a recent timestamp confirms both hydra runs actually wrote to it.

### 8. Search the log with grep

```bash
grep FAIL login_lab.log
```

`grep` ("global regular expression print") is one of the most common Linux tools there is — it searches through a file's text and prints back only the lines that match whatever pattern you give it. Here, the pattern is the plain word `FAIL`, so it prints every failed attempt: 8 from the password-guessing run (Step 5, everything before `dragon` was tried) plus 5 from the password-spraying run (Step 6) — 13 lines total, from the named file login_lab.py

Notice what's missing: the one successful login isn't in this list at all, because its log line says `SUCCESS`, not `FAIL`, and grep only prints lines matching the exact pattern you give it. To find that one, search for it specifically:

```bash
grep SUCCESS login_lab.log
```

This should return exactly one line — `user=admin`, the moment `dragon` was accepted. Two different searches, two different (correct) answers, because each one only ever shows you what you actually asked it to find.

### 9. Count the matches instead of reading them all

```bash
grep -c FAIL login_lab.log
grep -c SUCCESS login_lab.log
```

Adding `-c` ("count") tells grep to print just a single number — how many lines matched — instead of printing every matching line itself. You should see `13` for `FAIL` and `1` for `SUCCESS`: 14 total login attempts, exactly one of which actually worked.

### 10. View the whole file for full context

```bash
cat login_lab.log
```

`cat` just prints the entire file's contents, start to finish, with no filtering at all — useful here to see the full picture in order: 8 fails, then 1 success (the password-guessing run), followed by 5 more fails (the password-spraying run) — the complete, real shape of a successful brute-force attack sitting right there in one file.

### 11. Clean up

```bash
pkill -f login_lab.py
cd ~
rm -rf brute-lab
```

## Starting Over

```bash
pkill -f login_lab.py 2>/dev/null
cd ~
rm -rf brute-lab
```

Safe to run even if the folder or process doesn't exist. Start again from Step 1.

## Optional: Remove hydra

If you installed hydra just for this lab and don't want it left on the system afterward:

```bash
sudo apt remove hydra
```

Not required — hydra is a legitimate, general-purpose tool you may want to keep for future labs or other purple-team work. This is only here for anyone who specifically wants a fully clean system with no trace of it installed.

## What It Teaches

Both sides of a complete brute-force engagement: running a real password-attack tool through two distinct techniques (password guessing and password spraying), watching one of them actually succeed and produce a genuinely valid credential, and then building the detection logic that catches not just the failed-attempt pattern but the far more serious "it worked" moment that follows it.

## Run Log — [fill in once run]

_Pending: confirm 13 FAIL + 1 SUCCESS (14 total) logged correctly — 8 fails then a success from the password-guessing run, 5 more fails from the password-spraying run — before building the detection rules._

## Artifact for the Real Stack

Two things worth deploying here: the same failed-login decoder/rule as before, plus a second decoder/rule pair for the successful login — and critically, a correlation rule that fires when a success follows a suspected brute-force burst from the same source. That correlation is the real "money shot" from a detection standpoint: a single success on its own is just a normal login, but a success immediately after a cluster of failures from the same IP is a strong signal of a brute-force that worked.

```xml
<!-- decoders: custom ossec_decoders/local_decoder.xml -->
<decoder name="ptlab-login-fail">
  <prematch>^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}.* FAIL login attempt</prematch>
</decoder>
<decoder name="ptlab-login-fail-fields">
  <parent>ptlab-login-fail</parent>
  <regex>user=(\S+) ip=(\S+)$</regex>
  <order>user, srcip</order>
</decoder>

<decoder name="ptlab-login-success">
  <prematch>^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}.* SUCCESS login</prematch>
</decoder>
<decoder name="ptlab-login-success-fields">
  <parent>ptlab-login-success</parent>
  <regex>user=(\S+) ip=(\S+)$</regex>
  <order>user, srcip</order>
</decoder>
```

```xml
<!-- rules: custom rules/local_rules.xml -->
<group name="purple_team_labs,authentication_failures,">
  <rule id="100220" level="5">
    <decoded_as>ptlab-login-fail</decoded_as>
    <description>Purple Team Lab: failed login attempt</description>
    <mitre><id>T1110.001</id></mitre>
  </rule>
  <rule id="100221" level="10" frequency="8" timeframe="120">
    <if_matched_sid>100220</if_matched_sid>
    <same_source_ip />
    <description>Purple Team Lab: possible brute force (8 failed logins in 120s from one source)</description>
    <mitre><id>T1110.001</id></mitre>
  </rule>
  <rule id="100222" level="5">
    <decoded_as>ptlab-login-success</decoded_as>
    <description>Purple Team Lab: successful login</description>
    <mitre><id>T1078</id></mitre>
  </rule>
  <rule id="100223" level="12" frequency="1" timeframe="300">
    <if_sid>100222</if_sid>
    <if_matched_sid>100221</if_matched_sid>
    <same_source_ip />
    <description>Purple Team Lab: successful login shortly after a suspected brute-force burst from the same source -- likely a successful password attack</description>
    <mitre><id>T1110</id><id>T1078</id></mitre>
  </rule>
</group>
```

Worth noting: `100200`-`100299` is Wazuh's own documented convention for custom rule IDs, not a proprietary range — a reader's own available IDs may differ. The 8-failures/120-second threshold and the 300-second correlation window are reasonable starting points, not validated production values — tune both against real login patterns (and real hydra run timing) before trusting them in production. Rule 100223 is the one that actually matters most in a real environment: it's the difference between "someone's being hammered with failed logins" (concerning, but often noise) and "someone's failed-login burst just turned into a working login" (an active compromise, worth paging someone for).

---

*Part of the [Purple Team Labs](./README.md) series. See also: [Lab 1 — Loopback Beacon Detection](./01-loopback-beacon.md), [Lab 2 — Canary-Hash Tamper Detection](./02-canary-hash-tamper.md), and the [Wave Function Collapse Framework](../WFC_FRAMEWORK.md) write-up.*
