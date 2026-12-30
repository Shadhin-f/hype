"""Which models a test uses: HYPE_WITH=claude (as if left out) or chatgpt. The user's own choice in the dashboard is not touched."""
import os

from fastpc import models

name = os.environ.get("HYPE_WITH") or "claude"
roles = models.usual(dict(claude=name == "claude", chatgpt=name == "chatgpt"))
models.chosen = lambda: roles
plan, hands, check, small = (roles[k] for k in ("plan", "hands", "check", "small"))
