"""Ears. Speech is recognised on this PC; recordings are never saved or sent.

Speech is recognised while it is still being spoken. As soon as one task is complete
("open YouTube in Brave and search ...") it is sent off, and listening continues.
"""
import collections
import ctypes
import difflib
import os
import queue
import re
import threading
import time

import numpy as np
from PySide6.QtCore import QObject, Signal

from fastpc.launch import CONFIG

from .echo import Room
from .clauses import CONTINUE, DICTATE, LEAD, PAUSE as WAIT, agreed, clause_end, head, is_command, norm, split_tasks

RATE, BLOCK = 16000, 1024
MODEL = "base"      # any language; "small" is more accurate but slower
EVERY = 0.6         # seconds of new speech between two looks at an unfinished sentence
PAUSE, END = 0.35, 0.65  # a breath; the end of what was said
SOON = 0.48  # the end, if the sentence sounds complete
OPEN = set("""and or but then also with for to in on at of from into by the a an my your his her their our this that these those is are called named
titled saying says about like as than if when so because please which who it's its very more to-do next um uh""".split())  # after these something is still to come
# Example commands steer the recogniser towards this kind of speech.
HINT = ("Hype, open Notepad. Hey Hype, open YouTube on Brave and search for lofi beats. Volume up. Next tab. Close this tab. "
        "Play the next song. Yes, send it. No, stop.")
CALL_HINT = HINT + " Hype. Hype, stop. Hype!"  # hears the bare name far better, but longer commands worse
LIKE_NAME = {"hi", "bye", "hey", "high", "height", "hight", "ha", "hyper", "hive", "hi-fi"}  # what the bare name is mistaken for
HEY = {"hey", "hay", "hi", "hei", "ok", "okay", "yo", "hello"}
NAME = {"hype", "hyped", "hypes", "hyper", "hipe", "haip", "hyp", "hive"}  # as the recogniser may spell it
SOLO = {"hype", "hipe", "haip", "hyp"}  # these also call it without "hey"
NOT_A_CALL = set("is was are were isn't wasn't and or of for about around train man house beast up over i'm it's that this".split())
_STOP = r"(?:stop|halt|freeze|cancel|abort|never ?mind|forget it|leave it|that'?s enough)"
STOP = re.compile(rf"^\W*(?:(?:no|hey|hype|okay|ok|oh|wait|hold on|please|just|now|yeah|i said)\W+)*{_STOP}(?:\W+(?:{_STOP}|it|that|this|now|please|hype|right|"
                  r"there|here|everything|already|immediately|for now|bro|man|the (?:task|work|job)|working|what you(?:'re| are) doing|doing (?:it|that|this)))*\W*$", re.I)
STOP_LAST = re.compile(r"[.!?,]\s+(?:please\W+|hype\W+)*stop(?:\W+(?:stop|it|now|please|hype))*\W*$", re.I)  # "not that one. Stop!"
HALT = {"stop", "halt", "freeze", "cancel", "abort", "wait", "pause", "hold"}  # the hands pause as soon as one of these begins


def wake_words(words):
    """How many words at the start call the dragon (0 = none): "Hey Hype", or just "Hype"."""
    if len(words) > 1 and norm(words[0]) in HEY and norm(words[1]) in NAME:
        return 2
    if words and norm(words[0]) in SOLO and not (len(words) > 1 and norm(words[1]) in NOT_A_CALL):
        return 1
    return 0


def called_at(words):
    """Where in a longer stretch of talk it is called, or None. The name alone must begin a sentence there and be
    followed by a pause or a command, so that talk about "the hype" does not count."""
    for i in range(len(words)):
        n = wake_words(words[i:])
        if n == 2 or (n == 1 and (i == 0 or (words[i - 1][-1:] in ".!?,;" and (
                words[i][-1:] in ".!?,;" or is_command(words[i + 1:]))))):
            return i
    return None


