# Purple Team Labs — Environment Setup

This folder holds the disposable VM setup for running these labs — see the main [Purple Team Labs README](../README.md) for the quick-start commands (`vagrant up`, `vagrant ssh`, etc.).

This file covers one real hurdle you're likely to hit on the way there: installing VirtualBox on a machine with **UEFI Secure Boot** enabled.

## Troubleshooting: VirtualBox + Secure Boot (MOK enrollment)

If your machine has Secure Boot enabled (most modern Windows/Linux dual-boot and pre-built machines do by default), installing VirtualBox will trigger a one-time setup step before it can actually work. Here's what you'll see, why it happens, and exactly how to get through it.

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
