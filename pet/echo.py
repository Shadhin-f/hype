"""Reads sound straight from Windows, and keeps the PC's own sound out of Hype's ears.

`Loopback` reads what the PC is playing (Windows offers this to any program; nothing is saved).
`Canceller` learns how that sound arrives in the microphone and takes it away, so that a video
in the room is not mistaken for the user, and the user is still heard while it plays.
"""
import ctypes
import re
import threading
import time
import winreg
from collections import deque
from ctypes import POINTER, c_float, c_int64, c_uint32, c_uint64, c_void_p

import comtypes
import numpy as np
from comtypes import COMMETHOD, GUID, HRESULT

RATE = 16000


class _Format(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("tag", ctypes.c_ushort), ("channels", ctypes.c_ushort), ("rate", c_uint32), ("bytes", c_uint32),
                ("align", ctypes.c_ushort), ("bits", ctypes.c_ushort), ("extra", ctypes.c_ushort)]


class _Capture(comtypes.IUnknown):
    _iid_ = GUID("{C8ADBD64-E71E-48A0-A4DE-185C395CD317}")
    _methods_ = [
        COMMETHOD([], HRESULT, "GetBuffer", (["in"], POINTER(c_void_p)), (["in"], POINTER(c_uint32)),
                  (["in"], POINTER(c_uint32)), (["in"], POINTER(c_uint64)), (["in"], POINTER(c_uint64))),
        COMMETHOD([], HRESULT, "ReleaseBuffer", (["in"], c_uint32)),
        COMMETHOD([], HRESULT, "GetNextPacketSize", (["in"], POINTER(c_uint32)))]


class _Client(comtypes.IUnknown):
    _iid_ = GUID("{1CB9AD4C-DBFA-4C32-B178-C2F568A703B2}")
    _methods_ = [
        COMMETHOD([], HRESULT, "Initialize", (["in"], c_uint32), (["in"], c_uint32), (["in"], c_int64),
                  (["in"], c_int64), (["in"], POINTER(_Format)), (["in"], c_void_p)),
        COMMETHOD([], HRESULT, "GetBufferSize", (["in"], POINTER(c_uint32))),
        COMMETHOD([], HRESULT, "GetStreamLatency", (["in"], POINTER(c_int64))),
        COMMETHOD([], HRESULT, "GetCurrentPadding", (["in"], POINTER(c_uint32))),
        COMMETHOD([], HRESULT, "IsFormatSupported", (["in"], c_uint32), (["in"], POINTER(_Format)), (["in"], c_void_p)),
        COMMETHOD([], HRESULT, "GetMixFormat", (["in"], POINTER(POINTER(_Format)))),
        COMMETHOD([], HRESULT, "GetDevicePeriod", (["in"], c_void_p), (["in"], c_void_p)),
        COMMETHOD([], HRESULT, "Start"), COMMETHOD([], HRESULT, "Stop"), COMMETHOD([], HRESULT, "Reset"),
        COMMETHOD([], HRESULT, "SetEventHandle", (["in"], c_void_p)),
        COMMETHOD([], HRESULT, "GetService", (["in"], POINTER(GUID)), (["in"], POINTER(c_void_p)))]


class _Device(comtypes.IUnknown):
    _iid_ = GUID("{D666063F-1587-4E43-81F1-B948E807363F}")
    _methods_ = [
        COMMETHOD([], HRESULT, "Activate", (["in"], POINTER(GUID)), (["in"], c_uint32), (["in"], c_void_p),
                  (["in"], POINTER(c_void_p))),
        COMMETHOD([], HRESULT, "OpenPropertyStore", (["in"], c_uint32), (["in"], c_void_p)),
        COMMETHOD([], HRESULT, "GetId", (["in"], POINTER(ctypes.c_wchar_p)))]


class _List(comtypes.IUnknown):
    _iid_ = GUID("{0BD7A1BE-7A1A-44DB-8397-CC5392387B5E}")
    _methods_ = [
        COMMETHOD([], HRESULT, "GetCount", (["in"], POINTER(c_uint32))),
        COMMETHOD([], HRESULT, "Item", (["in"], c_uint32), (["in"], POINTER(POINTER(_Device))))]


