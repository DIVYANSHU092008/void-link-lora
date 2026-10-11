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
    return binascii.crc_hqx(data, 0xFFFF)


def build_packet(p: Packet) -> bytes:
    """Turn a Packet into the bytes that go over the air.
    TODO:
      1. If p.payload is longer than MAX_PAYLOAD, raise ValueError.
      2. Pack the 8 header numbers with struct.pack(HEADER_FORMAT, ...).
         Order: VERSION, src, dst, ptype, msg_id, frag_idx, frag_total, len(payload)
      3. body = header + payload
      4. Return body + the CRC of body packed as 2 bytes:  struct.pack(">H", crc16(body))
    """
    if len(p.payload)>MAX_PAYLOAD:
        raise ValueError
    header=struct.pack(HEADER_FORMAT,VERSION,p.src, p.dst, p.ptype, p.msg_id, p.frag_idx, p.frag_total, len(p.payload))
    body=header+p.payload
    return body + struct.pack(">H",crc16(body))
def parse_packet(raw: bytes, check_crc: bool = True):
    if len(raw)<HEADER_SIZE+CRC_SIZE:
      return None
    body=raw[:-CRC_SIZE]
    crc_bytes=raw[-CRC_SIZE:]
    if check_crc and struct.unpack(">H", crc_bytes)[0] != crc16(body):
        return None  
    version, src, dst, ptype, msg_id, frag_idx, frag_total, length = \
    struct.unpack(HEADER_FORMAT, body[:HEADER_SIZE])
    payload=body[HEADER_SIZE:]
    if version!=VERSION or length!=len(payload):
        return None
    return Packet(src, dst, ptype, msg_id, frag_idx, frag_total, payload)
