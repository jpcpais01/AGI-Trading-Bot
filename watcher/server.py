#!/usr/bin/env python3
"""Both move watchers on João's always-on server (poly/AWS.md, Part D): a systemd timer runs them every 10 minutes.

GitHub's free scheduler started the watcher workflow (.github/workflows/watcher.yml) once in its first 18 hours
(2026-12-04), so the watchers moved onto the server that already runs the Polymarket executor:
  * watcher/watch.py, the equity desk's, which wakes the "Claude desk: event session" scheduled task, and
  * watcher/poly_watch.py, the Polymarket council's, which wakes the "Polymarket event council" one.
They run side by side as a throwaway user of their own (systemd's DynamicUser) that cannot see /home, so the
executor's session key is out of their reach. They hold no key: only the two tasks' API trigger tokens, in a file
only root can read, and each watcher is handed its own token and never the other's.

Each run uses the latest main, as each GitHub Actions run did: a short pinned script (written by `install`) brings
the service's own copy of main up to date and hands over to this file's `run`, which fetches both journal branches
(the last copy stays when a fetch fails) and runs the two watchers. Their cooldowns persist in the service's folder.

On the server, as ubuntu (the guide gives the line):
  curl -fsSL https://raw.githubusercontent.com/jpcpais01/AGI-Trading-Bot/main/watcher/server.py | python3 - install
then the same with `status` (the schedule, the triggers and the last run) or `uninstall` (stops it and deletes the
tokens, the code copy and the cooldowns) in place of `install`.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

REPO = "https://github.com/jpcpais01/AGI-Trading-Bot"
UNIT = "desk-watchers"
UNIT_DIR = Path("/etc/systemd/system")
ENV_FILE = Path("/etc/desk-watchers.env")          # the two triggers: root reads it and hands it to the service
BOOT = Path("/usr/local/lib/desk-watchers/run")    # the pinned part: update the copy of main, then hand over to it
EVERY, OFFSET = 10, 5                              # minutes: :05, :15, ...: between the executor's runs (:00, :10)
RUN_LIMIT = 240                                    # seconds a watcher may take (the desk's backs off through 429s)
GIT_LIMIT = 120                                    # seconds a fetch may take
DESK_BRANCH, POLY_BRANCH = "claude/desk-journal", "claude/poly-journal"
# What each watcher reads from its journal branch: the files .github/workflows/watcher.yml copies (a test checks).
# The desk's get the workflow's stand-ins when the branch has none.
DESK_FILES = {"journal/state.json": ("state.json", "{}"), "journal/trades.jsonl": ("trades.jsonl", "")}
POLY_FILES = ("ledger/tickets.jsonl", "ledger/forecasts.jsonl", "ledger/outcomes.jsonl", "state.json")
SCRIPTS = {"desk": "watcher/watch.py", "poly": "watcher/poly_watch.py"}
# Each watcher's scheduled task (claude.ai/code/routines) and the variables that hold its API trigger.
TRIGGERS = {"poly": ("Polymarket event council", "POLY_ROUTINE_FIRE_URL", "POLY_ROUTINE_TOKEN"),
            "desk": ("Claude desk: event session", "ROUTINE_FIRE_URL", "ROUTINE_TOKEN")}
PRIVATE = {"HL_ACCOUNT_ADDRESS"} | {v for _, *keys in TRIGGERS.values() for v in keys}
SET_LINE = {"poly": "delivery: the event council's trigger is set",   # poly_watch.py prints this line itself
            "desk": "delivery: the event session's trigger is set"}


# ---------------------------------------------------------------- run: the service's job, every 10 minutes

def sh(*cmd: str, timeout: float = GIT_LIMIT) -> subprocess.CompletedProcess:
    """A command's result (bytes); a command that could not start or overran comes back as exit 124."""
    try:
        return subprocess.run(list(cmd), capture_output=True, timeout=timeout, env={**os.environ, "TZ": "UTC"})
    except (OSError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(list(cmd), 124, b"", str(e).encode())


def fetch(repo: Path, branches: tuple[str, ...]) -> dict[str, bool]:
    """Bring origin/<branch> up to date: one request, or one per branch when one of them fails."""
    spec = {b: f"+refs/heads/{b}:refs/remotes/origin/{b}" for b in branches}
    base = ("git", "-C", str(repo), "fetch", "-q", "--depth", "1", "origin")
    if sh(*base, *spec.values()).returncode == 0:
        return dict.fromkeys(branches, True)
    return {b: sh(*base, s).returncode == 0 for b, s in spec.items()}


def stamp(repo: Path, ref: str) -> str:
    """'<hash> from <UTC time>' of a commit, '' when there is none."""
    r = sh("git", "-C", str(repo), "show", "-s", "--format=%h from %cd", "--date=format-local:%Y-%m-%d %H:%M UTC",
           ref)
    return r.stdout.decode(errors="replace").strip() if r.returncode == 0 else ""


def extract(repo: Path, ref: str, path: str) -> tuple[str, bytes]:
    """('ok', content); ('missing', b'') when the branch has no such file; ('error', b'') when git could not say (no
    copy of the branch yet, or a blob it could not download)."""
    ls = sh("git", "-C", str(repo), "ls-tree", "--name-only", ref, "--", path)
    if ls.returncode:
        return "error", b""
    if not ls.stdout.strip():
        return "missing", b""
    show = sh("git", "-C", str(repo), "show", f"{ref}:{path}")
    return ("ok", show.stdout) if show.returncode == 0 else ("error", b"")


def write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def desk_journal(repo: Path, state: Path) -> dict[str, Path]:
    """The desk's state.json and trades.jsonl, from the last fetched copy of its journal branch."""
    out = {}
    for src, (name, stand_in) in DESK_FILES.items():
        dest = state / "desk" / name
        how, data = extract(repo, f"refs/remotes/origin/{DESK_BRANCH}", src)
        if how == "ok":
            write(dest, data)
        elif how == "missing" or not dest.exists():
            write(dest, stand_in.encode())
        out[src] = dest
    return out


def poly_journal(repo: Path, state: Path) -> Path:
    """The council's ledger and state, from the last fetched copy of its journal branch."""
    root = state / "poly_journal"
    (root / "ledger").mkdir(parents=True, exist_ok=True)
    for f in POLY_FILES:
        how, data = extract(repo, f"refs/remotes/origin/{POLY_BRANCH}", f"poly_journal/{f}")
        if how == "ok":
            write(root / f, data)
        elif how == "missing":
            (root / f).unlink(missing_ok=True)
    return root


def journal_note(repo: Path, branch: str, fetched: bool) -> str:
    when = stamp(repo, f"refs/remotes/origin/{branch}")
    if not when:
        return f"journal: none yet ({branch} could not be fetched)"
    return f"journal {when}" if fetched else f"journal: fetch failed, so the last copy ({when})"


def account(environ: dict, desk_state: Path) -> tuple[str, str]:
    """The desk's wallet (public): HL_ACCOUNT_ADDRESS if the env file sets it, else the one `desk init` recorded."""
    a = str(environ.get("HL_ACCOUNT_ADDRESS") or "").strip()
    if a:
        return a, "HL_ACCOUNT_ADDRESS"
    try:
        a = str(json.loads(desk_state.read_text()).get("account") or "")
    except (OSError, ValueError, AttributeError):
        a = ""
    return (a, "the desk journal") if re.fullmatch(r"0x[0-9a-fA-F]{40}", a) else ("", "")


def envs(environ: dict, state: Path, desk: dict[str, Path], poly: Path, acct: str) -> dict[str, dict]:
    """Each watcher's environment: its own journal copy, cooldown file and trigger, never the other's."""
    base = {k: v for k, v in environ.items() if k not in PRIVATE}
    base["PYTHONDONTWRITEBYTECODE"] = "1"
    out = {"desk": {**base, "DESK_STATE": str(desk["journal/state.json"]),
                    "DESK_TRADES": str(desk["journal/trades.jsonl"]),
                    "WATCH_STATE": str(state / "desk_watch_state.json"), "HL_ACCOUNT_ADDRESS": acct},
           "poly": {**base, "POLY_JOURNAL": str(poly), "POLY_WATCH_STATE": str(state / "poly_watch_state.json")}}
    for name, (_, *keys) in TRIGGERS.items():
        out[name].update({k: environ[k] for k in keys if environ.get(k)})
    return out


def run_watchers(repo: Path, env: dict[str, dict], limit: float = RUN_LIMIT,
                 scripts: dict[str, str] = SCRIPTS) -> dict[str, tuple[int, str]]:
    """Run the watchers side by side (neither can hold up or stop the other): {name: (exit code, output)}."""
    procs = {name: subprocess.Popen([sys.executable, str(repo / script)], cwd=repo, env=env[name], text=True,
                                    errors="replace", stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
             for name, script in scripts.items()}
    end, out = time.monotonic() + limit, {}
    for name, p in procs.items():
        try:
            text, _ = p.communicate(timeout=max(1.0, end - time.monotonic()))
            out[name] = (p.returncode, text or "")
        except subprocess.TimeoutExpired:
            p.kill()
            text, _ = p.communicate()
            out[name] = (124, (text or "") + f"\nstopped: still running after {limit:.0f} s")
    return out


def run(repo: Path | None = None, state: Path | None = None, limit: float = RUN_LIMIT) -> int:
    """One run: fetch both journals, then both watchers. Exits 1 if a watcher failed (systemd shows it)."""
    repo = repo or Path(__file__).resolve().parent.parent
    state = state or Path(os.environ.get("STATE_DIRECTORY") or ".").resolve()
    print(f"code {stamp(repo, 'HEAD') or '?'}", flush=True)
    fetched = fetch(repo, (DESK_BRANCH, POLY_BRANCH))
    desk, poly = desk_journal(repo, state), poly_journal(repo, state)
    acct, source = account(os.environ, desk["journal/state.json"])
    head = {"desk": [journal_note(repo, DESK_BRANCH, fetched[DESK_BRANCH]),
                     f"account {acct[:6]}...{acct[-4:]} (from {source})" if acct else
                     "account: none (no HL_ACCOUNT_ADDRESS and none in the desk journal): the index only",
                     SET_LINE["desk"] if all(os.environ.get(k) for k in TRIGGERS["desk"][1:]) else
                     "delivery: ROUTINE_FIRE_URL / ROUTINE_TOKEN not set (alerts are logged, not sent)"],
            "poly": [journal_note(repo, POLY_BRANCH, fetched[POLY_BRANCH])]}
    results = run_watchers(repo, envs(os.environ, state, desk, poly, acct), limit)
    failed = []
    for name in SCRIPTS:
        code, text = results[name]
        print("\n".join(f"[{name}] {line}" for line in head[name] + text.rstrip().splitlines()), flush=True)
        if code:
            failed.append(f"{name} (exit {code})")
    if failed:
        print("FAILED: " + ", ".join(failed))
    return 1 if failed else 0


# ---------------------------------------------------------------- install, status, uninstall (João, as ubuntu)

def boot(branch: str = "main", repo: str = REPO) -> str:
    """The pinned script systemd runs: update the service's copy of the code, then hand over to its `run`."""
    return f"""#!/bin/bash
# Written by watcher/server.py `install` (poly/AWS.md, Part D); `uninstall` removes it. systemd runs it every
# {EVERY} minutes as the {UNIT} service's own user, in its state folder. It brings that folder's copy of {branch}
# up to date (files download on demand: the journals' pictures never do) and hands over to its watcher/server.py.
set -u
cd "${{STATE_DIRECTORY:?start it through systemd: sudo systemctl start {UNIT}}}" || exit 1
if [ ! -d repo/.git ]; then
  rm -rf repo
  if ! timeout {GIT_LIMIT} git clone -q --depth 1 --filter=blob:none --no-checkout --branch {branch} {repo} repo; then
    echo "code: the first copy of {branch} could not be fetched; the next run tries again"
    exit 1
  fi
fi
if ! {{ timeout {GIT_LIMIT} git -C repo fetch -q --depth 1 origin "+refs/heads/{branch}:refs/remotes/origin/{branch}" &&
       timeout {GIT_LIMIT} git -C repo checkout -q --force --detach "refs/remotes/origin/{branch}"; }}; then
  echo "code: fetch failed, so the last copy runs"
fi
if [ ! -f repo/watcher/server.py ]; then
  echo "code: no copy yet; the next run tries again"
  exit 1
fi
exec /usr/bin/python3 repo/watcher/server.py run
"""


def units() -> dict[str, str]:
    """The service (one sandboxed run, as its own throwaway user) and the timer that starts it."""
    head = "# Written by watcher/server.py `install` (poly/AWS.md, Part D); `uninstall` removes it.\n"
    service = head + "\n".join([
        "[Unit]",
        "Description=The desk's two move watchers: one run (watcher/server.py)",
        "Wants=network-online.target",
        "After=network-online.target",
        "",
        "[Service]",
        "Type=oneshot",
        "# Its own throwaway user, with no home and no key. The two triggers come from a file only root can read.",
        "DynamicUser=yes",
        f"StateDirectory={UNIT}",
        "StateDirectoryMode=0700",
        f"EnvironmentFile={ENV_FILE}",
        "Environment=GIT_HTTP_LOW_SPEED_LIMIT=1000 GIT_HTTP_LOW_SPEED_TIME=30",
        f"ExecStart={BOOT}",
        "TimeoutStartSec=9min",
        "# The sandbox: /home (the executor and its key) does not exist for it, and it writes only its own folder.",
        "ProtectHome=yes",
        "ProtectSystem=strict",
        "PrivateTmp=yes",
        "PrivateDevices=yes",
        "NoNewPrivileges=yes",
        "CapabilityBoundingSet=",
        "ProtectProc=invisible",
        "ProtectClock=yes",
        "ProtectHostname=yes",
        "ProtectKernelLogs=yes",
        "ProtectKernelTunables=yes",
        "ProtectKernelModules=yes",
        "ProtectControlGroups=yes",
        "RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX AF_NETLINK",
        "RestrictNamespaces=yes",
        "RestrictRealtime=yes",
        "RestrictSUIDSGID=yes",
        "LockPersonality=yes",
        "MemoryDenyWriteExecute=yes",
        "SystemCallArchitectures=native",
        "SystemCallFilter=@system-service",
        "UMask=0077",
        ""])
    timer = head + "\n".join([
        "[Unit]",
        f"Description=Run the desk's two move watchers every {EVERY} minutes",
        "",
        "[Timer]",
        f"OnCalendar=*:{OFFSET:02d}/{EVERY}",
        "AccuracySec=15s",
        "",
        "[Install]",
        "WantedBy=timers.target",
        ""])
    return {f"{UNIT}.service": service, f"{UNIT}.timer": timer}


def systemd() -> bool:
    return sys.platform.startswith("linux") and Path("/run/systemd/system").is_dir() and bool(shutil.which("systemctl"))


def sudo(*cmd: str, input: str | None = None, timeout: float = 120) -> subprocess.CompletedProcess:
    """A command as root (install, status and uninstall only). Secrets go in through stdin, never the command line."""
    return subprocess.run(["sudo", *cmd], input=input, capture_output=True, text=True, timeout=timeout)


def put(path: Path, text: str, mode: str) -> None:
    """Write a root-owned file whole, private until its mode is set (umask 077), then swap it in."""
    r = sudo("sh", "-c", f'umask 077 && cat > "$1.new" && chmod {mode} "$1.new" && mv -f "$1.new" "$1"', "sh",
             str(path), input=text)
    if r.returncode:
        sys.exit(f"Could not write {path}: {(r.stderr or r.stdout).strip()}")


def read_env() -> dict[str, str]:
    """The current triggers (empty before the first install)."""
    r = sudo("cat", str(ENV_FILE))
    if r.returncode:
        return {}
    return dict(ln.split("=", 1) for ln in r.stdout.splitlines() if "=" in ln and not ln.lstrip().startswith("#"))


def render_env(values: dict[str, str]) -> str:
    return ("# Written by watcher/server.py `install` (poly/AWS.md, Part D). Only root reads it; systemd gives each\n"
            "# watcher its own trigger. Run `install` again to change them; `uninstall` deletes this file.\n"
            + "".join(f"{k}={v}\n" for k, v in values.items() if v))


def packages() -> None:
    """System Python's requests and git: the watchers' only needs (the service cannot see the executor's venv)."""
    if subprocess.run(["/usr/bin/python3", "-c", "import requests"], capture_output=True).returncode == 0 \
            and shutil.which("git"):
        return
    if not shutil.which("apt-get"):
        sys.exit("This needs Ubuntu or Debian (apt-get), like the rest of poly/AWS.md.")
    print("Installing python3-requests and git (about a minute)...", flush=True)
    env = ("env", "DEBIAN_FRONTEND=noninteractive", "NEEDRESTART_MODE=a")
    for _ in range(60):                       # a new server updates itself for its first minutes: wait for it
        if sudo(*env, "apt-get", "update", "-q", timeout=600).returncode == 0:
            break
        time.sleep(5)
    r = sudo(*env, "apt-get", "-o", "DPkg::Lock::Timeout=900", "install", "-y", "-q", "python3-requests", "git",
             timeout=1800)
    if r.returncode:
        sys.exit(f"apt-get could not install python3-requests and git:\n{(r.stderr or r.stdout).strip()[-600:]}")


def ask(prompt: str, hidden: bool = False) -> str:
    """One answer from the terminal itself: stdin is this script when it came through `curl ... | python3 -`."""
    try:
        if hidden:
            import getpass
            return getpass.getpass(prompt).strip()      # reads /dev/tty, shows nothing
        fd = os.open("/dev/tty", os.O_RDWR | os.O_NOCTTY)
    except OSError:
        sys.exit("Run this in your SSH terminal: it asks for the two tokens there.")
    try:
        os.write(fd, prompt.encode())
        line = b""
        while not line.endswith(b"\n"):                 # a terminal hands over one typed line per read
            chunk = os.read(fd, 4096)
            if not chunk:
                break
            line += chunk
        return line.decode(errors="replace").strip()
    finally:
        os.close(fd)


def url_problem(url: str) -> str:
    if url.startswith("sk-"):
        return "That is the token. Paste the Fire URL here (it starts with https://)."
    if not re.fullmatch(r"https://[\x21-\x7e]+", url) or set(url) & set("\"'\\"):
        return "A Fire URL starts with https:// and has no spaces or quotes."
    return ""


def token_problem(token: str) -> str:
    if token.startswith("http"):
        return "That is the Fire URL. Paste the token here."
    if not re.fullmatch(r"[\x21-\x7e]{20,}", token) or set(token) & set("\"'\\"):
        return "That does not look like a token (no spaces or quotes, and longer). Copy it again."
    return ""


def ask_value(label: str, current: str, hidden: bool, problem) -> str:
    keep = " (Enter keeps the current one)" if current else ""
    while True:
        value = ask(f"  {label}{keep}: ", hidden)
        if not value:
            return current
        why = problem(value)
        if not why:
            return value
        print(f"  {why}")


def probe(url: str, token: str, opener=urllib.request.urlopen) -> tuple[str, str]:
    """Test a task's Fire URL and token without starting the task. Anthropic checks the token first (a wrong one gets
    401 whatever else the request says), then refuses this request on two documented grounds (400): an
    anthropic-version that is no version, and text over the 65,536-character limit. So a 400 means the token works
    and nothing ran. ('ok' | 'bad-token' | 'bad-url' | 'unknown' | 'started', what to tell João)"""
    body = json.dumps({"text": "x" * 70_000}).encode()
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "Authorization": f"Bearer {token}", "anthropic-version": "0000-00-00",
        "anthropic-beta": "experimental-cc-routine-2026-04-01", "Content-Type": "application/json"})
    try:
        with opener(req, timeout=20) as r:
            return "started", (f"HTTP {r.status}: the test request started a session, which it never should. Tell "
                               f"Claude.")
    except urllib.error.HTTPError as e:
        code = e.code
    except (OSError, ValueError) as e:
        return "unknown", f"Could not reach Anthropic to check it ({type(e).__name__}); the first alert will tell."
    if code == 400:
        return "ok", "Checked: Anthropic accepted the token (and refused only the test request, so nothing started)."
    if code in (401, 403):
        return "bad-token", "Anthropic refused that token. Copy it again, or Regenerate a new one."
    if code == 404:
        return "bad-url", "Anthropic knows no task at that Fire URL. Copy the URL again."
    return "unknown", f"Could not check it now (HTTP {code}); the first alert will tell."


