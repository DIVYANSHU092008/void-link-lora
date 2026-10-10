"""Day 1 tests: packet building, parsing and CRC.  Run:  python -m pytest tests/test_packet.py"""

from voidlink.packet import (CRC_SIZE, HEADER_SIZE, TYPE_DATA, Packet,
                             build_packet, crc16, parse_packet)


def sample():
    return Packet(src=1, dst=2, ptype=TYPE_DATA, msg_id=7, frag_idx=0, frag_total=1,
                  payload=b"help")


def test_crc16_known_value():
    # CRC-16/CCITT-FALSE of "123456789" is 0x29B1 - the standard check value
    assert crc16(b"123456789") == 0x29B1


def test_crc16_detects_one_letter_change():
    assert crc16(b"help") != crc16(b"kelp")


def test_packet_length():
    raw = build_packet(sample())
    assert len(raw) == HEADER_SIZE + len(b"help") + CRC_SIZE      # 8 + 4 + 2 = 14


def test_header_bytes():
    raw = build_packet(sample())
    # version, src, dst, type, msg_id, frag_idx, frag_total, payload_len
    assert list(raw[:8]) == [1, 1, 2, 0, 7, 0, 1, 4]
    assert raw[8:12] == b"help"


def test_round_trip():
    assert parse_packet(build_packet(sample())) == sample()


def test_flipped_bit_is_rejected():
    raw = bytearray(build_packet(sample()))
    raw[9] ^= 0b00000100                     # flip one bit inside the payload
    assert parse_packet(bytes(raw)) is None


def test_flipped_bit_passes_without_crc():
    # Shows WHY we need the CRC: without it, damaged text gets through
    raw = bytearray(build_packet(sample()))
    raw[8] ^= 0b00000011                     # "help" -> "kelp"
    p = parse_packet(bytes(raw), check_crc=False)
    assert p is not None and p.payload == b"kelp"


def test_too_short_is_rejected():
    assert parse_packet(b"\x01\x02\x03") is None


def test_payload_limit():
    big = Packet(1, 2, TYPE_DATA, 0, 0, 1, b"x" * 101)
    try:
        build_packet(big)
    except ValueError:
        return
    raise AssertionError("a 101-byte payload should raise ValueError")
