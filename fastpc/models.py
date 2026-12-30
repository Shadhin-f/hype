"""Which AI models are on this PC, which one does what, and how to start one.

Two programs can think for Hype: Claude Code (a Claude plan) and Codex (a ChatGPT plan). Both are used with the login the
user already has there; keys for paying per token are taken out of their surroundings. A Claude model is written "opus",
a ChatGPT model "gpt:<its name>". Codex speaks another language, which gpt.py translates, so the rest of Hype need not know.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).parent.parent
FILE = Path.home() / ".fastpc" / "models.json"
CODEX = Path.home() / ".codex"
QUIET = subprocess.CREATE_NO_WINDOW

ROLES = {  # what they are called, and what they do
    "plan": ("Planner", "Understands what you ask, decides and plans every step. A strong model pays off here."),
    "hands": ("Helper", "Looks at the screen and acts where it is not known beforehand, and prepares texts on the side."),
    "check": ("Second look", "In longer tasks: watches in the background whether this is the right way."),
    "small": ("Listener", "Tells commands from chatter, sorts the memory, reads pop-ups. A small, quick one is enough."),
}
CLAUDE = [("opus", "Claude Opus", "The strongest. Best for planning."),
          ("sonnet", "Claude Sonnet", "Quick, and good at seeing."),
          ("haiku", "Claude Haiku", "The smallest and quickest.")]


def is_gpt(model):
    return model.startswith("gpt:")


# ---------------------------------------------------------------- the programs
def claude_exe():
    hit = shutil.which("claude")
    local = Path.home() / ".local" / "bin" / "claude.exe"
    return hit or (str(local) if local.is_file() else None)


def _store():
    """Codex inside the ChatGPT app from the Microsoft Store."""
    import winreg
    out, path = [], r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\Repository\Packages"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
            for i in range(winreg.QueryInfoKey(key)[0]):
                name = winreg.EnumKey(key, i)
                if name.startswith("OpenAI.Codex_"):
                    with winreg.OpenKey(key, name) as k:
                        out.append(Path(winreg.QueryValueEx(k, "PackageRootFolder")[0]) / "app" / "resources" / "codex.exe")
    except OSError:
        pass
    return out


def codex_places():
    home, local = Path.home(), Path(os.environ.get("LOCALAPPDATA", ""))
    npm = Path(os.environ.get("APPDATA", "")) / "npm" / "node_modules" / "@openai"
    out = [shutil.which("codex.exe") or "", home / ".local/bin/codex.exe", local / "Microsoft/WinGet/Links/codex.exe",
           local / "Programs/codex/codex.exe", home / "scoop/shims/codex.exe"]
    for folder in ("codex", "codex-win32-x64"):
        out += sorted((npm / folder).glob("**/codex.exe"))[:1] if (npm / folder).is_dir() else []
    out += _store()
    for editor in (".vscode", ".vscode-insiders", ".cursor", ".windsurf"):
        out += (home / editor / "extensions").glob("openai.chatgpt-*/bin/windows-x86_64/codex.exe")
    return [str(p) for p in out if p and os.path.isfile(p)]


def _version(exe):
    try:
        said = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=15, creationflags=QUIET).stdout
        return tuple(int(x) for x in re.search(r"(\d+)\.(\d+)\.(\d+)", said).groups())
    except (OSError, subprocess.SubprocessError, AttributeError):
        return None


def codex_exe():
    """The newest one that runs here: older ones do not know the newest models. Remembered, as asking them takes a moment."""
    places = codex_places()
    if not places:
        return None
    known = _load().get("codex", {})
    if known.get("among") == places:
        return known.get("exe")
    good = [(v, p) for v, p in ((_version(p), p) for p in places) if v]
    exe = max(good, key=lambda x: x[0])[1] if good else None
    _save(codex=dict(among=places, exe=exe))
    return exe


# ---------------------------------------------------------------- what can be used
def _known():
    try:
        d = json.loads((CODEX / "models_cache.json").read_text(encoding="utf-8"))["models"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    return [m for m in d if isinstance(m, dict)]


def _fast(model):
    """(its fast service, does that use more of the plan) of a ChatGPT model, or (None, False)."""
    m = next((m for m in _known() if "gpt:" + str(m.get("slug")) == model), {})
    t = next((t for t in m.get("service_tiers") or [] if isinstance(t, dict) and t.get("id") and "fast" in str(t.get("name")).lower()), None)
    return (t["id"], "usage" in str(t.get("description")).lower()) if t else (None, False)


def costs_more(model):
    """Would the fast service use up the plan sooner for this one?"""
    return is_gpt(model) and _fast(model)[1]


def hurry():
    """Has the user asked for the fast service also where it uses more of the plan?"""
    return bool(_load().get("hurry"))


def set_hurry(on):
    _save(hurry=bool(on))


def tier(model):
    """The fast service where it is free, and elsewhere if the user wants it."""
    name, more = _fast(model)
    return name if name and (not more or hurry()) else None


def gpt_models():
    """[(model, name, what it is good at)] as Codex last heard them from ChatGPT, best first."""
    d = [m for m in _known() if m.get("visibility") == "list" and m.get("slug") and "image" in (m.get("input_modalities") or ["image"])]
    return [("gpt:" + m["slug"], m.get("display_name") or m["slug"], m.get("description") or "") for m in sorted(d, key=lambda m: 99 if m.get("priority") is None else m["priority"])]


def _says(command):
    try:
        r = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20, creationflags=QUIET, env=clean_env())
        return r.returncode, r.stdout + r.stderr
    except (OSError, subprocess.SubprocessError):
        return 1, ""


def look_up():
    """{provider: dict(name, there, ready, note)}. Asks both programs whether somebody is signed in: takes a second or two."""
    out, jobs = {}, []

    def claude():
        exe = claude_exe()
        code, said = _says([exe, "auth", "status"]) if exe else (1, "")
        ready = code == 0 and '"loggedIn": false' not in said
        out["claude"] = dict(name="Claude", there=bool(exe), ready=ready, note="Signed in with Claude Code" if ready else
                             "Claude Code is installed, but nobody is signed in. Run: claude" if exe else "Claude Code is not installed")

    def chatgpt():
        exe = codex_exe()
        code, said = _says([exe, "login", "status"]) if exe else (1, "")
        key = "api key" in said.lower()
        ready = code == 0 and not key
        out["chatgpt"] = dict(name="ChatGPT", there=bool(exe), ready=ready, note="Signed in with Codex" if ready else
                              "Codex uses an API key, which costs money for every token. Sign in with ChatGPT instead" if key else
                              "Codex is installed, but nobody is signed in. Run: codex login" if exe else "Codex, or the ChatGPT app, is not installed")

    for job in (claude, chatgpt):
        t = threading.Thread(target=job, daemon=True)
        t.start(), jobs.append(t)
    for t in jobs:
        t.join(50)
    return out


def _probably():
    """The same as a quick guess, without asking anybody."""
    return dict(claude=bool(claude_exe()), chatgpt=bool((CODEX / "auth.json").is_file() and codex_places()))


def usual(ready=None):
    """The choice for each role if the user has made none. A Claude login comes first, as Hype was made with it."""
    ready = ready or _probably()
    if ready["claude"] or not (ready["chatgpt"] and gpt_models()):
        return dict(plan="opus", hands="sonnet", check="opus", small="sonnet")
    models = gpt_models()
    fits = lambda *words: next((m for m, _, about in models if any(w in about.lower() for w in words) and "legacy" not in about.lower()), None)
    best = models[0][0]
    # Measured: the one made for computer use does the same jobs right in less than half the time of the strongest one, which
    # is better kept for the second look, where nobody waits for it.
    quick = fits("computer use", "visual") or fits("everyday") or best
    return dict(plan=quick, hands=quick, check=best,
                small=fits("easier", "simpler", "affordable") or models[-1][0])


def available(ready=None):
    ready = ready or _probably()
    return ([m for m in CLAUDE] if ready["claude"] else []) + (gpt_models() if ready["chatgpt"] else [])


# ---------------------------------------------------------------- what the user chose
_lock = threading.Lock()


def _load():
    try:
        d = json.loads(FILE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(**more):
    with _lock:
        d = {**_load(), **more}
        try:
            FILE.parent.mkdir(parents=True, exist_ok=True)
            new = FILE.with_suffix(".new")
            new.write_text(json.dumps(d, indent=1), encoding="utf-8")
            new.replace(FILE)
        except OSError:
            pass


def chosen():
    """{role: model}. What is no longer there is replaced by the usual one."""
    ready = _probably()
    mine, there = _load().get("roles") or {}, {m for m, *_ in available(ready)}
    return {role: mine[role] if mine.get(role) in there else model for role, model in usual(ready).items()}


def choose(**roles):
    _save(roles={**(_load().get("roles") or {}), **roles})


def choose_usual():
    _save(roles={})


def name_of(model):
    return next((name for m, name, _ in CLAUDE + gpt_models() if m == model), model.removeprefix("gpt:"))


# ---------------------------------------------------------------- starting one
def clean_env():
    """Without API settings, both programs can only use the signed-in plan."""
    drop = ("ANTHROPIC_", "CLAUDE_CODE_", "CLAUDECODE", "OPENAI_", "CODEX_API", "CODEX_ACCESS")
    return {k: v for k, v in os.environ.items() if not k.upper().startswith(drop)}


def command(model, effort, prompt, server=None, resume=None, live=False):
    """The command line for one conversation. server: its tools, as {"command", "args", "env"}; without it, it can only talk.
    live: tells its answer piece by piece, and which messages it has picked up."""
    if is_gpt(model):
        python = Path(sys.executable).with_name("python.exe")
        return [str(python), "-X", "utf8", "-m", "fastpc.gpt", json.dumps(dict(
            model=model[4:], effort=effort, prompt=prompt, server=server, resume=resume, live=live, tier=tier(model)))]
    exe = claude_exe()
    if not exe:
        raise RuntimeError("Claude Code is not installed. Right-click me, Dashboard, to use ChatGPT instead")
    out = [exe, "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose"]
    if live:
        out += ["--include-partial-messages", "--replay-user-messages"]
    out += ["--model", model, "--effort", effort, "--system-prompt", prompt, "--tools", ""]
    if server:
        out += ["--allowedTools", "mcp__fastpc"]
    if server or live:
        out += ["--mcp-config", json.dumps({"mcpServers": {"fastpc": {**server, "alwaysLoad": True}} if server else {}})]
    out += ["--strict-mcp-config", "--setting-sources", ""]
    return out + (["--resume", resume] if resume else [])
