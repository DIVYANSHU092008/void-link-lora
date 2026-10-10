"""Day 2 tests: fragmentation and reassembly.  Run:  python -m pytest tests/test_fragment.py"""

from voidlink.fragment import fragment, reassemble


def test_short_message_is_one_fragment():
    assert fragment("help") == [b"help"]


def test_empty_message():
    assert fragment("") == [b""]


def test_exactly_100_bytes_is_one_fragment():
    assert len(fragment("a" * 100)) == 1


def test_250_bytes_is_three_fragments():
    chunks = fragment("a" * 250)
    assert [len(c) for c in chunks] == [100, 100, 50]


def test_round_trip_in_order():
    text = "Need water at the bridge. " * 10
    chunks = fragment(text)
    assert reassemble(dict(enumerate(chunks)), len(chunks)) == text


def test_round_trip_out_of_order():
    text = "abcdefghij" * 30
    chunks = fragment(text)
    shuffled = {2: chunks[2], 0: chunks[0], 1: chunks[1]}
    assert reassemble(shuffled, 3) == text


def test_missing_fragment_gives_none():
    chunks = fragment("x" * 250)
    assert reassemble({0: chunks[0], 2: chunks[2]}, 3) is None


def test_non_english_text():
    text = "मदद चाहिए " * 20        # Hindi takes 3 bytes per letter in UTF-8
    chunks = fragment(text)
    assert reassemble(dict(enumerate(chunks)), len(chunks)) == text


def test_too_long_message_raises():
    try:
        fragment("x" * 1700)          # 17 fragments, limit is 16
    except ValueError:
        return
    raise AssertionError("more than 16 fragments should raise ValueError")
