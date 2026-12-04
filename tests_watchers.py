"""Tests for watcher/server.py, the two move watchers on João's server: offline (a local git origin, stub watchers,
a fake Anthropic), a few seconds. Run: python tests_watchers.py"""
from __future__ import annotations

import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "watcher"))
import server as S  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="watchers-test-"))
ACCOUNT = "0x" + "ab" * 20

# Stand-ins for watch.py and poly_watch.py in the test origin's main: they show what each was handed, and keep a
# run counter in their cooldown file (so a test can see it persist between runs).
STUB = '''import json, os, sys
from pathlib import Path
name = "{name}"
keys = ("ROUTINE_FIRE_URL", "ROUTINE_TOKEN", "POLY_ROUTINE_FIRE_URL", "POLY_ROUTINE_TOKEN", "HL_ACCOUNT_ADDRESS")
cool = Path(os.environ["WATCH_STATE" if name == "desk" else "POLY_WATCH_STATE"])
n = (json.loads(cool.read_text())["runs"] if cool.exists() else 0) + 1
cool.write_text(json.dumps({{"runs": n}}))
if name == "desk":
    files = {{"state": Path(os.environ["DESK_STATE"]).read_text(),
             "trades": Path(os.environ["DESK_TRADES"]).read_text()}}
else:
    root = Path(os.environ["POLY_JOURNAL"])
    files = {{p.relative_to(root).as_posix(): p.read_text() for p in sorted(root.rglob("*")) if p.is_file()}}
print("STUB " + json.dumps({{"env": {{k: os.environ.get(k) for k in keys}}, "runs": n, "files": files}}))
sys.exit(int(os.environ.get("STUB_EXIT_" + name.upper(), "0")))
'''


def g(*a, cwd):
    subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True)


def commit(work: Path, branch: str, files: dict[str, str | None], msg: str) -> None:
    g("checkout", "-q", branch, cwd=work)
    for rel, text in files.items():
        p = work / rel
        if text is None:
            p.unlink()
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
    g("add", "-A", ".", cwd=work)
    g("commit", "-qm", msg, cwd=work)
    g("push", "-q", "origin", branch, cwd=work)


def origin() -> tuple[Path, Path]:
    """A bare origin that serves partial clones like GitHub, with main (this server.py and the stubs) only."""
    bare, work = TMP / "origin.git", TMP / "work"
    g("init", "--bare", "-q", "-b", "main", str(bare), cwd=TMP)
    for k in ("uploadpack.allowFilter", "uploadpack.allowAnySHA1InWant"):
        g("config", k, "true", cwd=bare)
    g("init", "-q", "-b", "main", str(work), cwd=TMP)
    for k, v in (("user.email", "t@example.org"), ("user.name", "t")):
        g("config", k, v, cwd=work)
    g("remote", "add", "origin", f"file://{bare}", cwd=work)
    (work / "watcher").mkdir()
    shutil.copy(ROOT / "watcher" / "server.py", work / "watcher" / "server.py")
    (work / "watcher" / "watch.py").write_text(STUB.format(name="desk"))
    (work / "watcher" / "poly_watch.py").write_text(STUB.format(name="poly"))
    g("add", ".", cwd=work)
    g("commit", "-qm", "main", cwd=work)
    g("push", "-q", "origin", "main", cwd=work)
    for branch in (S.DESK_BRANCH, S.POLY_BRANCH):              # the journal branches start empty of journal files
        g("checkout", "-q", "--orphan", branch, cwd=work)
        g("rm", "-rqf", ".", cwd=work)
        (work / "README").write_text(branch)
        g("add", "README", cwd=work)
        g("commit", "-qm", branch, cwd=work)
    g("checkout", "-q", "main", cwd=work)
    return bare, work


