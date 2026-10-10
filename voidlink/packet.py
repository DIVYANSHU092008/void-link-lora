"""Packet format for V.O.I.D Link's LoRa layer.          >>> DAY 1 (Sat 10 Oct) <<<

Every packet on the air looks like this (sizes in bytes):

    | version | src | dst | type | msg_id | frag_idx | frag_total | payload_len | payload ... | crc16 |
    |    1    |  1  |  1  |  1   |   1    |    1     |     1      |      1      |  0..100     |   2   |

The CRC-16 is calculated over everything before it (header + payload).

Your job: fill in the three functions marked TODO.
Check yourself with:   python -m pytest tests/test_packet.py
"""

import binascii
import struct
from dataclasses import dataclass

VERSION = 1
TYPE_DATA = 0
TYPE_ACK = 1

HEADER_FORMAT = ">8B"          # 8 unsigned bytes, big-endian
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)   # = 8
CRC_SIZE = 2
MAX_PAYLOAD = 100              # bytes of text per fragment


@dataclass
class Packet:
    src: int
    dst: int
    ptype: int
    msg_id: int
    frag_idx: int
    frag_total: int
    payload: bytes


def crc16(data: bytes) -> int:
    """CRC-16/CCITT-FALSE of `data` (a number from 0 to 65535).

    TODO (1 line): Python already has this built in.
      Hint: binascii.crc_hqx(data, start_value) - the start value for CCITT-FALSE is 0xFFFF.

    Stretch goal (optional, after everything else works): write it yourself
    with a loop and XOR, using Ben Eater's CRC video. The test checks it either way.
    """
    raise NotImplementedError


def build_packet(p: Packet) -> bytes:
    """Turn a Packet into the bytes that go over the air.

    TODO:
      1. If p.payload is longer than MAX_PAYLOAD, raise ValueError.
      2. Pack the 8 header numbers with struct.pack(HEADER_FORMAT, ...).
         Order: VERSION, src, dst, ptype, msg_id, frag_idx, frag_total, len(payload)
      3. body = header + payload
      4. Return body + the CRC of body packed as 2 bytes:  struct.pack(">H", crc16(body))
    """
    raise NotImplementedError


def parse_packet(raw: bytes, check_crc: bool = True):
    """Turn received bytes back into a Packet, or return None if it's damaged.

    TODO:
      1. If raw is shorter than HEADER_SIZE + CRC_SIZE, return None.
      2. Split it: body = everything except the last 2 bytes, crc_bytes = the last 2.
      3. If check_crc is True and struct.unpack(">H", crc_bytes)[0] != crc16(body),
         return None.   <-- this one line is the whole point of the CRC
      4. Unpack the first HEADER_SIZE bytes of body with struct.unpack(HEADER_FORMAT, ...).
      5. payload = the rest of body.
      6. If version != VERSION or payload_len != len(payload), return None.
      7. Return a Packet (note: Packet has no version or length field).
    """
    raise NotImplementedError
