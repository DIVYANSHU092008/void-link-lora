"""A fake LoRa radio link: it can lose packets and flip bits.

This file is complete - you don't need to change it. Read it so you know
how the simulated "air" behaves.
"""

import math
import random


def time_on_air(n_bytes: int, sf: int = 9, bw: float = 125e3, cr: int = 1,
                preamble: int = 8, crc: bool = True, explicit_header: bool = True) -> float:
    """Seconds one LoRa packet of `n_bytes` spends on air (Semtech AN1200.13 formula)."""
    de = 1 if (bw == 125e3 and sf >= 11) else 0          # low data rate optimisation
    ih = 0 if explicit_header else 1
    t_sym = (2 ** sf) / bw
    n_payload = 8 + max(math.ceil((8 * n_bytes - 4 * sf + 28 + 16 * crc - 20 * ih)
                                  / (4 * (sf - 2 * de))) * (cr + 4), 0)
    return (preamble + 4.25 + n_payload) * t_sym


class Channel:
    """One direction of the radio link (sender -> receiver, or back)."""

    def __init__(self, loss_rate: float = 0.0, corrupt_rate: float = 0.0,
                 sf: int = 9, rng: random.Random | None = None):
        self.loss_rate = loss_rate          # chance a packet disappears
        self.corrupt_rate = corrupt_rate    # chance one bit gets flipped
        self.sf = sf
        self.rng = rng or random.Random()
        self.packets_sent = 0
        self.airtime = 0.0                  # total seconds of transmission

    def transmit(self, raw: bytes):
        """Send `raw` over the air. Returns what arrives, or None if it was lost."""
        self.packets_sent += 1
        self.airtime += time_on_air(len(raw), sf=self.sf)
        if self.rng.random() < self.loss_rate:
            return None
        if self.rng.random() < self.corrupt_rate:
            data = bytearray(raw)
            bit = self.rng.randrange(len(data) * 8)
            data[bit // 8] ^= 1 << (bit % 8)          # flip one bit
            return bytes(data)
        return raw
