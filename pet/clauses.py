"""Splits what is being said into separate tasks, so each can start before the sentence ends."""
import re

VERBS = set("""open launch start go search find play pause resume close click press type write scroll copy paste save
send delete remove make create show tell turn set put add read select choose pick switch minimize minimise maximize
maximise download look check calculate work mute unmute increase decrease raise lower stop cancel move rename skip
watch give take buy order print zoom refresh reload undo redo draw reply email call message explain summarize
summarise translate remind clear empty change fix use bring
volume louder quieter next previous back forward full fullscreen new refresh hit tap quit exit lower reduce continue
create drag drop hold hover pull push edit repeat shuffle connect disconnect wait hang carry keep forget restart shut lock share upload log sign""".split())
DICTATE = set("type write say tell send reply email message".split())  # what follows is content, not commands
JOIN = {"and", "then", "also", "plus", "after", "that"}
LEAD = JOIN | {"please", "now", "hype", "ok", "okay", "so", "um", "uh", "can", "could", "will", "would", "you", "i", "want",
               "to", "just", "yeah", "no", "actually", "instead", "but"}
norm = lambda w: re.sub(r"[^\w']", "", w).lower()


def head(words):
    """Position of the first word that carries meaning."""
    i = 0
    while i < len(words) and norm(words[i]) in LEAD:
        i += 1
    return i


def is_command(words):
    i = head(words)
    return i < len(words) and norm(words[i]) in VERBS


def clause_end(words, stable=None):
    """Where the first complete task ends, or 0. Only the first `stable` words are trusted.

    A task is complete once the next one has clearly begun: "open Paint and draw ..." splits,
    "find bread and butter" does not.
    """
    n = len(words) if stable is None else stable
    if not is_command(words[:n]):
        return 0
    h = head(words)
    if norm(words[h]) in DICTATE:
        return 0
    for i in range(h + 1, n):
        joined = norm(words[i]) in JOIN and norm(words[i]) != "that"
        if joined or words[i - 1][-1:] in ".!?,;":
            j = i
            while j < n and norm(words[j]) in LEAD:
                j += 1
            if j < n and norm(words[j]) in VERBS:
                return i
    return 0


def split_tasks(text):
    words, out = text.split(), []
    while words:
        i = clause_end(words) or len(words)
        part = " ".join(words[:i]).strip(" ,;")
        words = words[i:]
        if head(part.split()) < len(part.split()):
            out.append(part)
    return out


def agreed(a, b):
    """How many words two passes over the same speech have in common from the start."""
    n = 0
    for x, y in zip(a, b):
        if norm(x) != norm(y):
            break
        n += 1
    return n


HARD = re.compile(r"\b(canva|figma|photoshop|poster|logo|banner|thumbnail|flyer|draw|paint|sketch|design|edit|arrange|organi[sz]e|compare|fill (?:in|out)|sign up|book|set up|setup|"
                  r"configure|spreadsheet|presentation|every|each|all (?:the|my)|step by step|game|for me to)\b", re.I)


# About a task that is running, or waiting.
PAUSE = re.compile(r"^\W*(?:(?:please|just)\s+)?(?:pause|wait|hold on|hang on|one (?:second|sec|moment))"
                   r"(?:\W+(?:it|that|this|now|please|a (?:second|sec|moment|minute)|the task|hype))*\W*$", re.I)
CONTINUE = re.compile(r"^\W*(?:(?:please|okay|ok|now|yes)\W+)*(?:continue|resume|carry on|go on|keep going|go ahead)"
                      r"(?:\W+(?:it|that|now|please|with (?:it|that)|(?:the|that|my|your) (?:\w+ )?(?:task|work)))*\W*$", re.I)
JOINED = re.compile(r"^\W*(?:and|then|also|plus|after that)\b", re.I)
# Something for later: it goes on the list and does not disturb what is being done.
LATER = re.compile(r"\b(?:when|once|after|as soon as) (?:you(?:'re| are| have)?|that(?:'s| is)?|this(?: is)?|it(?:'s| is)?) (?:done|finished|ready|through)\b|"
                   r"^\W*(?:later|afterwards|next)\b|\b(?:later|afterwards|after (?:that|this))\W*$|\b(?:add|put)\b.+\b(?:to|on) (?:the|your|my) (?:list|to-?do)", re.I)
# The part of such a sentence that only says when.
WHEN = re.compile(r"\b(?:when|once|after|as soon as) (?:you(?:'re| are| have)?|that(?:'s| is)?|this(?: is)?|it(?:'s| is)?) (?:done|finished|ready|through)\b(?: with \w+)?[\s,]*|"
                  r"^\W*(?:later|afterwards|next)\b[\s,]*|[\s,]*\b(?:later|afterwards|after (?:that|this))\W*$", re.I)
# Only this takes something off the list.
DROPS = re.compile(r"\b(?:cancel|forget (?:about )?(?:it|that|this|the)|never ?mind|drop (?:it|that|this|the)|skip (?:it|that|this|the)|scrap (?:it|that|this|the)|leave (?:it|that|this) (?:out|be)|"
                   r"don'?t (?:do|need|want|bother)|do not (?:do|need|want)|no longer|not (?:needed|necessary) any ?more|remove .+ from the list|instead(?: of)?)\b", re.I)
# Words that point back at what was just done.
REFERS = re.compile(r"\b(it|its|that|this|them|those|these|again|more|less|instead|bigger|smaller|another|same|finish)\b", re.I)


def is_complex(text):
    """Worth the slower, stronger brain? Several tasks, long requests, or work that needs an eye for pictures."""
    text = re.sub(r"\((?:Already|Conversation)[^\n]*\n|\[voice\]", "", text)
    return len(split_tasks(text)) >= 3 or len(text.split()) > 28 or bool(HARD.search(text))
