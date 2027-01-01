# Purple Team Labs — Environment Setup

This folder holds the disposable VM setup for running these labs — see the main [Purple Team Labs README](../README.md) for the quick-start commands (`vagrant up`, `vagrant ssh`, etc.).

This file covers one real hurdle you may hit on the way there: installing VirtualBox on a **Linux host** with **UEFI Secure Boot** enabled in firmware.

## System Requirements

- **Host OS:** Linux (this setup was built and tested on Linux Mint), macOS, or Windows — anywhere VirtualBox and Vagrant run. If you're on macOS or Windows, the steps are the same minus the Secure Boot/MOK walkthrough below.
- **RAM:** 8GB minimum on the host, 16GB comfortable. The VM itself is allocated 4GB (set in the `Vagrantfile`), so the host needs enough left over to not choke.
- **CPU:** The VM uses 2 cores — a quad-core host or better is recommended.
- **Disk:** At least 15GB free. The base Ubuntu box, the Wazuh manager package (639MB alone), and VM overhead add up fast.
- **Software:** [VirtualBox](https://www.virtualbox.org/) and [Vagrant](https://www.vagrantup.com/downloads) installed on the host.
- **Network:** An internet connection for the first `vagrant up` — it downloads the base box and installs everything fresh (~5-10 minutes).

## Quick Setup (Linux)

Rather than installing VirtualBox and Vagrant by hand, run the bootstrap script from this folder:

```bash
./install-host-deps.sh
```

It auto-detects your Linux distro family (Debian/Ubuntu/Mint, Fedora/RHEL, or Arch) and installs both. The Debian/Ubuntu/Mint path is tested end-to-end, including the Secure Boot/MOK walkthrough below, which it will guide you through interactively if needed. The Fedora/RHEL and Arch paths are implemented but not yet live-tested.

If you'd rather install manually, or the script doesn't cover your distro, the manual steps (including the Secure Boot details) are below.

## Troubleshooting: VirtualBox + Secure Boot (MOK enrollment)

This only applies to **Linux hosts** — macOS and Windows never hit this, since it's specifically about loading a VirtualBox kernel module into a running Linux kernel. On Linux, whether you hit it depends on whether Secure Boot is enabled in firmware: it's common on modern pre-built machines and Windows/Linux dual-boot setups (often the factory default), but plenty of people disable it, run older non-UEFI hardware, or run Linux in a VM of their own — none of those will see this. If `sudo apt install -y virtualbox` just finishes cleanly with no blue screen, you can skip this whole section. It also only happens once per machine — after your kernel trusts the key, future VirtualBox installs won't ask again.

### What you'll see

Right after `sudo apt install -y virtualbox` finishes downloading packages, a blue text-mode screen appears mid-install:

```
Configuring Secure Boot

Your system has UEFI Secure Boot enabled.

UEFI Secure Boot requires additional configuration to work with third-party drivers.

The system will assist you in configuring UEFI Secure Boot. To permit the use of
third-party drivers, a new Machine-Owner Key (MOK) has been generated. This key now
needs to be enrolled in your system's firmware.
...
<Ok>
```

### Why this happens

VirtualBox needs to load its own kernel modules (`vboxdrv` and a couple of networking modules) directly into your running kernel to actually create and run VMs. Secure Boot's entire job is to refuse to load any kernel module that isn't signed by a key your firmware already trusts — and VirtualBox's modules obviously aren't signed by anything you've trusted yet. So the installer generates a new key (a "Machine-Owner Key," or MOK) on the spot, signs VirtualBox's modules with it, and then needs you to manually tell your firmware to trust that new key — which can only happen through a special firmware-level menu, not from inside Linux itself. That's what this whole flow is doing.

### Step by step

1. On the blue "Configuring Secure Boot" screen, press **Enter** on `<Ok>`.
2. You'll be asked to **set a password** — type anything memorable, confirm it. This is temporary, just for the next step.
3. Let the install finish.
4. **At this point, if you check `systemctl status virtualbox.service`, it will show FAILED** — this is expected, not a bug. The modules are signed, but your currently-running kernel hasn't been told to trust that signature yet. That only happens after the next step.
5. **Reboot:**
   ```bash
   sudo reboot
   ```
6. Before Linux loads, a **blue "MOK management"** screen appears (this is firmware-level, outside Linux entirely):
   - Choose **"Enroll MOK"**
   - Choose **"Continue"**
   - Choose **"Yes"**
   - Type the **same password** from step 2
   - It reboots again automatically into your normal desktop
7. **Verify it worked:**
   ```bash
   systemctl status virtualbox.service
   vboxmanage --version
   ```
   You're looking for `Active: active (exited)` (this is the correct, healthy state for this particular service — it loads kernel modules once, then exits; "exited" doesn't mean it failed) and a real version string printed by `vboxmanage` (e.g. `7.2.6_Ubuntu...`).

Once both of those come back clean, VirtualBox is fully working and you can continue on to installing Vagrant and running `vagrant up`.

## Installing Vagrant on Linux Mint

Vagrant isn't in Mint's default repos — it needs to come from HashiCorp's own apt repo. One Mint-specific wrinkle: Mint reports its own codename (e.g. `adrien`) via `lsb_release -cs`, but HashiCorp's repo only publishes for actual Ubuntu codenames. Find your real underlying Ubuntu codename first:

```bash
cat /etc/upstream-release/lsb-release 2>/dev/null | grep CODENAME
```

Then add the repo using that codename explicitly (replacing `resolute` below with whatever yours shows):

```bash
wget -O- https://apt.releases.hashicorp.com/gpg | gpg --dearmor | sudo tee /usr/share/keyrings/hashicorp-archive-keyring.gpg > /dev/null
echo "deb [signed-by=/usr/share/keyrings/hashicorp-archive-keyring.gpg] https://apt.releases.hashicorp.com resolute main" | sudo tee /etc/apt/sources.list.d/hashicorp.list
sudo apt update
sudo apt install -y vagrant
```