def show(unit: str, props: str) -> dict:
    r = subprocess.run(["systemctl", "show", unit, f"--property={props}"], capture_output=True, text=True)
    return dict(line.split("=", 1) for line in r.stdout.splitlines() if "=" in line)


def last_run_lines(since: int | None = None) -> list[str]:
    """The last run's log (or everything since `since`), without systemd's own lines."""
    if since is not None:
        sel = ["-u", f"{UNIT}.service", "--since", f"@{since}"]
    else:
        inv = show(f"{UNIT}.service", "InvocationID").get("InvocationID")
        if not inv:
            return []
        sel = [f"_SYSTEMD_INVOCATION_ID={inv}"]
    out = sudo("journalctl", *sel, "-o", "cat", "--no-pager").stdout
    return [ln for ln in out.splitlines()
            if ln.strip() and not ln.startswith(("Starting ", "Finished ", "Started ", f"{UNIT}.service: "))]


def deliveries(lines: list[str]) -> dict[str, bool]:
    """Whether the run's log says each watcher's trigger is set."""
    return {name: any(ln == f"[{name}] {SET_LINE[name]}" for ln in lines) for name in TRIGGERS}


def schedule_line() -> str:
    t = show(f"{UNIT}.timer", "LoadState,ActiveState,NextElapseUSecRealtime")
    if t.get("LoadState") != "loaded":
        return "Schedule: not installed (`install` turns it on)"
    s = show(f"{UNIT}.service", "Result,ExecMainExitTimestamp")
    last = s.get("ExecMainExitTimestamp") or "not yet"
    how = f" ({s.get('Result') or '?'})" if s.get("ExecMainExitTimestamp") else ""
    return (f"Schedule: every {EVERY} minutes, systemd timer {t.get('ActiveState') or '?'}, next run "
            f"{t.get('NextElapseUSecRealtime') or '-'} · last run {last}{how}")


