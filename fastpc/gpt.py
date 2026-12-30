"""Lets ChatGPT models think for Hype: runs Codex and translates, so that to the rest of Hype it looks like Claude Code.

Claude Code's lines come in and go out here; behind it runs `codex app-server` with the ChatGPT login of this PC. Codex gets
Hype's own PC tools and nothing else: no shell, no plugins, none of the user's own servers.
"""
import json
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from . import models
from .win import with_me

OFF = ("shell_tool unified_exec apps plugins hooks multi_agent image_generation browser_use browser_use_external computer_use goals "
       "in_app_browser remote_plugin plugin_sharing memories tool_suggest skill_mcp_dependency_install view_image sleep_tool").split()


def options(server):
    """Settings for Codex, for this run only: the user's own configuration stays as it is."""
    out = {f"features.{x}": False for x in OFF}
    out |= {"agents.enabled": False, "web_search": "disabled", "project_doc_max_bytes": 0, "check_for_update_on_startup": False}
    # Codex tells the model about its own locked sandbox, and then the model takes Hype's tools for locked as well. The lock stays on.
    out |= {f"include_{x}": False for x in ("permissions_instructions", "environment_context", "collaboration_mode_instructions", "apps_instructions")}
    try:
        text = (models.CODEX / "config.toml").read_text(encoding="utf-8")
    except OSError:
        text = ""
    for name in dict.fromkeys(re.findall(r'^\s*\[mcp_servers\.("[^"]+"|[\w-]+)', text, re.M)):
        out[f"mcp_servers.{name}.enabled"] = False
    if server:
        out |= {f"mcp_servers.fastpc.{k}": v for k, v in dict(
            enabled=True, command=server["command"], args=server["args"], startup_timeout_sec=30, tool_timeout_sec=960,
            default_tools_approval_mode="approve").items()}  # Hype asks the user itself before anything that cannot be undone
        out |= {f"mcp_servers.fastpc.env.{k}": v for k, v in server["env"].items()}
    # JSON and TOML write these simple values in the same way.
    return [x for k, v in out.items() for x in ("-c", f"{k}={json.dumps(v, ensure_ascii=False)}")]


def say(**line):
    sys.stdout.write(json.dumps(line, ensure_ascii=False) + "\n")
    sys.stdout.flush()


