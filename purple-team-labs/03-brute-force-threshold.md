# Lab 3: Local Brute-Force Threshold Detection

*Purple Team Labs — Lab 3

> **Note:** this lab is fully independent of [Lab 1](./01-loopback-beacon.md) and [Lab 2](./02-canary-hash-tamper.md). Shares no script, state, or mechanism with either.

## Objective

Hands-on practice on both sides of a complete brute-force attack: running a real password-attack tool (`hydra`), deliberately paced the way a real attacker throttles their attempts to avoid lockouts, against a dummy login service — until it actually finds the correct password — then building the threshold-based Wazuh detection that catches it.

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
    return "denied", 200

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=18090)
EOF
```

`login_lab.py` is a minimal Flask web app with one endpoint, `/login`, holding a fake valid credential (`VALID_USER`/`VALID_PASS`). It checks the submitted username and password: a match logs `SUCCESS` and returns `"ok"`; anything else logs `FAIL` and returns `"denied"` — both with a normal `200 OK` status, matching how real login forms actually behave (a true `401` is reserved for real browser-level HTTP auth, which almost no web login page uses).

### 2. Install hydra (if you don't already have it)

```bash
sudo apt install hydra
```

`hydra` is a real, widely-used password-cracking/brute-force tool — the same category of tool an actual attacker would reach for against an exposed login form. If Flask isn't already installed either, `sudo apt install python3-flask` gets you that too.

### 3. Start the dummy login service

```bash
python3 login_lab.py > flask_server.log 2>&1 &
```

Starts the Flask app in the background (`&`), listening on `127.0.0.1:18090`. The `> flask_server.log 2>&1` part redirects everything Flask would normally print — its startup banner, and a log line for every single request it handles — into a file instead of onto your screen. Without this, Flask's own output prints into the same terminal you're typing in, and since nothing coordinates the timing between your keystrokes and Flask's background output, the two can visually collide and make your terminal look garbled or broken (it isn't — it's just two things writing to one screen with no traffic cop between them). Redirecting keeps your terminal clean for the rest of the lab. You should just see a job number (`[1] <pid>`) and your prompt return immediately — nothing else.

If you ever want to watch Flask's live activity on purpose, open a *second* terminal and run `tail -f flask_server.log` from inside this same `brute-lab` folder — that's a deliberate, optional choice to watch two things side by side, not something this lab requires.

### 4. Build a realistic password wordlist

```bash
printf 'password1\n123456\n12345678\nqwerty\nletmein\nadmin123\nwelcome1\niloveyou\nmonkey\nfootball\nbaseball\nmaster\nshadow\nsuperman\ntrustno1\nsunshine\ndragon\nmustang\nninja\njordan23\n' > wordlist.txt
```

Twenty common real-world passwords (based on frequently-seen "worst passwords" lists), with the actual valid one, `dragon`, deliberately buried 17th rather than near the top — so hydra has to genuinely work through most of the list, the way it would against a real target where you have no idea where in the list (if anywhere) the right password sits.

### 5. Run hydra — Password Guessing (one user, many passwords, deliberately paced)

```bash
hydra -f -t 1 -c 2 -l admin -P wordlist.txt 127.0.0.1 -s 18090 http-post-form "/login:user=^USER^&pass=^PASS^:F=denied"
```

This is **T1110.001** (Password Guessing): one specific username, many candidate passwords. `-t 1` runs one attempt at a time instead of hydra's default of several in parallel, so the order is predictable. `-c 2` waits 2 seconds between each attempt ("wait time per login attempt") — real attackers throttle brute-force attempts for exactly this reason: going fast risks tripping an account-lockout policy or rate limiter, going slow helps quietly slip under one. You're about to watch roughly 16 failed attempts play out over about 32 seconds before hydra reaches `dragon` and succeeds — long enough to actually see a brute force happen, not just its instant aftermath.

When it finds the password, hydra prints:

```
[18090][http-post-form] host: 127.0.0.1   login: admin   password: dragon
```

and stops immediately (`-f`).

### 6. Run hydra — Password Spraying (many users, one password, fast and parallel)

```bash
printf 'admin\nroot\nservice\nbackup\nguest\n' > userlist.txt
hydra -L userlist.txt -p password1 127.0.0.1 -s 18090 http-post-form "/login:user=^USER^&pass=^PASS^:F=denied"
```

This is **T1110.003** (Password Spraying) — the inverse pattern: one password, many usernames. Notice this command has no `-t 1` or `-c` — left at hydra's defaults, it runs all 5 attempts in parallel, finishing in well under a second. That's a deliberate contrast, not an inconsistency: real password-spraying is often run exactly this way, fast and broad across many accounts simultaneously, specifically to get a wide set of attempts in before anyone notices — a genuinely different attacker posture than the slow, patient, single-account guessing you just watched in Step 5. Because the attempts run in parallel, the order they land in your log may not match the order listed in `userlist.txt` — that's expected, and is itself a notable pattern: several different usernames, from one source, with near-identical timestamps.

This run won't succeed — `password1` isn't the real password, only `dragon` is, and only for `admin`. A spray not landing is a realistic, honest outcome of the technique, not a flaw in the lab.

Side by side, the flag pattern is the whole story:
- Guessing: `-l <one user>` + `-P <password list>` → fixed user, many passwords
- Spraying: `-L <user list>` + `-p <one password>` → many users, fixed password

### 7. Confirm the log file exists

```bash
ls -la login_lab.log
```

`ls -la` lists the file with details: permissions, size, and last-modified time — confirming both hydra runs actually wrote to it.

### 8. Search the log with grep

```bash
grep FAIL login_lab.log
```

`grep` searches through a file's text and prints back only the lines matching your pattern — here, the plain word `FAIL`. You should see 21 lines: 16 from the password-guessing run (Step 5, everything before `dragon` was tried) plus 5 from the password-spraying run (Step 6).

The one successful login won't show up here — its line says `SUCCESS`, not `FAIL`, and grep only prints what you actually ask it to find:

```bash
grep SUCCESS login_lab.log
```

This should return exactly one line — `user=admin`, the moment `dragon` was accepted.

### 9. Count the matches instead of reading them all

```bash
grep -c FAIL login_lab.log
grep -c SUCCESS login_lab.log
```

`-c` ("count") prints just the number of matching lines instead of the lines themselves. You should see `21` for `FAIL` and `1` for `SUCCESS` — 22 total login attempts, exactly one of which worked.

### 10. View the whole file for full context

```bash
cat login_lab.log
```

`cat` prints the entire file start to finish with no filtering — the complete, real shape of this attack in order: 16 paced fails, 1 success, then 5 fast spraying fails.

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

```bash
sudo apt remove hydra
```

Not required — hydra is a legitimate, general-purpose tool you may want to keep for future labs or other purple-team work.

## What It Teaches

A complete, realistically-paced brute-force engagement: a patient, throttled password-guessing attack that actually succeeds, contrasted against a fast, parallel password-spraying attack that doesn't — two genuinely different attacker postures, not just two flag combinations — followed by building the threshold-based detection logic that catches the loud one and, as the Artifact section below gets into, may not catch the quiet one.

## Run Log — [fill in once run]

_Pending: confirm 21 FAIL + 1 SUCCESS (22 total) logged correctly — 16 paced fails then a success from the password-guessing run, 5 fast fails from the password-spraying run._

## Artifact for the Real Stack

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

Worth noting: `100200`-`100299` is Wazuh's own documented convention for custom rule IDs, not a proprietary range. The 8-failures/120-second threshold and the 300-second correlation window are reasonable starting points, not validated production values.

**A real finding worth flagging, not just a caveat:** as written, rule 100221's `frequency="8"` threshold is comfortably cleared by Step 5's paced guessing run (16 fails well within 120 seconds) — but Step 6's spraying run, only 5 failed attempts spread across different accounts, stays *under* that threshold and would not trigger the rule on its own. This is a real, common blind spot in naively-tuned brute-force rules: counting failures per source IP catches a loud attack hammering one account, but can miss a quieter spray that deliberately stays under the frequency floor. Catching that properly needs either a lower threshold (more false positives from ordinary typos) or a smarter correlation that specifically weighs *distinct usernames* from one source — the actual signature of a spray — which is out of scope for this lab's rule, but is exactly the kind of gap a real detection engineer needs to go looking for rather than assume away.

## Tools & Services Used

**Tools (software run during this lab):**
- `hydra` (v9.6) — real password-attack tool; used for both password guessing (Step 5) and password spraying (Step 6)
- Python 3 + Flask — used to build and run the dummy login service (`login_lab.py`)
- `printf`, `grep`, `ls`, `cat` — standard Linux utilities used to build the wordlists and inspect the resulting log

**Services interacted with:**
- The dummy Flask login service itself, `127.0.0.1:18090` — the only "service" this lab touches; entirely local, nothing third-party or production involved

---

*Part of the [Purple Team Labs](./README.md) series. See also: [Lab 1 — Loopback Beacon Detection](./01-loopback-beacon.md), [Lab 2 — Canary-Hash Tamper Detection](./02-canary-hash-tamper.md), and the [Wave Function Collapse Framework](../WFC_FRAMEWORK.md) write-up.*
