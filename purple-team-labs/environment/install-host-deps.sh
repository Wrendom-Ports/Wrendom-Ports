#!/bin/bash
set -euo pipefail

# install-host-deps.sh -- Purple Team Labs host dependency bootstrap
#
# Tested status (as of 2027-01-01):
#   apt family (Debian/Ubuntu/Mint/Pop/elementary) -- proven end-to-end via a live
#     Linux Mint Live USB test: distro detection, dependency install, and the real
#     interactive Secure Boot/MOK enrollment flow all confirmed working.
#   dnf family (Fedora/RHEL/CentOS/Rocky/Alma) -- implemented, NOT yet live-tested.
#   pacman family (Arch/Manjaro/EndeavourOS) -- implemented, NOT yet live-tested.

echo "=== Purple Team Labs: host dependency bootstrap ==="
echo "Detects your Linux distro family and installs VirtualBox + Vagrant accordingly."
echo "macOS/Windows: see environment/README.md instead -- this script is Linux only."
echo

if [ ! -f /etc/os-release ]; then
  echo "Can't find /etc/os-release -- unsupported or very old distro. See environment/README.md."
  exit 1
fi

# shellcheck disable=SC1091
. /etc/os-release
DISTRO_ID="${ID:-unknown}"
DISTRO_LIKE="${ID_LIKE:-}"

family="unknown"
case " $DISTRO_ID $DISTRO_LIKE " in
  *" debian "*|*" ubuntu "*) family="apt" ;;
  *" fedora "*|*" rhel "*)   family="dnf" ;;
  *" arch "*)                family="pacman" ;;
esac

echo "Detected distro: $DISTRO_ID (family: $family)"
echo

if [ "$family" = "unknown" ]; then
  echo "Distro not recognized as Debian/Ubuntu, Fedora/RHEL, or Arch family."
  echo "See environment/README.md for manual install steps."
  exit 1
fi

echo "--- Installing VirtualBox ---"
if command -v vboxmanage &> /dev/null; then
  echo "VirtualBox already installed ($(vboxmanage --version)), skipping."
else
  case "$family" in
    apt)
      export DEBIAN_FRONTEND=noninteractive
      sudo apt-get update -y || true
      sudo apt-get install -y virtualbox
      ;;
    dnf)
      sudo dnf install -y dnf-plugins-core kernel-devel kernel-headers dkms
      sudo dnf config-manager --add-repo https://download.virtualbox.org/virtualbox/rpm/fedora/virtualbox.repo 2>/dev/null \
        || sudo tee /etc/yum.repos.d/virtualbox.repo > /dev/null <<'EOF'
[virtualbox]
name=VirtualBox
baseurl=https://download.virtualbox.org/virtualbox/rpm/fedora/$releasever/$basearch
enabled=1
gpgcheck=1
gpgkey=https://www.virtualbox.org/download/oracle_vbox_2016.asc
EOF
      sudo dnf install -y VirtualBox-7.1
      ;;
    pacman)
      sudo pacman -Syu --noconfirm
      sudo pacman -S --noconfirm virtualbox virtualbox-host-modules-arch linux-headers
      sudo modprobe vboxdrv || true
      ;;
  esac
  echo
  echo "NOTE: if a blue 'Configuring Secure Boot' screen just appeared (or the kernel module"
  echo "silently fails to load with Secure Boot enabled), that's the signed-module/MOK flow --"
  echo "same root cause on every distro, different wording. Accept it, set a temporary password:"
  echo "  1. sudo reboot"
  echo "  2. At the blue MOK management screen: Enroll MOK -> Continue -> Yes -> enter that password"
  echo "  3. Re-run this script once you're back at the desktop -- it picks up from here."
  echo "Full walkthrough: environment/README.md"
fi

echo
echo "--- Installing Vagrant ---"
if command -v vagrant &> /dev/null; then
  echo "Vagrant already installed ($(vagrant --version)), skipping."
else
  case "$family" in
    apt)
      UBUNTU_CODENAME="$(grep CODENAME /etc/upstream-release/lsb-release 2>/dev/null | cut -d= -f2)"
      if [ -z "$UBUNTU_CODENAME" ]; then
        UBUNTU_CODENAME="$(lsb_release -cs)"
      fi
      echo "Using apt codename: $UBUNTU_CODENAME"
      wget -O- https://apt.releases.hashicorp.com/gpg | gpg --dearmor | sudo tee /usr/share/keyrings/hashicorp-archive-keyring.gpg > /dev/null
      echo "deb [signed-by=/usr/share/keyrings/hashicorp-archive-keyring.gpg] https://apt.releases.hashicorp.com ${UBUNTU_CODENAME} main" \
        | sudo tee /etc/apt/sources.list.d/hashicorp.list
      sudo apt-get update -y || true
      sudo apt-get install -y vagrant
      ;;
    dnf)
      sudo dnf install -y dnf-plugins-core
      sudo dnf config-manager --add-repo https://rpm.releases.hashicorp.com/fedora/hashicorp.repo
      sudo dnf install -y vagrant
      ;;
    pacman)
      sudo pacman -S --noconfirm vagrant
      ;;
  esac
fi

echo
echo "=== Verifying ==="
vagrant --version || true
if vboxmanage --version &> /dev/null; then
  echo "VirtualBox: $(vboxmanage --version) -- working."
  echo
  echo "All set. cd into environment/ and run: vagrant up"
else
  echo "VirtualBox isn't active yet -- this is expected if the Secure Boot MOK enrollment"
  echo "reboot above hasn't happened yet. Reboot, enroll the key, then re-run this script."
fi
