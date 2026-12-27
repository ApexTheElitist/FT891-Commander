from collections import deque

import numpy as np
import sounddevice as sd

RATE = 48000
BLOCK = 960


def _wasapi():
    for i, api in enumerate(sd.query_hostapis()):
        if "WASAPI" in api["name"]:
            return i
    return None


def devices(kind):
    api = _wasapi()
    key = f"max_{kind}_channels"
    return {d["name"]: i for i, d in enumerate(sd.query_devices())
            if d[key] > 0 and (api is None or d["hostapi"] == api)}


class Link:
    """Carries audio from one sound device to another."""

    def __init__(self, src, dst, gain, is_open):
        self.gain = gain
        self.is_open = is_open
        self.level = 0.0
        self.buf = deque(maxlen=12)
        self.primed = False
        extra = sd.WasapiSettings(auto_convert=True) if _wasapi() is not None else None
        channels = min(2, sd.query_devices(dst)["max_output_channels"])
        self.inp = sd.InputStream(device=src, channels=1, samplerate=RATE,
                                  blocksize=BLOCK, dtype="float32",
                                  callback=self._input, extra_settings=extra)
        try:
            self.out = sd.OutputStream(device=dst, channels=channels,
                                       samplerate=RATE, blocksize=BLOCK,
                                       dtype="float32", callback=self._output,
                                       extra_settings=extra)
        except Exception:
            self.inp.close()
            raise

    def start(self):
        self.out.start()
        self.inp.start()

    def close(self):
        for stream in (self.inp, self.out):
            try:
                stream.abort()
                stream.close()
            except Exception:
                pass

    def set_open(self, on):
        if on and not self.is_open:
            self.buf.clear()
            self.primed = False
        self.is_open = on

    def _input(self, data, frames, when, status):
        x = np.tanh(data[:, 0] * self.gain)
        self.level = max(float(np.max(np.abs(x))), self.level * 0.85)
        if self.is_open:
            self.buf.append(x.copy())

    def _output(self, out, frames, when, status):
        out.fill(0)
        if not self.is_open:
            return
        if not self.primed:
            if len(self.buf) < 3:
                return
            self.primed = True
        try:
            x = self.buf.popleft()
        except IndexError:
            self.primed = False
            return
        n = min(frames, len(x))
        out[:n] = x[:n, None]


class AudioEngine:
    def __init__(self):
        self.rx = None
        self.tx = None

    @property
    def running(self):
        return self.rx is not None and self.tx is not None

    def start(self, cfg):
        self.stop()
        if cfg["headphones"] == cfg["radio_out"]:
            raise ValueError("Headphones and SignaLink output must be different devices")
        if cfg["mic"] == cfg["radio_in"]:
            raise ValueError("Microphone and SignaLink input must be different devices")
        ins, outs = devices("input"), devices("output")
        for key, table in (("mic", ins), ("radio_in", ins),
                           ("headphones", outs), ("radio_out", outs)):
            if cfg[key] not in table:
                raise ValueError(f"Audio device not selected or missing: {key}")
        try:
            self.rx = Link(ins[cfg["radio_in"]], outs[cfg["headphones"]],
                           cfg["rx_gain"] / 100, True)
            self.tx = Link(ins[cfg["mic"]], outs[cfg["radio_out"]],
                           cfg["mic_gain"] / 100, False)
            self.rx.start()
            self.tx.start()
        except Exception:
            self.stop()
            raise

    def stop(self):
        for link in (self.tx, self.rx):
            if link:
                link.set_open(False)
                link.close()
        self.rx = self.tx = None

    def transmit(self, on):
        if self.tx:
            self.tx.set_open(on)

    def mute_rx(self, muted):
        if self.rx:
            self.rx.set_open(not muted)

    def gains(self, mic, rx):
        if self.tx:
            self.tx.gain = mic / 100
        if self.rx:
            self.rx.gain = rx / 100