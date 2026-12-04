#!/usr/bin/env bash
# The Polymarket executor's server, part 1: the code, Python and the executor's libraries (Ubuntu or Debian).
# Paste this as your normal user (on AWS: ubuntu), with no sudo in front; it asks for sudo where it needs it:
#
#   curl -fsSL https://raw.githubusercontent.com/jpcpais01/AGI-Trading-Bot/main/poly/server-setup.sh | bash
#
# It touches no key. Part 2 is yours: `executor.py setup`, `check --order` and `install` (poly/AWS.md).
# Safe to run again: it then updates the code (a fast-forward pull) and the libraries.
set -euo pipefail

main() {   # the whole file is read before anything runs: a cut-off download does nothing
  if [ "$(id -u)" -eq 0 ]; then
    echo "Run this as your normal user (on AWS: ubuntu), not as root: the executor and its key belong to that user."
    exit 1
  fi
  local repo="$HOME/AGI-Trading-Bot"
  local env=(DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=a)   # no questions, no service-restart menus

  echo "== 1/4 System packages: git, Python's venv, automatic security updates"
  echo "   (a new server updates itself for its first few minutes; this waits for it)"
  local i
  for i in $(seq 60); do
    if sudo "${env[@]}" apt-get update -q >/dev/null 2>&1; then break; fi
    if [ "$i" -eq 60 ]; then echo "apt-get update kept failing: run 'sudo apt-get update' to see why."; exit 1; fi
    sleep 5
  done
  sudo "${env[@]}" apt-get -o DPkg::Lock::Timeout=900 install -y -q git python3-venv unattended-upgrades >/dev/null

  echo "== 2/4 Security patches install themselves; the server restarts at 04:30 UTC only when a patch needs it"
  sudo tee /etc/apt/apt.conf.d/52poly-executor >/dev/null <<'EOF'
// Written by poly/server-setup.sh: daily security updates, and a restart at 04:30 UTC when one needs it.
// The executor's timer starts again on its own after a restart.
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
Unattended-Upgrade::Automatic-Reboot "true";
Unattended-Upgrade::Automatic-Reboot-Time "04:30";
EOF

  echo "== 3/4 The code: $repo"
  if [ -d "$repo/.git" ]; then
    git -C "$repo" pull --ff-only -q
  else
    git clone -q https://github.com/jpcpais01/AGI-Trading-Bot "$repo"
  fi

  echo "== 4/4 Python and the executor's libraries (about a minute)"
  [ -x "$repo/.venv-poly/bin/python" ] || python3 -m venv "$repo/.venv-poly"
  "$repo/.venv-poly/bin/pip" install -q --disable-pip-version-check -r "$repo/poly/requirements-executor.txt"
  "$repo/.venv-poly/bin/python" -c "import polymarket, eth_account"

  echo
  echo "Done: $("$repo/.venv-poly/bin/python" --version) with the executor's libraries, code at $(git -C "$repo" log -1 --format='%h (%cs)')."
  echo "Next, part 2 (it asks for your keys, hidden as you paste):"
  echo "  cd ~/AGI-Trading-Bot && .venv-poly/bin/python poly/executor.py setup"
}

main "$@"
