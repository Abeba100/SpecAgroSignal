"""Strict, replaceable receive-only parser. No protocol commands are generated.

ascii-weight is a commissioning profile, not a claim of universal TMR compatibility.
Accepted complete frames: '123.4 kg', 'WT,+00123.4,kg', optionally STX/ETX.
Unknown frames remain available in RAW; never guess a weight from arbitrary digits.
"""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Weight:
    kg: float
    source_unit: str


class Parser:
    def __init__(self, profile="raw"):
        if profile not in ("raw", "ascii-weight"):
            raise ValueError("Unknown parser profile")
        self.profile = profile
        self.buffer = bytearray()
        self.rejected = 0

    def feed(self, chunk):
        self.buffer.extend(chunk)
        frames = []
        # Both CR and LF delimit frames. ETX can delimit scoreboard frames.
        while any(c in self.buffer for c in (10, 13, 3)):
            end = min(i for i, c in enumerate(self.buffer) if c in (10, 13, 3))
            frame = bytes(self.buffer[:end]).lstrip(b"\x02")
            del self.buffer[:end + 1]
            if not frame:
                continue
            weight = None
            if self.profile != "raw":
                try:
                    line = frame.decode("ascii").strip()
                    match = re.fullmatch(r"(?:WT,)?([+-]?\d{1,7}(?:\.\d{1,3})?)[ ,]+(kg|lb)", line, re.I)
                    if match:
                        value = float(match[1])
                        unit = match[2].lower()
                        weight = Weight(value * (0.45359237 if unit == "lb" else 1), unit)
                    else:
                        self.rejected += 1
                except UnicodeDecodeError:
                    self.rejected += 1
            frames.append((frame, weight))
        if len(self.buffer) > 8192:
            self.buffer.clear()
            self.rejected += 1
        return frames