def not_root() -> None:
    if os.geteuid() == 0:
        sys.exit("Run this as your normal user (on AWS: ubuntu), without sudo: it asks for sudo where it needs it.")


def install(args) -> int:
    not_root()
    if not systemd():
        sys.exit("This needs a Linux server run by systemd (poly/AWS.md).")
    if not re.fullmatch(r"[A-Za-z0-9._/-]+", args.branch):
        sys.exit("--branch takes a branch name.")
    print("The desk's two move watchers, on this server (poly/AWS.md, Part D)\n")
    packages()
    current = read_env()
    values, verdicts = dict(current), {}
    print("They need the API trigger of two scheduled tasks at claude.ai/code/routines. For each: open it, Edit, then\n"
          "the API trigger in its Trigger row. Copy its Fire URL into the first question; then Regenerate the token,\n"
          "copy it into the second (it stays blank while you paste: press Enter). A new token cancels the old one,\n"
          "which only GitHub used. Each token is checked with Anthropic without starting anything.")
    for i, (name, (task, url_key, token_key)) in enumerate(TRIGGERS.items(), 1):
        print(f'\n{i}/{len(TRIGGERS)}  "{task}"')
        url, token = current.get(url_key, ""), current.get(token_key, "")
        for attempt in range(3):
            url = ask_value("Fire URL", url, False, url_problem)
            token = ask_value("Token", token, True, token_problem)
            if not (url and token):
                verdicts[name] = ("skipped", "Skipped: this watcher logs its alerts without sending them.")
                print(f"  {verdicts[name][1]}")
                break
            verdicts[name] = probe(url, token)
            print(f"  {verdicts[name][1]}")
            if verdicts[name][0] not in ("bad-token", "bad-url"):
                break
            url, token = ("", token) if verdicts[name][0] == "bad-url" else (url, "")
            if attempt < 2:
                print("  Try again (Enter skips).")
        ok = verdicts[name][0] in ("ok", "unknown", "started")
        values[url_key], values[token_key] = (url, token) if ok else ("", "")
    put(ENV_FILE, render_env(values), "600")
    r = sudo("install", "-d", "-m", "755", str(BOOT.parent))
    if r.returncode:
        sys.exit(f"Could not create {BOOT.parent}: {(r.stderr or r.stdout).strip()}")
    put(BOOT, boot(args.branch), "755")
    for name, text in units().items():
        put(UNIT_DIR / name, text, "644")
    for cmd in (("systemctl", "daemon-reload"), ("systemctl", "enable", "--now", f"{UNIT}.timer")):
        r = sudo(*cmd)
        if r.returncode:
            sys.exit(f"`sudo {' '.join(cmd)}` failed: {(r.stderr or r.stdout).strip()}")
    print(f"\nInstalled the {UNIT} timer: both watchers every {EVERY} minutes (:{OFFSET:02d}, :{OFFSET + EVERY}, ...), "
          f"sandboxed. One run now, through systemd, to prove it works...", flush=True)
    since = int(time.time()) - 1
    r = sudo("systemctl", "start", f"{UNIT}.service", timeout=600)
    lines = last_run_lines(since)
    print("\n".join(f"  | {ln}" for ln in lines[-40:]) or "  | (no output)")
    print(schedule_line())
    sent = deliveries(lines)
    missing = [TRIGGERS[n][0] for n, ok in sent.items() if not ok]
    unsure = [TRIGGERS[n][0] for n, v in verdicts.items() if v[0] == "unknown"]
    if r.returncode or "FAILED:" in "\n".join(lines):
        print("FAIL: that run did not go through cleanly (above). Paste it to Claude, or run `install` again.")
        return 1
    if missing:
        print(f"NOT DONE: no trigger yet for {' and '.join(missing)}, so its alerts are logged, not sent. Run "
              f"`install` again with its Fire URL and token (Enter keeps the others).")
        return 1
    print("PASS: both watchers run every 10 minutes, each with its own trigger."
          + (f" (Not checked with Anthropic: {', '.join(unsure)}.)" if unsure else "")
          + ' Tell Claude: "watchers passed".')
    return 0


