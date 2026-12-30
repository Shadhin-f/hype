"""Passwords and the like: never written to disk, never sent on. Everything Hype keeps passes through here."""
import re

WORD = (r"(?:pass(?:word|code|phrase|key)s?|pwd|passwd|pin(?: ?code| number)?|otp|cvv|cvc|(?:security|verification|recovery|backup|login|"
        r"one[- ]time|2fa) codes?|(?:api|secret|private|access|license|product) keys?|(?:seed|recovery) (?:phrase|words)|"
        r"(?:access |auth |bearer )?token|client secret|iban|card number)")
# "my password is ...", "password: ...", 'set "Password" "..."', "change the PIN to ..."
SAID = re.compile(rf"\b({WORD}(?:\s+(?:for|of|on|to)\s+(?:my |the |our )?[\w.]+(?:\s+[\w.]+)?)??\s*(?:\b(?:is|are|was|equals|will be|should be|to be|to|as)\b|=>|[:=]))"
                  r"(?!\s*(?:be |a |an |the |my |your |it\b|in\b|on\b|not\b|wrong|required|incorrect|saved|field|page|manager|change|reset|sign|log))(\s*)([^\n]+)", re.I)
QUOTED = re.compile(rf"(\b{WORD}\b[^\"'\n]{{0,12}}[\"']?\s*[\"'])([^\"'\n]+)([\"'])", re.I)
NEXT = re.compile(rf"(\b{WORD}\s+)(?=\S*[\d!@#$%^&*])(?!\d{{1,2}}\b)(\S+)", re.I)
KEYS = re.compile(r"\b(?:sk|pk|ghp|gho|xox[abp]|AKIA|AIza|eyJ)[-_A-Za-z0-9.]{12,}|\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}\b")
CARD = re.compile(r"\b\d(?:[ -]?\d){12,18}\b")
TOKEN = re.compile(r"(?<![\w/\\.@:])[^\s\"'/\\<>()\[\]{},;]{8,40}(?![\w/\\])")
HIDDEN = "•••"


def _odd(m):
    """Looks like a password: letters, digits and signs mixed within one word."""
    t = m[0].rstrip(".!?:")
    if re.match(r"(?:ctrl|alt|shift|win)\+", t, re.I) or "%" in t[:-1] or re.search(r"\.\w{2,5}$", t) or "@" in t[1:-1] and "." in t:
        return m[0]  # an address or a file
    signs = re.search(r"[!@#$%^&*~+=?|]", t)
    if re.search(r"[a-z]", t) and re.search(r"[A-Z]", t) and re.search(r"\d", t) and signs or signs and re.search(r"[A-Za-z]\d|\d[A-Za-z]", t) and not re.match(r"[\w.]+[=+]", t):
        return HIDDEN
    return m[0]


def mask(text):
    """The text without its secrets."""
    text = CARD.sub(HIDDEN, str(text))
    text = SAID.sub(lambda m: m[1] + " " + HIDDEN, text)
    text = QUOTED.sub(lambda m: m[1] + HIDDEN + m[3], text)
    text = NEXT.sub(lambda m: m[1] + HIDDEN, text)
    text = KEYS.sub(HIDDEN, text)
    return "".join(x if x.startswith("http") else TOKEN.sub(_odd, x) for x in re.split(r"(https?://[^\s\"'\\]+)", text))


def secret(text):
    return mask(text) != str(text)


def clean(x):
    """The same for whole lists and tables."""
    if isinstance(x, str):
        return mask(x)
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    return x
