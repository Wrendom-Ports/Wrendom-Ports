# GHOST PORTS | Security Engineering Through a Production-Design Lens

**Founder | Security & Infrastructure Engineer | ISC2 C|C · EC-Council E|HE · CompTIA Security+ (In Progress) | Former Art Department Lead (Film & TV)**

---

## The Throughline

For close to a decade, I was building two things at once. By day, in the Toronto and Vancouver film & TV industry (*Fire Country*, *DC's Legends of Tomorrow*, and others), I built physical environments convincing enough that no one watching could separate the real from the staged. In parallel, off set, I was doing the same restless work on my own systems — standing up networks, breaking them, rebuilding them, tearing down what didn't work and starting again. Ghost Ports isn't a pivot away from one discipline into another; it's the formalization on a track that has been running this whole time, now with the production-design instinct and the systems instinct fused into one practice.

---

## The Methodology: Wave Function Collapse

The name borrows a concept from quantum mechanics — a system in superposition resolves to one definite state only once it's observed — and applies it as a design principle, not a literal mechanism. Traffic that trips a defined threshold of recon, probing, or brute-force signal — but hasn't yet crossed the line into a hard ban — gets transparently redirected at the edge to a decoy backend instead of the real one. Nothing about the response tells the client it's happened; full request and session logging continues unchanged on both sides, so the switch costs zero visibility. The attacker's next move resolves against a convincing fake system, while the real one stays out of view entirely.

The production-design background is what makes the decoy side hold up under scrutiny, not just a first glance: the same instinct that makes a set survive a close-up is what makes a honeypot survive an attacker probing it from more than one angle. And the design intent here cuts against the usual deception playbook — this isn't infrastructure built to go dark or disappear once triggered. It's built specifically to keep observing: the decoy exists to harvest clean signal on an attacker's TTPs post-redirect, not to quietly get rid of them. A system you can't see is a system you can't defend, so the goal is misdirection **with** full observability, not instead of it.

---

## Background

Decade+ in Toronto/Vancouver film & television production — set build-out, equipment logistics, and team coordination in high-pressure, fixed-deadline environments — run concurrently with a decade of hands-on systems work: building, breaking, and rebuilding networks and infrastructure on my own time. Honours Certificate in American Sign Language & Deaf Studies (George Brown College). Achieving fluency in a signed language means tracking grammar that lives in physical space — classifiers, spatial verb agreement, and multiple referents held and manipulated simultaneously in three-dimensional signing space. This demanding practice of holding spatial and relational structures in your head, carries directly into visualizing network topology, multi-node architecture, and traffic flow. Applied now through volunteer, technical tutoring for the Deaf and Hard of Hearing community. ISC2 Certified in Cybersecurity; EC-Council Ethical Hacking Essentials; currently studying toward CompTIA Security+.

---

## What I Build

### Security & Detection Engineering
- Operate a centralized Wazuh SIEM manager on a dedicated host, separate from the application servers it monitors, correlating logs across multiple production services — including root-causing a rule-matching defect that was silently preventing custom detections from firing.
- Configured real-time alerting from the SIEM into a dedicated incident channel, for immediate visibility into high-severity detections outside the console.
- Authored a formal incident response playbook codifying severity tiers mapped to SIEM rule levels, triage procedures, containment actions, and client notification SLAs.
- Built and operate an automated, API-driven threat-response pipeline using **CrowdSec**'s community threat-intelligence feed integrated with a **Cloudflare Workers**-based bouncer, operationalizing real-time IP-based enforcement at the edge without manual intervention.
- Fixed real-IP attribution gaps across a multi-service **Docker Compose** deployment so SIEM correlation reflects actual client IPs rather than internal proxy addresses.

### The Construct
Simulation Design & Principal Engineer of The Construct ([range.ghostports.com](https://range.ghostports.com), currently in open beta), a real-time, browser-based cyber-range platform spanning multiple simulation tracks — Linux, Windows forensics, and cloud/AWS investigation among them. CMD+CTRL, its flagship simulation, has players issue live commands against a simulated environment to work through a multi-node investigation, with a second detection-engine side watching how they play. Designed the platform's intrusion-detection system, modeling how a production SOC correlates multiple signal types — signature-based, volume/anomaly-based, and behavioral — into a single alerting pipeline, along with an anti-cheat and progression system so results can't be shared or faked, and tiered difficulty that deepens on the same content without a rebuild. Live sessions run through a Game Master console — a single screen controlling a full class or cohort in real time: instant roster provisioning, a moderated class-wide chat channel, and fully refereed Red vs. Blue Versus matches with real incident-response tradeoffs built into the available responses. 17 labs live as of this writing, including a complete SOC Analyst track, with new content added weekly.

### Wave Function Collapse — Deception-Based Early-Warning Tier
A sub-ban enforcement layer: traffic crossing a suspicion threshold — but short of what trips a hard ban — gets rerouted at the edge to a decoy backend, with request/session logging and existing ban enforcement left fully intact on the real side. Gives an early, clean read on an attacker's TTPs before they've done anything ban-worthy, without the real system ever entering their field of view. Live in production across both The Construct and ghostports.com.

### Current Client Engagements
- **M.K. Bureautique** 
- Prior contract work in IT support and Windows systems hardening (By The Blade Studio; Apex Contracting)

---

## Stack

| Domain | Technologies |
| :--- | :--- |
| **Detection & SIEM** | Wazuh |
| **Threat Intel & Edge Enforcement** | CrowdSec, Cloudflare Workers, Cloudflare KV |
| **Networking** | WireGuard, Nginx (reverse proxy, real-IP correlation) |
| **Automation & Scripting** | Python, PowerShell, Bash |
| **Platforms** | Docker, Docker Compose, systemd, Linux |

---

*© 2026 Ghost Ports*