class Bridge:
    def __init__(self, model, effort, prompt, server=None, resume=None, live=False, tier=None):
        self.tier = tier      # how quickly ChatGPT serves it: None is the normal way
        self.model, self.effort, self.prompt, self.server, self.live = model, effort, prompt, server, live
        self.resume = resume
        self.thread = None    # the conversation, once it is open
        self.turn = None      # the answer being worked on
        self.busy = False     # a turn was asked for and is not over
        self.pending = []     # messages that wait for the thread, or for the turn to be known
        self.asked = {}       # number of a request to Codex -> what to do with its answer
        self.n = 0
        self.cut = False      # an interruption that came before the turn was known
        self.reset()
        self.inbox = queue.Queue()

    def reset(self):
        """A new turn: nothing said yet."""
        self.fresh = True     # the next thing that comes begins a new reply of the model
        self.replies = 0
        self.text, self.used, self.began = "", [0, 0, 0], time.time()

    # ---------------------------------------------------------------- Codex
    def request(self, method, params, then=lambda result, error: None):
        self.n += 1
        self.asked[self.n] = then
        self.write(dict(id=self.n, method=method, params=params))

    def write(self, m):
        self.proc.stdin.write(json.dumps(m) + "\n")
        self.proc.stdin.flush()

    def start(self):
        exe = models.codex_exe()
        if not exe:
            raise RuntimeError("Codex is not installed. Install the ChatGPT app or Codex, and sign in")
        home = Path(tempfile.gettempdir()) / "hype-codex"  # an empty folder: no project belongs to this
        home.mkdir(exist_ok=True)
        self.home = str(home)
        self.proc = subprocess.Popen([exe, *options(self.server), "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", bufsize=1, cwd=home,
                                     env=models.clean_env(), creationflags=models.QUIET)
        with_me(self.proc)
        self.err = []
        threading.Thread(target=self._drain, daemon=True).start()
        threading.Thread(target=self._pump, args=(self.proc.stdout, "codex"), daemon=True).start()
        threading.Thread(target=self._pump, args=(sys.stdin, "hype"), daemon=True).start()
        self.request("initialize", dict(clientInfo=dict(name="hype", title="Hype", version="1.0"), capabilities=dict(experimentalApi=True, requestAttestation=False)),
                     lambda r, e: self.opened(e))

    def _drain(self):
        for line in self.proc.stderr:
            self.err = (self.err + [line])[-20:]

    def _pump(self, stream, who):
        for line in stream:
            if line.strip():
                try:
                    self.inbox.put((who, json.loads(line)))
                except ValueError:
                    pass
        self.inbox.put((who, None))

    def opened(self, error):
        if error:
            return self.over(error=error.get("message") or "Codex did not start")
        self.write(dict(method="initialized"))
        self.open_thread()

    def open_thread(self):
        about = dict(model=self.model, cwd=self.home, approvalPolicy="never", sandbox="read-only", baseInstructions=self.prompt, developerInstructions="", serviceTier=self.tier,
                     config=dict(model_reasoning_effort=self.effort))
        if self.resume:
            old, self.resume = self.resume, None
            return self.request("thread/resume", dict(threadId=old, excludeTurns=True, **about),
                                lambda r, e: self.open_thread() if e else self.ready(r))  # gone: begin a new one
        # Only a conversation that works on the PC may have to be taken up again. The others leave no trace in the history.
        self.request("thread/start", dict(ephemeral=not self.server, **about),
                     lambda r, e: self.over(error=e.get("message") or "ChatGPT did not answer") if e else self.ready(r))

    def ready(self, result):
        self.thread = result["thread"]["id"]
        self.flush()

    # ---------------------------------------------------------------- from Hype
    def message(self, m):
        self.pending.append(m)
        self.flush()

    def flush(self):
        """Gives Codex what waits: as a new turn, or into the one that is running."""
        while self.pending and self.thread and not (self.busy and not self.turn):
            m = self.pending.pop(0)
            parts = []
            for c in m["message"]["content"]:
                if c["type"] == "text":
                    parts.append(dict(type="text", text=c["text"], text_elements=[]))
                else:
                    parts.append(dict(type="image", url=f"data:{c['source']['media_type']};base64,{c['source']['data']}"))
            if self.busy:
                self.request("turn/steer", dict(threadId=self.thread, input=parts, expectedTurnId=self.turn),
                             lambda r, e, m=m: self.missed(m) if e else self.took(m))
            else:
                self.busy = True
                self.reset()
                self.request("turn/start", dict(threadId=self.thread, input=parts, model=self.model, effort=self.effort, serviceTier=self.tier),
                             lambda r, e, m=m: self.over(error=e.get("message")) if e else self.took(m, r["turn"]["id"]))

    def missed(self, m):
        """The turn was over just before the message came."""
        self.pending.insert(0, m)
        if not self.busy:
            self.flush()

    def took(self, m, turn=None):
        if turn and self.busy:
            self.known(turn)
        if self.live:
            say(type="user", isReplay=True, message=dict(role="user", content=[]))

    def known(self, turn):
        self.turn = turn
        if self.cut:
            self.interrupt()
        self.flush()

    def interrupt(self):
        self.cut = self.busy and not self.turn
        if self.busy and self.turn:
            self.request("turn/interrupt", dict(threadId=self.thread, turnId=self.turn))

    # ---------------------------------------------------------------- to Hype
    def reply(self):
        """Something of the model has come. Is it the beginning of a new reply?"""
        if self.fresh:
            self.fresh = False
            self.replies += 1
            if self.live:
                say(type="stream_event", event=dict(type="message_start", message=dict(id=f"r{self.replies}", usage={})))

    def over(self, error=None):
        self.busy, self.turn, self.cut = False, None, False
        used = dict(input_tokens=self.used[0], cache_read_input_tokens=self.used[1], output_tokens=self.used[2])
        say(type="result", is_error=bool(error), result=str(error)[:400] if error else self.text, session_id=self.thread, num_turns=max(1, self.replies),
            duration_ms=round((time.time() - self.began) * 1000), usage=used, total_cost_usd=0.0)
        if self.thread:
            self.flush()

    def heard(self, m):
        """One line from Codex."""
        if "method" not in m:
            then = self.asked.pop(m.get("id"), None)
            return then and then(m.get("result") or {}, m.get("error"))
        what, p = m["method"], m.get("params") or {}
        if "id" in m:
            return self.asks(m["id"], what, p)
        if self.thread and p.get("threadId") not in (None, self.thread):
            return
        item = p.get("item") or {}
        if what == "turn/started":
            self.known(p["turn"]["id"])
        elif what == "item/started" and item.get("type") not in ("userMessage", None):
            self.reply()
            if item["type"] == "mcpToolCall":
                say(type="assistant", session_id=self.thread, message=dict(id=f"r{self.replies}", content=[dict(
                    type="tool_use", id=item["id"], name=f"mcp__{item['server']}__{item['tool']}", input=item.get("arguments") or {})]))
        elif what == "item/agentMessage/delta":
            self.reply()
            if self.live:
                say(type="stream_event", event=dict(type="content_block_delta", delta=dict(type="text_delta", text=p.get("delta") or "")))
        elif what == "item/completed" and item.get("type") == "agentMessage":
            self.text = item.get("text") or self.text
        elif what == "item/completed" and item.get("type") == "mcpToolCall":
            content = (item.get("result") or {}).get("content") or [dict(type="text", text=str((item.get("error") or {}).get("message") or "no answer"))]
            say(type="user", message=dict(role="user", content=[dict(type="tool_result", tool_use_id=item["id"], content=[
                c for c in content if c.get("type") == "text"])]))
        elif what == "thread/tokenUsage/updated":
            self.fresh = True  # comes at the end of each reply, after the calls in it: what follows may know their results
            u = p["tokenUsage"]["last"]
            more = [max(0, u["inputTokens"] - u["cachedInputTokens"]), u["cachedInputTokens"], u["outputTokens"]]
            self.used = [a + b for a, b in zip(self.used, more)]
            if self.live:
                say(type="spent", tokens=more)
        elif what == "account/rateLimits/updated":
            self.limits(p.get("rateLimits") or {})
        elif what == "turn/completed":
            t = p["turn"]
            if t["status"] == "failed":
                return self.over(error=(t.get("error") or {}).get("message") or "ChatGPT could not answer")
            self.over()

    def limits(self, r):
        out = {}
        for w in (r.get("primary"), r.get("secondary")):
            if w and w.get("windowDurationMins"):
                out["five_hour" if w["windowDurationMins"] <= 1440 else "seven_day"] = dict(utilization=w["usedPercent"] / 100, resetsAt=w.get("resetsAt") or 0)
        if out and self.live:
            say(type="rate_limit_event", rate_limit_info=dict(unifiedWindows=out))

    def asks(self, n, what, p):
        """Codex wants a permission. Hype's own tools have theirs; nothing else is allowed."""
        mine = what == "mcpServer/elicitation/request" and p.get("serverName") == "fastpc"
        if what == "mcpServer/elicitation/request":
            return self.write(dict(id=n, result=dict(action="accept" if mine else "decline", content={} if mine else None, _meta=None)))
        if what in ("item/commandExecution/requestApproval", "item/fileChange/requestApproval"):
            return self.write(dict(id=n, result=dict(decision="decline")))
        self.write(dict(id=n, error=dict(code=-32601, message="not available in Hype")))

    def run(self):
        while True:
            who, m = self.inbox.get()
            if m is None:
                if who == "codex":
                    self.over(error=("".join(self.err).strip() or "Codex closed unexpectedly")[-300:])
                self.proc.kill()
                return
            if who == "codex":
                self.heard(m)
            elif m.get("type") == "user":
                self.message(m)
            elif m.get("type") == "control_request":
                self.interrupt()


def main():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    b = Bridge(**json.loads(sys.argv[1]))
    try:
        b.start()
    except (RuntimeError, OSError) as e:
        say(type="result", is_error=True, result=str(e), session_id=None)
        return 1
    b.run()


if __name__ == "__main__":
    sys.exit(main())
