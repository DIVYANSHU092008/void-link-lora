"""Day 3 tests: receiver, ACK and retries.  Run:  python -m pytest tests/test_protocol.py"""

import random

from voidlink.channel import Channel
from voidlink.fragment import fragment
from voidlink.packet import TYPE_ACK, TYPE_DATA, Packet, build_packet, parse_packet
from voidlink.protocol import Receiver, send_message


def data_packets(text, msg_id=5, src=1, dst=2):
    chunks = fragment(text)
    return [build_packet(Packet(src, dst, TYPE_DATA, msg_id, i, len(chunks), c))
            for i, c in enumerate(chunks)]


class Script:
    """A channel that follows a script: True = deliver, False = lose."""

    def __init__(self, plan):
        self.plan = list(plan)
        self.packets_sent = 0
        self.airtime = 0.0

    def transmit(self, raw):
        self.packets_sent += 1
        ok = self.plan.pop(0) if self.plan else True
        return raw if ok else None


# ---------- Receiver ----------

def test_receiver_delivers_complete_message():
    rx = Receiver(node_id=2)
    for raw in data_packets("hello there"):
        assert rx.on_packet(raw) is True
    assert rx.inbox == [(1, 5, "hello there")]


def test_receiver_out_of_order():
    rx = Receiver(node_id=2)
    pkts = data_packets("z" * 250)
    for raw in reversed(pkts):
        rx.on_packet(raw)
    assert rx.inbox == [(1, 5, "z" * 250)]


def test_receiver_ignores_duplicates():
    rx = Receiver(node_id=2)
    raw = data_packets("copy that")[0]
    rx.on_packet(raw)
    rx.on_packet(raw)                         # a resend after a lost ACK
    assert len(rx.inbox) == 1                 # spoken only once


def test_receiver_rejects_damaged_packet():
    rx = Receiver(node_id=2)
    raw = bytearray(data_packets("help")[0])
    raw[9] ^= 1
    assert rx.on_packet(bytes(raw)) is False
    assert rx.rejected == 1 and rx.inbox == []


def test_receiver_ignores_packets_for_someone_else():
    rx = Receiver(node_id=3)
    assert rx.on_packet(data_packets("help")[0]) is False
    assert rx.inbox == []


def test_ack_bitmask_partial():
    rx = Receiver(node_id=2)
    pkts = data_packets("q" * 250)            # 3 fragments
    rx.on_packet(pkts[0])
    rx.on_packet(pkts[2])
    ack = parse_packet(rx.make_ack(1, 5))
    assert ack.ptype == TYPE_ACK and ack.msg_id == 5 and ack.dst == 1
    assert int.from_bytes(ack.payload, "big") == 0b101     # got 0 and 2, missing 1


def test_ack_bitmask_complete():
    rx = Receiver(node_id=2)
    for raw in data_packets("q" * 250):
        rx.on_packet(raw)
    ack = parse_packet(rx.make_ack(1, 5))
    assert int.from_bytes(ack.payload, "big") == 0b111


# ---------- Sender ----------

def test_perfect_channel_one_round():
    rx = Receiver(node_id=2)
    result = send_message("all clear", 9, Script([]), Script([]), rx)
    assert result == {"confirmed": True, "rounds": 1}
    assert rx.inbox == [(1, 9, "all clear")]


def test_resends_only_missing_fragment():
    rx = Receiver(node_id=2)
    fwd = Script([True, False, True])         # fragment 1 of 3 is lost the first time
    result = send_message("w" * 250, 9, fwd, Script([]), rx)
    assert result == {"confirmed": True, "rounds": 2}
    assert fwd.packets_sent == 4              # 3 + only the 1 missing one


def test_lost_ack_causes_resend_but_no_double_delivery():
    rx = Receiver(node_id=2)
    back = Script([False])                    # first ACK disappears
    result = send_message("copy that", 9, Script([]), back, rx)
    assert result == {"confirmed": True, "rounds": 2}
    assert len(rx.inbox) == 1


def test_gives_up_after_three_retries():
    rx = Receiver(node_id=2)
    dead = Script([False] * 100)
    result = send_message("anyone there?", 9, dead, Script([]), rx)
    assert result == {"confirmed": False, "rounds": 4}     # 1 try + 3 retries
    assert dead.packets_sent == 4


def test_noisy_channel_never_speaks_wrong_text():
    rng = random.Random(1)
    fwd, back = Channel(0.2, 0.2, rng=rng), Channel(0.2, 0.2, rng=rng)
    for n in range(300):
        rx = Receiver(node_id=2)
        send_message("help at the north gate", n % 256, fwd, back, rx)
        for _, _, text in rx.inbox:
            assert text == "help at the north gate"