def tick(boot: Path, state: Path, **extra) -> tuple[int, str, dict]:
    """One run the way systemd starts it: the pinned script in the state folder, with the env file's variables."""
    env = {"PATH": os.environ["PATH"], "STATE_DIRECTORY": str(state), "HOME": str(TMP),
           "POLY_ROUTINE_FIRE_URL": "https://example.invalid/poly/fire", "POLY_ROUTINE_TOKEN": "sk-ant-oat01-poly",
           "ROUTINE_FIRE_URL": "https://example.invalid/desk/fire", "ROUTINE_TOKEN": "sk-ant-oat01-desk", **extra}
    r = subprocess.run(["bash", str(boot)], cwd=state, env=env, capture_output=True, text=True, timeout=120)
    out = r.stdout + r.stderr
    stubs = {}
    for line in out.splitlines():
        m = re.match(r"\[(desk|poly)\] STUB (.*)", line)
        if m:
            stubs[m.group(1)] = json.loads(m.group(2))
    return r.returncode, out, stubs


def test_runs_both_watchers_from_main_with_their_own_trigger_and_journal():
    bare, work = origin()
    state = TMP / "state"
    state.mkdir()
    boot = TMP / "boot.sh"
    boot.write_text(S.boot("main", repo=f"file://{bare}"))
    g("push", "-q", "origin", S.DESK_BRANCH, S.POLY_BRANCH, cwd=work)
    # The journal branches hold no journal yet: the desk gets the workflow's stand-ins, the council an empty ledger.
    code, out, stubs = tick(boot, state)
    assert code == 0, out
    assert re.search(r"^code [0-9a-f]{7,} from \d{4}-\d\d-\d\d \d\d:\d\d UTC$", out, re.M), out
    assert stubs["desk"]["files"] == {"state": "{}", "trades": ""}, stubs
    assert stubs["poly"]["files"] == {}, stubs
    assert "[desk] account: none" in out and f"[desk] {S.SET_LINE['desk']}" in out
    # Each watcher is handed its own trigger and never the other's.
    assert stubs["desk"]["env"] == {"ROUTINE_FIRE_URL": "https://example.invalid/desk/fire",
                                    "ROUTINE_TOKEN": "sk-ant-oat01-desk", "POLY_ROUTINE_FIRE_URL": None,
                                    "POLY_ROUTINE_TOKEN": None, "HL_ACCOUNT_ADDRESS": ""}, stubs["desk"]
    assert stubs["poly"]["env"] == {"ROUTINE_FIRE_URL": None, "ROUTINE_TOKEN": None,
                                    "POLY_ROUTINE_FIRE_URL": "https://example.invalid/poly/fire",
                                    "POLY_ROUTINE_TOKEN": "sk-ant-oat01-poly",
                                    "HL_ACCOUNT_ADDRESS": None}, stubs["poly"]
    # The journals arrive: the desk's account comes from the journal, the council's four files are copied.
    desk_state = json.dumps({"account": ACCOUNT, "paused": None})
    commit(work, S.DESK_BRANCH, {"journal/state.json": desk_state, "journal/trades.jsonl": '{"coin": "xyz:LLY"}\n',
                                 "journal/sketches/big.svg": "<svg/>" * 1000}, "desk journal")
    ledger = {f"poly_journal/{f}": f"{f}\n" for f in S.POLY_FILES}
    commit(work, S.POLY_BRANCH, {**ledger, "poly_journal/ledger/sealed/x.sealed": "sealed"}, "poly journal")
    code, out, stubs = tick(boot, state)
    assert code == 0, out
    assert stubs["desk"]["files"] == {"state": desk_state, "trades": '{"coin": "xyz:LLY"}\n'}
    assert stubs["desk"]["env"]["HL_ACCOUNT_ADDRESS"] == ACCOUNT and "(from the desk journal)" in out
    assert stubs["poly"]["files"] == {f: f"{f}\n" for f in S.POLY_FILES}          # only the four, never sealed/
    assert stubs["desk"]["runs"] == 2 and stubs["poly"]["runs"] == 2                # the cooldowns persist
    assert re.search(r"^\[desk\] journal [0-9a-f]{7,} from ", out, re.M), out
    repo = state / "repo"                                                       # partial: no picture downloaded
    big = subprocess.run(["git", "-C", str(repo), "rev-parse", f"refs/remotes/origin/{S.DESK_BRANCH}:journal/sketches/"
                          "big.svg"], capture_output=True, text=True).stdout.strip()
    missing = subprocess.run(["git", "-C", str(repo), "rev-list", "--objects", "--missing=print", "--all"],
                             capture_output=True, text=True).stdout.split()
    assert re.fullmatch(r"[0-9a-f]{40}", big) and f"?{big}" in missing, (big, missing[:5])
    # The env file's own HL_ACCOUNT_ADDRESS wins over the journal's.
    other = "0x" + "cd" * 20
    code, out, stubs = tick(boot, state, HL_ACCOUNT_ADDRESS=other)
    assert stubs["desk"]["env"]["HL_ACCOUNT_ADDRESS"] == other and "(from HL_ACCOUNT_ADDRESS)" in out
    # A file leaves the council's branch: it leaves the copy too. Main moves on: the next run uses it.
    commit(work, S.POLY_BRANCH, {"poly_journal/ledger/outcomes.jsonl": None}, "settled")
    commit(work, "main", {"NEWS": "v2"}, "main moves")
    code, out, stubs = tick(boot, state)
    assert "ledger/outcomes.jsonl" not in stubs["poly"]["files"] and "state.json" in stubs["poly"]["files"]
    assert (repo / "NEWS").read_text() == "v2"
    # GitHub out of reach: the last copies of the code and both journals run, and say so.
    bare.rename(TMP / "gone.git")
    try:
        code, out, stubs = tick(boot, state)
    finally:
        (TMP / "gone.git").rename(bare)
    assert code == 0, out
    assert "code: fetch failed, so the last copy runs" in out
    assert "[desk] journal: fetch failed, so the last copy (" in out and "[poly] journal: fetch failed" in out
    assert stubs["desk"]["files"]["state"] == desk_state and "state.json" in stubs["poly"]["files"]
    # No triggers: the desk's line says so (poly_watch.py prints its own).
    env = {k: "" for k in ("POLY_ROUTINE_FIRE_URL", "POLY_ROUTINE_TOKEN", "ROUTINE_FIRE_URL", "ROUTINE_TOKEN")}
    code, out, stubs = tick(boot, state, **env)
    assert "[desk] delivery: ROUTINE_FIRE_URL / ROUTINE_TOKEN not set" in out
    assert stubs["desk"]["env"]["ROUTINE_TOKEN"] is None
    # A watcher that fails fails the run (systemd shows it), and the other still runs.
    code, out, stubs = tick(boot, state, STUB_EXIT_DESK="1")
    assert code == 1 and "FAILED: desk (exit 1)" in out and "poly" in stubs


