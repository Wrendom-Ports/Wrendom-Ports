# GHOST PORTS | Purple Team Security Engineering Through a Production-Design Lens
 
**Founder | Purple Team Security Engineer | Computer Science Student (Harvard CS50x → Thompson Rivers University) | ISC2 CC · EC-Council EHE | Former Art Department Lead (Film & TV)**
 
---
 
## The Throughline
 
For close to a decade, I was building two things at once. By day, in the Toronto and Vancouver film & TV industry (*Fire Country*, *DC's Legends of Tomorrow*, and others), I built physical environments convincing enough that no one watching could separate the real from the staged. In parallel, off set, I was doing the same restless work on my own systems — standing up networks, breaking them, rebuilding them, tearing down what didn't work and starting again. Ghost Ports isn't a pivot away from one discipline into another; it's the formalization of a track that has been running this whole time, now with the production-design instinct, the systems instinct, and a purple team's discipline of testing what I build — rather than trusting it — fused into one practice.
 
---
 
## The Methodology: Wave Function Collapse
 
A deception layer that treats ambiguous hostile traffic the way quantum mechanics treats superposition: undefined until observed. Traffic that trips a threshold of recon, probing, or brute-force signal — but hasn't yet earned a hard ban — gets transparently redirected at the edge to a decoy backend instead of the real one, with full logging intact on both sides and zero visibility cost. Unlike most deception infrastructure, it isn't built to go dark once triggered — it's built to keep observing, feeding what it harvests back into real detection rule tuning.
 
**[→ Full methodology write-up: WFC_FRAMEWORK.md](./WFC_FRAMEWORK.md)**
 
---
 
## Background
 
Decade+ in Toronto/Vancouver film & television production — Production Design, Art Direction, set build-out, equipment logistics, and team coordination in high-pressure, fixed-deadline environments — run concurrently with a decade of hands-on systems work: building, breaking, and rebuilding networks and infrastructure on my own time. Honours education in American Sign Language & Deaf Studies. Achieving fluency in a signed language means tracking grammar that lives in physical space — classifiers, spatial verb agreement, and multiple referents held and manipulated simultaneously in three-dimensional signing space. This demanding practice of holding spatial and relational structures in your head translates directly into visualizing network topology, multi-node architecture, and traffic flow. Applied now through volunteer technical tutoring in the Deaf and Hard of Hearing community.
 
ISC2 Certified in Cybersecurity (CC); EC-Council Ethical Hacking Essentials (EHE); currently completing Harvard's CS50x, transferring into the Computer Science program at Thompson Rivers University.
 
---
 
## What I Build
 
### Security, Detection & Purple Team Engineering
- Operate a centralized Wazuh SIEM manager on a dedicated host, separate from the application servers it monitors, correlating logs across multiple production services — including root-causing a rule-matching defect that was silently preventing custom detections from firing.
- Run structured purple team engagements against my own environment using **Caldera** for MITRE ATT&CK-mapped adversary emulation in a dedicated, network-isolated lab, with coverage tracked in **VECTR** as a running scorecard of what the detection stack actually catches, misses, and why.
- Enrich detection signal with threat intelligence feeds — **ThreatFox**, **AbuseIPDB** — layered against SIEM telemetry and file integrity monitoring (FIM) on critical application and config paths, to separate real adversary infrastructure from background noise earlier than a standard alert would.
- Configured real-time alerting from the SIEM into a dedicated incident channel, for immediate visibility into high-severity detections outside the console.
- Authored a formal incident response playbook codifying severity tiers mapped to SIEM rule levels, triage procedures, containment actions, and client notification SLAs.
- Built and operate an automated, API-driven threat-response pipeline using **CrowdSec**'s community threat-intelligence feed integrated with a **Cloudflare Workers**-based bouncer, operationalizing real-time IP-based enforcement at the edge without manual intervention.
- Diagnosed a real-IP attribution failure across a multi-service **Docker Compose** deployment — the SIEM's log decoder was silently extracting the reverse proxy's own address instead of the actual client IP from the forwarded-for field — root-caused it down to an invalid regex pattern in a custom decoder, then designed and verified a fix via direct decoder testing before deploying it, so correlation now reflects real client IPs rather than internal proxy addresses.
- Operate a custom incident case-management panel layered on the SIEM — automated alert ingestion, deduplication against the source system's own alert IDs, severity/category normalization, SLA-breach timers with escalation, and a full claim → acknowledge → contain → respond lifecycle per incident. Containment and response actions are deliberately logged by a human responder rather than auto-executed — a design choice made specifically so automated remediation never races against the WFC deception layer's own redirect logic.
- Hardened SSH access across production hosts — key-only authentication, root login disabled, moved off the standard port — backed by a default-deny firewall posture, and ran a Lynis security audit to benchmark the resulting configuration rather than relying on ad hoc hardening steps alone.
 
### The Construct
*(Currently under active redesign — the description below reflects the version being rebuilt, not necessarily what's live today.)*
 
Simulation Design & Principal Engineer of The Construct (https://range.ghostports.com, open beta), a real-time, browser-based cyber-range platform spanning multiple simulation tracks — Linux, Windows forensics, and cloud/AWS investigation among them. Fully responsive down to mobile and packaged as an installable Progressive Web App, so the same CLI-driven investigation runs identically on a phone as on a desktop. CMD+CTRL, its flagship simulation, has players issue live commands against a simulated environment to work through a multi-node investigation, with a second detection-engine side watching how they play. Designed the platform's intrusion-detection system, modeling how a production SOC correlates multiple signal types — signature-based, volume/anomaly-based, and behavioral — into a single alerting pipeline, along with an anti-cheat and progression system so results can't be shared or faked, and tiered difficulty that deepens on the same content without a rebuild. Live sessions run through a Game Master console — a single screen controlling a full class or cohort in real time: instant roster provisioning, a moderated class-wide chat channel, and fully refereed Red vs. Blue Versus matches with real incident-response tradeoffs built into the available responses. 17 labs live as of this writing, including a complete SOC Analyst track, with new content added weekly.
 
### Wave Function Collapse — Deception-Based Early-Warning Tier
A sub-ban enforcement layer: traffic crossing a suspicion threshold — but short of what trips a hard ban — gets rerouted at the edge to a decoy backend, with request/session logging and existing ban enforcement left fully intact on the real side. Each redirect fires its own real-time alert to a dedicated channel, separate from primary SIEM alerting, giving an early, clean read on an attacker's TTPs before they've done anything ban-worthy — without the real system ever entering their field of view. (See full methodology above.)
 
### Current Client Engagements
- **REDACTED**
- Prior contract work in IT support and Windows systems hardening (By The Blade Studio; Apex Contracting)
 
---
 
## Stack
 
| Domain | Technologies |
| :--- | :--- |
| **Detection & SIEM** | Wazuh |
| **Custom Detection Engineering** | Custom decoders & detection rules (Wazuh) |
| **Purple Team / Adversary Emulation** | Caldera (MITRE ATT&CK-mapped emulation), VECTR (coverage tracking) |
| **Threat Intelligence** | ThreatFox, AbuseIPDB, CrowdSec |
| **Incident Response / Case Management** | Custom-built incident panel (Flask, SQLite) — automated ingestion & SLA-driven escalation, human-gated response |
| **Application / Real-Time Stack** | Flask, Flask-SocketIO, service worker + web manifest (PWA) |
| **Threat Intel & Edge Enforcement** | CrowdSec, Cloudflare Workers |
| **Networking** | WireGuard, Nginx (reverse proxy, real-IP correlation) |
| **Systems Hardening** | CIS benchmarks, Linux/Windows baseline hardening |
| **Automation & Scripting** | Python, PowerShell, Bash, REST APIs, webhook-driven alerting |
| **Platforms** | Docker, Docker Compose, systemd, Linux |
 
---
 
*© 2026 Ghost Ports*
 
