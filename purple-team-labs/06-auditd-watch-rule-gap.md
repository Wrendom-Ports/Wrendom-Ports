# Lab 6 (Intermediate): Do These Techniques Actually Show Up in the Logs?

**Status**: Complete -- live-tested end-to-end in the disposable Vagrant VM, 2027-01-01

**What this lab is**: you, by hand, running a few real attacker techniques on the lab VM, then checking whether they actually left a trace. No Caldera here, no agents, nothing automated -- just you, the terminal, and the audit log. (There's a note at the very end about Caldera, but it's just a "here's where this leads later," not something you need for this lab.)

**Why it matters**: Wazuh can be told to watch the audit log. But "watching the log" and "the log actually has something useful in it" are two different things. This lab proves that out -- you'll see firsthand that without the right setup, nothing shows up at all, even though the techniques really ran.

**MITRE techniques you'll run**:
- T1082 -- System Information Discovery (basically: "what am I on? who am I?")
- T1083 -- File and Directory Discovery (poking around the filesystem)
- T1552.001 -- Unsecured Credentials in Files (looking for passwords left lying around)

All low-risk, info-gathering only -- good ones to start with.

**Safety**: everything here runs locally, inside your disposable lab VM, under your own account. Nothing destructive.

**Setup and execution**:

```bash
# This VM doesn't come with auditd installed by default, so grab it first
sudo apt-get update -y
sudo apt-get install -y auditd audispd-plugins
sudo systemctl status auditd

# Check what's being watched right now -- should say "No rules" on a fresh VM
sudo auditctl -l

# Tell auditd to start watching two files, and tag each watch with a label
# (-p r = watch for reads, -k = the label you'll search for later)
sudo auditctl -w /etc/passwd -p r -k wfc-lab-t1082
sudo auditctl -w /etc/shadow -p r -k wfc-lab-t1552

# Now run the actual techniques:

# T1082 - who/what am I on?
uname -a; cat /etc/os-release; whoami; id

# T1083 - look around the filesystem
find /home -maxdepth 3 -type f 2>/dev/null | head -50

# T1552.001 - hunt for passwords in files
grep -ril 'password' /etc 2>/dev/null | head -20
cat /etc/shadow 2>/dev/null  # you'll get "Permission denied" here -- that's expected, not a bug

# Now the important part: did any of that actually get logged?
sudo ausearch -k wfc-lab-t1082
sudo ausearch -k wfc-lab-t1552

# Clean up the watch rules when you're done
sudo auditctl -W /etc/passwd -p r -k wfc-lab-t1082
sudo auditctl -W /etc/shadow -p r -k wfc-lab-t1552
```

**What you should see**: before adding the watch rules, running those commands leaves zero trace anywhere, even with Wazuh collecting the audit log. After adding the rules, the same commands show up clearly when you search by their label. That gap -- collected but empty, versus collected and actually useful -- is the whole point of this lab.

**A gotcha we ran into testing this**: once you add the watch rule on `/etc/shadow`, you'll notice something odd -- even commands that have nothing to do with the lab, like `sudo ausearch` itself, show up as touching `/etc/shadow`. That's not a false alarm in the "something's wrong" sense -- it's just `sudo` checking your password behind the scenes every time you use it, which happens to touch that same file. In a real investigation you'd look at the `comm=` field in the log to tell the difference: `comm="grep"` or `comm="cat"` means someone's actually poking at the file; `comm="sudo"` just means someone typed a sudo command nearby. Good habit to build now.

**Taking this further (optional)**: if you wanted these same two watch rules to survive a reboot, instead of disappearing like the ones above, you'd drop them in a rules file instead of typing them by hand each time:

```
# /etc/audit/rules.d/wfc-custom.rules
-w /etc/passwd -p r -k cred_discovery
-w /etc/shadow -p r -k cred_discovery
```

**Where this leads (not part of this lab)**: later on, once you're comfortable reading real hits vs. real misses in the audit log, the natural next step is running these same three techniques against an actual Caldera target instead of by hand. That's a separate exercise for another day -- nothing here depends on it.