def status(args) -> int:
    not_root()
    if not systemd():
        sys.exit("This needs a Linux server run by systemd (poly/AWS.md).")
    print(schedule_line())
    if show(f"{UNIT}.timer", "LoadState").get("LoadState") != "loaded":
        return 1
    lines = last_run_lines()
    if not lines:
        print("No run in the log yet.")
        return 1
    sent = deliveries(lines)
    print("Triggers: " + " · ".join(f"{TRIGGERS[n][0]} {'set' if ok else 'NOT SET'}" for n, ok in sent.items()))
    print("Last run:\n" + "\n".join(f"  | {ln}" for ln in lines[-40:]))
    return 0 if all(sent.values()) and show(f"{UNIT}.service", "Result").get("Result") == "success" else 1


def uninstall(args) -> int:
    not_root()
    sudo("systemctl", "disable", "--now", f"{UNIT}.timer")
    sudo("systemctl", "stop", f"{UNIT}.service")
    sudo("systemctl", "clean", "--what=state", f"{UNIT}.service")     # the code copy, journals and cooldowns
    sudo("rm", "-rf", f"/var/lib/private/{UNIT}", f"/var/lib/{UNIT}", str(BOOT.parent))
    sudo("rm", "-f", str(UNIT_DIR / f"{UNIT}.service"), str(UNIT_DIR / f"{UNIT}.timer"), str(ENV_FILE))
    sudo("systemctl", "daemon-reload")
    print(f"Stopped: the {UNIT} timer is gone, with the two tokens, the code copy and the cooldowns. The executor "
          f"is untouched.")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="watcher/server.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("install", help="once (or to change a token): the triggers, the timer, one run, PASS")
    p.add_argument("--branch", default="main", help="the branch each run uses (main; another only to test it)")
    p.set_defaults(fn=install)
    sub.add_parser("status", help="the schedule, the triggers and the last run").set_defaults(fn=status)
    sub.add_parser("uninstall", help="stop it and delete the tokens, the code copy and the cooldowns"
                   ).set_defaults(fn=uninstall)
    sub.add_parser("run", help="one run (what the timer starts)").set_defaults(fn=lambda a: run())
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
