"""Splitting a long message into fragments, and putting it back together.   >>> DAY 2 (Sun 11 Oct) <<<

Your job: fill in the two functions marked TODO.
Check yourself with:   python -m pytest tests/test_fragment.py
"""

from .packet import MAX_PAYLOAD

MAX_FRAGMENTS = 16             # the ACK bitmask is 16 bits wide


def fragment(text: str) -> list[bytes]:
    """Encode `text` as UTF-8 and split it into chunks of at most MAX_PAYLOAD bytes.

    Examples:
        fragment("help")     -> [b"help"]
        fragment("a" * 250)  -> three chunks of 100, 100 and 50 bytes
        fragment("")         -> [b""]          (one empty fragment, so "" can still be sent)

    TODO:
      1. data = text.encode("utf-8")
      2. If data is empty, return [b""].
      3. Slice data into pieces of MAX_PAYLOAD bytes.
         Hint: a list comprehension over range(0, len(data), MAX_PAYLOAD)
      4. If there are more than MAX_FRAGMENTS pieces, raise ValueError.
    """
    data=text.encode("utf-8")
    if len(data)==0:
        return [b""]
    chunks=[]
    for i in range(0,len(data),MAX_PAYLOAD):
        chunks.append(data[i:i+MAX_PAYLOAD])
    if len(chunks)>MAX_FRAGMENTS:
        raise ValueError("Message too long")
    return chunks

        
    raise NotImplementedError


def reassemble(pieces: dict[int, bytes], total: int):
    """Join fragments back into text.  `pieces` maps fragment index -> bytes.

    Returns None if any index from 0 to total-1 is missing.

    TODO:
      1. If any i in range(total) is not in pieces, return None.
      2. Join pieces[0], pieces[1], ... in order with b"".join(...).
      3. Decode with .decode("utf-8", errors="replace").

    Why join the BYTES first and decode after? A Hindi letter is 3 bytes in
    UTF-8, and a fragment boundary can land in the middle of one.
    """
    for i in range(total):
        if i not in pieces:
            return None
    data=b''.join(pieces[i] for i in range(total))
    return data.decode("utf-8", errors="replace") 
    raise NotImplementedError