def test_a_watcher_that_hangs_is_stopped():
    d = TMP / "hang"
    (d / "watcher").mkdir(parents=True)
    (d / "watcher" / "watch.py").write_text("import time\nprint('started', flush=True)\ntime.sleep(60)\n")
    (d / "watcher" / "poly_watch.py").write_text("print('quick')\n")
    env = {"PATH": os.environ["PATH"]}
    out = S.run_watchers(d, {"desk": env, "poly": env}, limit=1.5)
    assert out["desk"][0] == 124 and "started" in out["desk"][1] and "stopped: still running" in out["desk"][1]
    assert out["poly"] == (0, "quick\n")


def test_the_server_reads_what_the_workflow_reads():
    wf = (ROOT / ".github" / "workflows" / "watcher.yml").read_text()
    m = re.search(r"for f in ([^;]+); do\s+git show \"FETCH_HEAD:poly_journal/\$f\"", wf)
    assert m and tuple(m.group(1).split()) == S.POLY_FILES, m and m.group(1)
    for src in S.DESK_FILES:
        assert f"git show FETCH_HEAD:{src} >" in wf, src
    assert "delivery: the event council's trigger is set" in (ROOT / "watcher" / "poly_watch.py").read_text()


def test_units_and_the_pinned_script():
    u = S.units()
    service, timer = u["desk-watchers.service"], u["desk-watchers.timer"]
    for line in ("Type=oneshot", "DynamicUser=yes", "StateDirectory=desk-watchers", "ProtectHome=yes",
                 "ProtectSystem=strict", "NoNewPrivileges=yes", "CapabilityBoundingSet=", "ProtectProc=invisible",
                 "EnvironmentFile=/etc/desk-watchers.env", "ExecStart=/usr/local/lib/desk-watchers/run",
                 "TimeoutStartSec=9min", "UMask=0077"):
        assert line in service.splitlines(), line
    assert not re.search(r"^User=", service, re.M)                       # never ubuntu, the executor's user
    assert "OnCalendar=*:05/10" in timer.splitlines() and "WantedBy=timers.target" in timer
    b = S.boot()
    assert subprocess.run(["bash", "-n"], input=b, text=True).returncode == 0
    assert "--branch main https://github.com/jpcpais01/AGI-Trading-Bot repo" in b
    assert b.rstrip().endswith("exec /usr/bin/python3 repo/watcher/server.py run")