class Ears(QObject):
    heard = Signal(str, bool)  # one task, without the wake words; first of what is being said?
    overheard = Signal(str)  # said without the name while a task is running
    called = Signal()     # the name was just heard, the rest may still be coming
    woke = Signal()       # the name alone was said: now waiting for the command
    level = Signal(float)
    state = Signal(str)   # listening | idle
    failed = Signal(str)
    found = Signal()      # the microphone is back

    ending = Signal()     # a request seems to be complete; it follows in a moment unless more is said
    halt = Signal(bool)  # something like "stop" began (True), or it turned out to be over (False)

    def __init__(self):
        super().__init__()
        self.always = False       # listen for the name all the time
        self.armed_until = 0.0    # until then, whatever is said is for the dragon
        self.follow_until = 0.0   # until then, a sentence that starts like a command is, too
        self.instant = lambda text: False  # is this already a complete command?
        self.working = lambda: False       # is a task running? Then everything said may be guidance
        self.reviewing = lambda: False     # was one just finished? Then everything may be about its result
        self.whole = lambda: False         # is a question open? Then an answer is not taken apart
        self.every = EVERY
        self.microphone = CONFIG["microphone"]  # start of a name to use only that one, or "" for all
        self.names = []  # people and projects the user talks about, spelled right
        self.room = Room(BLOCK, lambda: self.microphone)  # all microphones, without what the PC plays
        self._thread = None
        self._finish = False
        self._model = None

    @staticmethod
    def have_model():
        from faster_whisper.utils import download_model
        try:
            download_model(MODEL, local_files_only=True)
            return True
        except Exception:
            return False

    @property
    def armed(self):
        return time.monotonic() < self.armed_until

    @property
    def following(self):
        return time.monotonic() < self.follow_until

    def set_always(self, on):
        self.always = on
        if on:
            self._ensure()

    def listen(self, secs=8):
        self.armed_until = time.monotonic() + secs
        self.state.emit("listening")
        self._ensure()

    def follow(self, secs):
        self.follow_until = time.monotonic() + secs

    def finish(self):
        self._finish = True

    def _ensure(self):
        if not (self._thread and self._thread.is_alive()):
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()

    def _run(self):
        try:
            if self._model is None:
                waiting = self.armed
                self.load()
                if waiting:
                    self.listen()
        except Exception as e:
            self.armed_until = 0
            self.failed.emit(f"Voice problem: {e}")
            return self.state.emit("idle")
        import comtypes
        comtypes.CoInitializeEx(0)
        told, since = False, time.monotonic()
        self.room.start()
        while self.always or self.armed:
            try:
                self.segment(self.room.read, self.room.behind, self.room)
            except Exception as e:  # never go deaf because of one bad moment
                self.failed.emit(f"Voice problem: {type(e).__name__}. I'm listening again.")
                time.sleep(1)
            if self.room.alive:
                since = time.monotonic()
                if told:
                    told = False
                    self.found.emit()
            elif not told and time.monotonic() - since > 3:
                told = True
                self.armed_until = 0
                self.failed.emit("No microphone is connected. I'll listen as soon as there is one.")
        self.room.stop()
        self.state.emit("idle")

    def _from_pc(self, words, samples):
        """Is the PC itself saying this, in a video for example?"""
        mic = self.room.best
        if not mic or mic.echo.delay is None or not words:
            return False
        played = self.room.pc.read(self.room.at - samples - mic.echo.delay - RATE // 4, samples + RATE // 2)
        if np.sqrt(np.mean(played ** 2)) < 0.003:
            return False
        said = {norm(w[0]) for w in self.transcribe(played)}
        return sum(norm(w) in said for w in words) >= 0.6 * len(words)

    # ---------------------------------------------------------------- one stretch of speech
    def segment(self, read, behind=lambda: 0, room=None):
        before = collections.deque(maxlen=6)  # keeps the first syllable
        floor, was_armed = 0.005, False
        self._reset()
        while self.always or self.armed or self.parts:
            block = read()
            if block is None:
                return
            if room:
                room.hold = self.talking
            loud = float(np.sqrt(np.mean(block ** 2)))
            if self.armed or self.following:
                self.level.emit(min(1.0, loud * 12))
            if was_armed and not self.armed and not self.parts:
                self.state.emit("idle")  # nobody spoke in time
            was_armed = self.armed
            speech = room.best.speech if room else loud > max(floor * 3, 0.008)
            if not speech:
                floor = min(0.02, floor * 0.95 + loud * 0.05)
                if not self.talking:
                    before.append(block)
                    self._finish = False
                    continue
            if speech and not self.talking:
                self.talking, self.parts = True, list(room.best.before if room else before)
                self.owner = "me" if self.armed else None
            self.parts.append(block)
            self.new += BLOCK / RATE
            self.quiet = 0.0 if speech else self.quiet + BLOCK / RATE
            if self.armed:  # do not run out of time in mid-sentence
                self.armed_until = max(self.armed_until, time.monotonic() + 2)
            if speech:
                self.spoken, self.complete = self.spoken + 1, False
            if self.quiet > (SOON if self.complete else END) or self._finish or len(self.parts) * BLOCK > 25 * RATE:
                self._finish = False
                self._pass(final=True)
                self._reset()
                before.clear()
            elif self.owner == "other":
                del self.parts[:-40]  # somebody else's talk is thrown away, unless the name comes up in it
                if self.new >= 0.6 and self.every < 0.5 and behind() < 8:
                    self._called_between()
            elif (pause := 0.2 if self.halted else PAUSE) < self.quiet <= pause + BLOCK / RATE:
                self._pass(breath=True)
            elif self.new >= self.every and self.quiet < 0.2 and behind() < 8:
                self._pass()

    def _called_between(self):
        """People talk, or something hums on: "Hey Hype" still counts."""
        self.new = 0.0
        found = self.transcribe(np.concatenate(self.parts))
        words = [w[0] for w in found]
        i = called_at(words)
        if i is None or self._from_pc(words[i:i + 2], len(self.parts) * BLOCK):
            return
        self.owner, self.last, self.tail = "me", [], ""
        self._drop(max(0, found[i][1] - 0.1))
        self._pass()

    halted = False
    complete = False  # does what was said up to this breath sound like a whole sentence?
    spoken = 0        # blocks with speech so far; what was recognised after the last one still holds at the end
    known = None

    def _listen(self, audio, breath):
        """Recognise it, unless nothing but silence has come since that was done."""
        if self.known and self.known[0] == self.spoken:
            return self.known[1]
        found = self.transcribe(audio)
        self.known = (self.spoken, found) if breath else None
        return found

    def _whole_sentence(self, words):
        return len(words) > 1 and words[-1][-1:] in ".!?" and words[-1][-3:] != "..." and norm(words[-1]) not in OPEN \
            and norm(words[head(words)] if head(words) < len(words) else "") not in DICTATE

    def _reset(self):
        if self.halted:
            self.halted = False
            self.halt.emit(False)
        self.parts, self.last, self.talking, self.woken = [], [], False, False
        self.known, self.complete = None, False
        self.owner = None  # None = not known yet, "me" = for the dragon, "other" = not
        self.new = self.quiet = 0.0
        self.sent, self.tail, self.first = False, "", True
        self.solo = ""  # the command word that seemed to follow the bare name

    def _send(self, text):
        text = text.strip(" ,;")
        if text:
            self.heard.emit(text, self.first)
            self.first = False

    def _only_called(self, final):
        """The name and nothing after it: wait for what comes."""
        if final and self.woken and not self.sent:
            self.listen()
            self.woke.emit()

    def _drop(self, seconds):
        """Forget the audio of words already dealt with."""
        self.known = None
        audio = np.concatenate(self.parts or [np.zeros(0, "float32")])[max(0, int(seconds * RATE)):]
        self.parts, self.last = [audio[i:i + BLOCK] for i in range(0, len(audio), BLOCK)], []

    def _pass(self, final=False, breath=False):
        self.new = 0.0
        if self.owner == "other" or not self.parts:
            return
        audio = np.concatenate(self.parts)
        if len(audio) < RATE * 0.35:
            return self._only_called(final)
        found = self._listen(audio, breath)  # [(word, start, end)]
        if found and self.tail and found[0][1] < 0.3 and norm(found[0][0]) not in LEAD and \
                difflib.SequenceMatcher(None, norm(found[0][0]), self.tail).ratio() >= 0.6:  # "Brave" leaves "save"
            found = found[1:]
        if (final or breath) and self.owner is None:
            found = self._maybe_name(audio, found)
        words = [w[0] for w in found]
        if self._from_pc(words, len(audio)):
            if final or len(words) >= 3:
                self.owner = "other"
            return
        if words and not self.halted and self.working():
            named = wake_words(words)
            if (words[named:] and norm(words[named:][min(head(words[named:]), len(words) - named - 1)]) in HALT) or STOP_LAST.search(" ".join(words)):
                self.halted = True
                self.halt.emit(True)
        i = called_at(words) if self.owner is None else 0
        if i:  # "okay so, Hype, open Notepad"
            self._drop(max(0, found[i][1] - 0.05))
            found = [(w, a - found[i][1], b - found[i][1]) for w, a, b in found[i:]]
            words = words[i:]
        n = wake_words(words)
        if self.owner is None and n == 1 and not (final or breath):
            next_word, before = norm(words[1]) if is_command(words[1:]) else "", self.solo
            self.solo = next_word
            if not next_word or next_word != before:
                return  # "Hype" or "Hype is ..."? The next look will tell
        if n:
            self.owner, self.woken = "me", True
            self.called.emit()
            self.armed_until = max(self.armed_until, time.monotonic() + 2)
            self.state.emit("listening")
            rest = found[n:]
            self._drop(rest[0][1] if rest else len(audio) / RATE)
            shift = rest[0][1] if rest else 0
            found = [(w, a - shift, b - shift) for w, a, b in rest]
            words = words[n:]
        if self.owner is None:
            text, named = " ".join(words), any(norm(w) == "hype" for w in words)
            working = self.working()
            if working and (final or breath) and STOP_LAST.search(text):
                text, words = "stop", ["stop"]
            if STOP.match(text) or WAIT.match(text) or CONTINUE.match(text) or (working and self.instant(text)):
                clear = final or breath  # "pause" may still become "pause the song"
            else:
                clear = named or not working
            if self.following and clear and (is_command(words) or named or (working and STOP.match(text))):
                self.owner = "me"
            elif working:
                if final and len(words) > 1:
                    self.overheard.emit(text)
                return
            elif self.following and self.reviewing():
                if final and words:
                    self.overheard.emit(text)
                return
            elif final or len(words) >= 5 or len(audio) > 2.6 * RATE:
                self.owner = "other"
                return
            else:
                return
        if not words:
            return self._only_called(final)
        text = " ".join(words)
        if final:
            self.armed_until = 0
            self.state.emit("idle")
            for task in [text] if self.whole() else split_tasks(text) or [text]:
                self._send(task)
        elif self.whole() and not STOP.match(text):
            return
        elif (STOP.match(text) and (breath or self.last == words or not self.working())) or (breath and self.instant(text)):
            self.sent = True
            self._send(text)
            self._drop(len(audio) / RATE)
        else:
            i = clause_end(words, agreed(self.last, words))
            if i:
                self.sent = True
                self._send(" ".join(words[:i]))
                self.tail = norm(words[i - 1])  # its sound may linger at the cut
                self._drop(max(found[i][1], found[i - 1][2]) + 0.04)
            else:
                self.last = words
                if breath and self._whole_sentence(words):
                    self.complete = True
                    self.ending.emit()

    def load(self):
        """On an NVIDIA card one look takes under 0.1 s, on the processor about 0.7 s."""
        from faster_whisper import WhisperModel, download_model
        try:
            model = download_model(MODEL, local_files_only=True)  # asking online first can take 20 seconds
        except Exception:
            model = MODEL  # the very first start
        for folder in CONFIG["nvidia_folders"]:
            folder = os.path.expandvars(folder)
            try:
                for name in ("cublasLt64_12.dll", "cublas64_12.dll"):
                    ctypes.CDLL(os.path.join(folder, name))
                self._model = WhisperModel(model, device="cuda", compute_type="float16")
                self.transcribe(np.zeros(RATE, "float32"))  # fails here if the card cannot be used
                self.every = 0.3
                return
            except Exception:
                continue
        self._model = WhisperModel(model, device="cpu", compute_type="int8", cpu_threads=4)

    def _maybe_name(self, audio, found):
        """A very short sound like "Hi" is listened to once more, because it may have been the name."""
        if len(audio) > 2 * RATE or not 0 < len(found) <= 4 or not self._model or any(norm(w[0]) not in LIKE_NAME for w in found):
            return found
        again = self.transcribe(audio, CALL_HINT)
        return again[:1] if again and norm(again[0][0]) in SOLO else found

    def transcribe(self, audio, hint=HINT):
        parts, _ = self._model.transcribe(
            audio, language=CONFIG["speech_language"], beam_size=1, temperature=0.0, max_new_tokens=120,
            vad_filter=True, initial_prompt=(f"With {', '.join(self.names)}. " if self.names else "") + hint, word_timestamps=True, condition_on_previous_text=False)
        return [(w.word.strip(), w.start, w.end) for p in parts
                if p.no_speech_prob < 0.6 and p.avg_logprob > -0.9 for w in p.words if w.word.strip()]