class _Devices(comtypes.IUnknown):
    _iid_ = GUID("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
    _methods_ = [
        COMMETHOD([], HRESULT, "EnumAudioEndpoints", (["in"], c_uint32), (["in"], c_uint32),
                  (["in"], POINTER(POINTER(_List)))),
        COMMETHOD([], HRESULT, "GetDefaultAudioEndpoint", (["in"], c_uint32), (["in"], c_uint32),
                  (["in"], POINTER(POINTER(_Device)))),
        COMMETHOD([], HRESULT, "GetDevice", (["in"], ctypes.c_wchar_p), (["in"], POINTER(POINTER(_Device))))]


def _enumerator():
    return comtypes.CoCreateInstance(GUID("{BCDE0395-E52F-467C-8E3D-C4579291692E}"), interface=_Devices)


def _default(devices, capture):
    dev, name = POINTER(_Device)(), ctypes.c_wchar_p()
    devices.GetDefaultAudioEndpoint(int(capture), 0, ctypes.byref(dev))
    dev.GetId(ctypes.byref(name))
    return name.value


# Inputs that carry the PC's own sound, or none at all.
NOT_A_MIC = re.compile(r"stereo mix|what u hear|loopback|virtual|cable|voicemeeter|wave out", re.I)


def inputs(devices=None):
    """{id: name} of the microphones that are connected now. Always up to date."""
    devices = devices or _enumerator()
    found, count, out = POINTER(_List)(), c_uint32(), {}
    devices.EnumAudioEndpoints(1, 1, ctypes.byref(found))
    found.GetCount(ctypes.byref(count))
    wireless = {}
    for i in range(count.value):
        dev, key = POINTER(_Device)(), ctypes.c_wchar_p()
        found.Item(i, ctypes.byref(dev))
        dev.GetId(ctypes.byref(key))
        name, bus = _about(key.value)
        if not NOT_A_MIC.search(name):
            (wireless if bus.startswith("BTH") else out)[key.value] = name
    if wireless:  # using a Bluetooth microphone makes its music sound like a phone: only when it is the one in use
        try:
            chosen = _default(devices, True)
        except (OSError, comtypes.COMError):
            chosen = ""
        out.update({k: n for k, n in wireless.items() if not out or k == chosen})
    return out


def _about(key):
    """(name, bus) of an input, as Windows has them in its registry."""
    path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Capture\%s\Properties" % key.rsplit(".", 1)[-1]
    get = lambda k, v: str(winreg.QueryValueEx(k, v)[0])
    name, bus = "Microphone", ""
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as k:
            name = f'{get(k, "{a45c254e-df1c-4efd-8020-67d146a850e0},2")} ({get(k, "{b3f8fa53-0004-438e-9003-51a46e139bfc},6")})'
            bus = get(k, "{a45c254e-df1c-4efd-8020-67d146a850e0},24")
    except OSError:
        pass
    return name, bus


class Sound:
    """The latest sound of one device, as 16 kHz mono on the clock of time.perf_counter().
    With an `endpoint` a microphone, without one whatever the PC is playing."""
    KEEP = RATE * 32

    def __init__(self, endpoint=None):
        self.endpoint = endpoint
        self.ring = np.zeros(self.KEEP, "float32")
        self.end = 0  # absolute sample number (seconds * RATE) up to which it is written
        self.lock = threading.Lock()
        self.running = self.ok = False

    def start(self):
        if not self.running:
            self.running = True
            threading.Thread(target=self._run, daemon=True).start()

    def stop(self):
        self.running = False

    def read(self, start, count):
        """`count` samples from absolute sample `start`. Silence where nothing was played."""
        out = np.zeros(count, "float32")
        with self.lock:
            a, b = max(start, self.end - self.KEEP + 1), min(start + count, self.end)
            if b > a:
                out[a - start:b - start] = self.ring[np.arange(a, b) % self.KEEP]
        return out

    def write(self, at, x):
        with self.lock:
            if abs(at - self.end) < RATE // 50:
                at = self.end  # packets follow on without a seam
            elif at > self.end:
                self.ring[np.arange(max(self.end, at - self.KEEP), at) % self.KEEP] = 0
            self.ring[np.arange(at, at + len(x)) % self.KEEP] = x
            self.end = max(self.end, at + len(x))

    def _run(self):
        comtypes.CoInitializeEx(0)
        while self.running:
            try:
                self._listen()
            except (OSError, comtypes.COMError):
                pass  # unplugged, switched over or taken by a program: open it anew
            self.ok = False
            time.sleep(0.5)

    def _listen(self):
        devices, dev = _enumerator(), POINTER(_Device)()
        name = self.endpoint or _default(devices, False)
        devices.GetDevice(name, ctypes.byref(dev))
        p = c_void_p()
        dev.Activate(ctypes.byref(_Client._iid_), 23, None, ctypes.byref(p))
        client = ctypes.cast(p, POINTER(_Client))
        fmt = POINTER(_Format)()
        client.GetMixFormat(ctypes.byref(fmt))
        f = fmt.contents
        client.Initialize(0, 0 if self.endpoint else 0x00020000, 2_000_000, 0, fmt, None)  # shared, 0.2 s
        p2 = c_void_p()
        client.GetService(ctypes.byref(_Capture._iid_), ctypes.byref(p2))
        cap = ctypes.cast(p2, POINTER(_Capture))
        rate, ch = f.rate, f.channels
        taps = 8 * max(1, rate // RATE) + 1
        low = np.sinc(np.linspace(-4, 4, taps) * 0.92) * np.hanning(taps)
        low = (low / low.sum()).astype("float32")
        tail, spot = np.zeros(taps - 1, "float32"), 0.0
        client.Start()
        self.ok, checked, fed = True, time.monotonic(), time.monotonic()
        data, n, flags, pos, qpc = c_void_p(), c_uint32(), c_uint32(), c_uint64(), c_uint64()
        try:
            while self.running:
                cap.GetNextPacketSize(ctypes.byref(n))
                if not n.value:
                    if self.endpoint and time.monotonic() - fed > 1.5:
                        return  # a microphone always sends something, so this one hangs
                    if not self.endpoint and time.monotonic() - checked > 3:
                        checked = time.monotonic()
                        if _default(devices, False) != name:
                            return
                    time.sleep(0.01)
                    continue
                fed = time.monotonic()
                cap.GetBuffer(ctypes.byref(data), ctypes.byref(n), ctypes.byref(flags), ctypes.byref(pos), ctypes.byref(qpc))
                if flags.value & 2:
                    x = np.zeros(n.value, "float32")
                else:
                    x = np.frombuffer((c_float * (n.value * ch)).from_address(data.value), "float32")
                    x = x.reshape(-1, ch)[:, :2].mean(axis=1).astype("float32")
                cap.ReleaseBuffer(n.value)
                y = np.convolve(np.concatenate([tail, x]), low, "valid")
                tail = np.concatenate([tail, x])[-(taps - 1):]
                step = rate / RATE
                at = np.arange(spot, len(y) - 1e-9, step)
                spot = at[-1] + step - len(y) if len(at) else spot - len(y)
                t, now = qpc.value / 1e7, time.perf_counter()
                if flags.value & 4 or not now - 1 < t <= now:  # the driver gave no usable time
                    t = now - n.value / rate
                self.write(round(t * RATE), np.interp(at, np.arange(len(y)), y).astype("float32"))
        finally:
            client.Stop()


class Canceller:
    """Takes a known sound out of the microphone signal (a frequency-domain Kalman filter, which
    does not lose its way when the user speaks at the same time)."""
    M, N = 256, 20  # samples in a block, blocks of echo it can model (0.32 s)
    LEAD = 640      # the filter starts this much before the estimated arrival

    def __init__(self):
        self.reset()
        self.delay = None        # samples between playing and hearing
        self.guess = None
        self.mic = np.zeros(RATE * 2, "float32")
        self.since = 0

    def reset(self):
        bins = self.M + 1
        self.X = np.zeros((self.N, bins), complex)
        self.H = np.zeros((self.N, bins), complex)
        self.P = np.ones((self.N, bins)) * 1.0
        self.noise = np.zeros(bins)
        self.old = np.zeros(self.M)

    def clean(self, mic, start, source):
        """mic: samples from absolute sample `start` on. source.read(start, count) gives what was played."""
        n = len(mic)
        self.mic = np.concatenate([self.mic[n:], mic])
        self.since += n
        if self.since >= RATE:
            self.since = 0
            self._locate(start + n, source)
        if self.delay is None:
            return mic
        ref = source.read(start - self.delay + self.LEAD, n).astype(float)
        out = np.empty(n, "float32")
        for i in range(0, n, self.M):
            out[i:i + self.M] = self._block(ref[i:i + self.M], mic[i:i + self.M].astype(float))
        if np.mean(out ** 2) < 0.0144 * np.mean(mic ** 2):
            out *= 0.1  # nearly all of it was the PC: what is left is residue, not somebody speaking
        return out

    def _locate(self, end, source):
        """How long the sound takes from the PC to the microphone, from the last two seconds."""
        size, span = len(self.mic), RATE // 2
        ref = source.read(end - size - span, size + span)
        if np.sqrt(np.mean(ref ** 2)) < 1e-3 or np.sqrt(np.mean(self.mic ** 2)) < 1e-4:
            return
        F = 1 << 17
        c = np.fft.rfft(self.mic, F) * np.conj(np.fft.rfft(ref, F))
        r = np.fft.irfft(c / (np.abs(c) + 1e-9), F)
        lags = np.concatenate([r[-span - RATE // 10:], r[:RATE // 10]])  # mic index minus ref index
        k = int(np.argmax(np.abs(lags)))
        if np.abs(lags[k]) < 9 * np.sqrt(np.mean(lags ** 2)):
            return  # the PC's sound does not reach the microphone, as with headphones
        delay = k - span - RATE // 10 + span
        if self.delay is None or abs(delay - self.delay) > 200:
            if self.guess is not None and abs(delay - self.guess) < 60:
                self.delay = delay  # seen twice, so not a chance match
                self.reset()
            self.guess = delay

    def _block(self, x, d):
        M = self.M
        self.X = np.roll(self.X, 1, axis=0)
        self.X[0] = np.fft.rfft(np.concatenate([self.old, x]))
        self.old = x
        e = d - np.fft.irfft((self.H * self.X).sum(axis=0))[M:]
        E = np.fft.rfft(np.concatenate([np.zeros(M), e]))
        self.noise = 0.7 * self.noise + 0.3 * np.abs(E) ** 2
        power = np.abs(self.X) ** 2
        gain = self.P / ((power * self.P).sum(axis=0) + 2 * self.noise + 1e-6)
        step = gain * np.conj(self.X) * E
        t = np.fft.irfft(step, axis=1)
        t[:, M:] = 0
        A = 0.9995
        self.H = A * (self.H + np.fft.rfft(t, axis=1))
        self.P = A * A * np.maximum(1 - 0.5 * gain * power, 0) * self.P + (1 - A * A) * np.abs(self.H) ** 2 + 1e-8
        return e


class Mic:
    """One microphone: its sound without the PC's, and how clearly somebody speaks into it."""

    def __init__(self, sound, name=""):
        self.sound, self.name = sound, name
        self.echo = Canceller()
        self.before = deque(maxlen=6)     # keeps the first syllable
        self.levels = deque(maxlen=62)    # 4 seconds
        self.block, self.level, self.clear, self.speech = None, 0.0, 0.0, False

    def hear(self, start, count, pc):
        if self.block is not None:
            self.before.append(self.block)
        raw = self.sound.read(start, count)
        self.block = self.echo.clean(raw, start, pc)
        self.level = float(np.sqrt(np.mean(self.block ** 2)))
        self.levels.append(self.level)
        # The quietest moments of the last seconds are the noise of the room. A steady noise so
        # becomes part of it, while speech has gaps.
        floor = max(float(np.percentile(self.levels, 8)), 2e-4)
        now = self.level / floor
        self.clear = 0.6 * self.clear + 0.4 * now
        self.speech = now > 2.8 and self.level > 0.0015
        return self.speech


class Room:
    """All microphones at once. `read` gives the sound of the one the voice is coming in on."""
    LATE = 0.12  # seconds to wait for the slowest one

    def __init__(self, block, only=lambda: "", find=inputs, make=Sound, clock=time.perf_counter):
        self.size, self.only, self.find, self.make, self.clock = block, only, find, make, clock
        self.pc = make()
        self.mics = {}
        self.best = None
        self.at = None       # absolute sample up to which it has been read
        self.looked = 0.0
        self.hold = False    # somebody is speaking: stay with this one
        self.lock = threading.Lock()

    def start(self):
        self.pc.start()

    def stop(self):
        for m in self.mics.values():
            m.sound.stop()
        self.pc.stop()
        self.mics, self.best = {}, None

    def refresh(self):
        """Microphones come and go."""
        self.looked = self.clock()
        try:
            now = self.find()
        except (OSError, comtypes.COMError):
            return
        only = self.only().lower()
        if only:
            now = {k: n for k, n in now.items() if n.lower().startswith(only)}
        for k in [k for k in self.mics if k not in now]:
            self.mics.pop(k).sound.stop()
        for k, n in now.items():
            if k not in self.mics:
                self.mics[k] = Mic(self.make(k), n)
                self.mics[k].sound.start()
        if self.best not in self.mics.values():
            self.best = next(iter(self.mics.values()), None)
            self.hold = False

    @property
    def alive(self):
        return any(m.sound.ok for m in self.mics.values())

    def behind(self):
        """Blocks that are waiting to be read."""
        return 0 if self.at is None else (self.clock() - self.LATE) * RATE / self.size - self.at / self.size

    def read(self):
        """The next block, or None if there is no microphone at the moment."""
        if self.clock() - self.looked > 1:
            self.refresh()
        if not self.alive:
            time.sleep(0.1)
            self.at = None
            return None
        now = self.clock()
        if self.at is None or now * RATE - self.at > 25 * RATE:
            self.at = round((now - self.LATE) * RATE) - self.size
        end = self.at + self.size
        while any(m.sound.ok and m.sound.end < end for m in self.mics.values()) and self.clock() * RATE < end + self.LATE * RATE:
            time.sleep(0.005)
        for m in self.mics.values():
            m.hear(self.at, self.size, self.pc)
        self.at = end
        self.choose()
        return self.best.block

    def choose(self):
        """The clearest voice wins. In mid-sentence only a much clearer one does."""
        top = max(self.mics.values(), key=lambda m: m.clear if m.sound.ok else -1)
        if top is not self.best and top.speech and (
                not self.best.sound.ok or top.clear > self.best.clear * (4 if self.hold else 1.3)):
            self.best = top