class FakeResponse(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_token_probe_never_starts_a_task():
    sent = []

    def answer(code):
        def opener(req, timeout):
            sent.append(req)
            if code == 200:
                return FakeResponse(b"{}")
            if code is None:
                raise urllib.error.URLError("no network")
            raise urllib.error.HTTPError(req.full_url, code, "x", {}, io.BytesIO(b"{}"))
        return opener

    url = "https://api.anthropic.com/v1/claude_code/routines/trig_x/fire"
    expect = {400: "ok", 401: "bad-token", 403: "bad-token", 404: "bad-url", 429: "unknown", 500: "unknown",
              None: "unknown", 200: "started"}
    for code, verdict in expect.items():
        assert S.probe(url, "sk-ant-oat01-t", opener=answer(code))[0] == verdict, code
    req = sent[0]
    assert req.get_header("Anthropic-version") == "0000-00-00"                    # not a version: refused (400)
    assert len(json.loads(req.data)["text"]) > 65_536                             # over the limit: refused (400)
    assert req.get_header("Authorization") == "Bearer sk-ant-oat01-t" and req.get_method() == "POST"


def test_what_the_installer_accepts():
    assert S.url_problem("https://api.anthropic.com/v1/claude_code/routines/trig_1/fire") == ""
    assert "token" in S.url_problem("sk-ant-oat01-abc")
    assert S.url_problem("https://a b") and S.url_problem("http://x") and S.url_problem('https://x"')
    assert S.token_problem("sk-ant-oat01-" + "a" * 40) == ""
    assert "Fire URL" in S.token_problem("https://api.anthropic.com/x")
    assert S.token_problem("short") and S.token_problem("sk-ant oat01-" + "a" * 40)
    text = S.render_env({"POLY_ROUTINE_FIRE_URL": "https://u", "POLY_ROUTINE_TOKEN": "", "ROUTINE_TOKEN": "t"})
    rows = [ln for ln in text.splitlines() if not ln.startswith("#")]
    assert rows == ["POLY_ROUTINE_FIRE_URL=https://u", "ROUTINE_TOKEN=t"]
    lines = ["[poly] " + S.SET_LINE["poly"], "[desk] delivery: ROUTINE_FIRE_URL / ROUTINE_TOKEN not set"]
    assert S.deliveries(lines) == {"poly": True, "desk": False}


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"PASS {name}")
        except Exception as e:  # noqa: BLE001
            failed += 1
            print(f"FAIL {name}: {type(e).__name__}: {e}")
    shutil.rmtree(TMP, ignore_errors=True)
    print(f"{len(tests) - failed}/{len(tests)} passed")
    sys.exit(1 if failed else 0)
