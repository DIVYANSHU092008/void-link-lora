"""Reliable delivery: receiver (store, dedupe, ACK) and sender (send, wait, retry).
>>> DAY 3 (Mon 12 Oct) - the hardest part. Do the Receiver first, then send_message. <<<

Check yourself with:   python -m pytest tests/test_protocol.py
"""

from .fragment import MAX_FRAGMENTS, fragment, reassemble
from .packet import TYPE_ACK, TYPE_DATA, Packet, build_packet, parse_packet


class Receiver:
    """Node B: collects fragments, rebuilds messages, and answers with ACKs."""

    def __init__(self, node_id: int, check_crc: bool = True):
        self.node_id = node_id
        self.check_crc = check_crc
        self.partial = {}        # (src, msg_id) -> {"total": int, "pieces": {idx: bytes}}
        self.done = {}           # (src, msg_id) -> total, for messages already delivered
        self.inbox = []          # (src, msg_id, text) handed to text-to-speech
        self.rejected = 0        # packets thrown away as damaged

    def on_packet(self, raw: bytes) -> bool:
        """Handle one received packet. Return True if it was a valid DATA packet for us.

        TODO, in this order:
          1. p = parse_packet(raw, check_crc=self.check_crc)
             If p is None: add 1 to self.rejected and return False.
          2. If p.dst isn't self.node_id, or p.ptype isn't TYPE_DATA: return False.
          3. Sanity check: if frag_total is not between 1 and MAX_FRAGMENTS, or
             frag_idx >= frag_total: add 1 to self.rejected, return False.
          4. key = (p.src, p.msg_id)
             If key is already in self.done, this is a RESEND (our ACK got lost).
             Return True but do nothing else - never speak a message twice.
          5. Get or create self.partial[key] = {"total": p.frag_total, "pieces": {}}
             (dict.setdefault does this in one line).
             If its "total" differs from p.frag_total: rejected += 1, return False.
          6. Store the payload: buf["pieces"][p.frag_idx] = p.payload
          7. text = reassemble(...). If it's not None, the message is complete:
             append (p.src, p.msg_id, text) to self.inbox,
             set self.done[key] = the total, and delete self.partial[key].
          8. Return True.
        """
        p=parse_packet(raw,check_crc=self.check_crc)
        if p==None:
            self.rejected+=1
            return False
        if p.dst!=self.node_id or p.ptype!=TYPE_DATA:
            return False
        if not (1 <= p.frag_total <= MAX_FRAGMENTS and p.frag_idx < p.frag_total):
            self.rejected += 1
            return False
        key=(p.src,p.msg_id)
        if key in self.done:
            return True
        buf=self.partial.setdefault(key,{"total":p.frag_total,"pieces":{}})
        if buf["total"]!=p.frag_total:
            self.rejected+=1
            return False
        buf["pieces"][p.frag_idx]=p.payload
        text=reassemble(buf["pieces"],buf["total"])
        if text is not None:
            self.inbox.append((p.src,p.msg_id,text))
            self.done[key]=buf["total"]
            del self.partial[key]
        return True
        raise NotImplementedError

    def make_ack(self, src: int, msg_id: int) -> bytes:
        """Build an ACK packet whose 2-byte payload is a bitmask: bit i = fragment i arrived.

        Example: got fragments 0 and 2 of 3, missing 1  ->  mask = 0b101

        TODO:
          1. key = (src, msg_id)
          2. If key is in self.done: total = self.done[key], mask = all ones = (1 << total) - 1
             Otherwise: look up self.partial.get(key) (it may not exist -> total 0, no pieces)
             and set bit i for every fragment index i you have:  mask |= 1 << i
          3. Return build_packet(Packet(self.node_id, src, TYPE_ACK, msg_id, 0, total,
                                        mask.to_bytes(2, "big")))
             Note the ACK goes FROM us (node_id) TO the sender (src).
        """
        key=(src,msg_id)
        if key in self.done:
            total=self.done[key]
            mask = (1<<total)-1
        else:
            buf=self.partial.get(key,{"total":0,"pieces":{}})
            total=buf["total"]
            mask=0
            for i in buf["pieces"]:
                mask |= 1<<i
        payload=mask.to_bytes(2,"big")
        return build_packet(Packet(self.node_id, src, TYPE_ACK, msg_id, 0, total,payload)) 
               


def send_message(text: str, msg_id: int, forward, backward, receiver: Receiver,
                 src: int = 1, dst: int = 2, max_retries: int= 3, check_crc: bool = True) -> dict:
    """Node A: send `text` until a full ACK comes back, resending only missing fragments.

    `forward` (A->B) and `backward` (B->A) are channels: channel.transmit(raw)
    returns the bytes that arrived, or None if the packet was lost.

    Returns {"confirmed": True/False, "rounds": number of rounds used}.

    TODO:
      1. chunks = fragment(text); total = len(chunks)
      2. Build one DATA packet per chunk (frag_idx = i, frag_total = total).
      3. pending = set(range(total))          # fragments not yet confirmed
      4. for round_no in range(1, max_retries + 2):     # first try + 3 retries = 4 rounds
           a. heard = False
              For each i in sorted(pending):
                  arrived = forward.transmit(packets[i])
                  if arrived is not None and receiver.on_packet(arrived): heard = True
           b. If not heard: the receiver got nothing, so it sends no ACK. That's a
              timeout -> `continue` to the next round.
           c. reply = backward.transmit(receiver.make_ack(src, msg_id))
              If reply is None: the ACK was lost -> timeout -> continue.
           d. ack = parse_packet(reply, check_crc=check_crc)
              If ack is None, or it isn't TYPE_ACK, or ack.msg_id != msg_id -> continue.
           e. mask = int.from_bytes(ack.payload, "big")
              pending = every i in range(total) whose bit is NOT set in mask.
              Hint: (mask >> i) & 1 tells you if bit i is set.
           f. If pending is empty: return {"confirmed": True, "rounds": round_no}
      5. After the loop: return {"confirmed": False, "rounds": max_retries + 1}
    """
    chunks=fragment(text)
    total=len(chunks)
    packets=[]
    for i in range(total):
        packets.append(build_packet(Packet(src,dst,TYPE_DATA,msg_id,i,total,chunks[i])))
    pending=set(range(total))
    for round_no in range(1,max_retries+2):
        heard=False
        for i in sorted(pending):
            arrived=forward.transmit(packets[i])
            if arrived is not None and receiver.on_packet(arrived):
               heard=True
        if not heard:
         continue
        reply=backward.transmit(receiver.make_ack(src,msg_id))
        if reply is None:
         continue
        ack=parse_packet(reply,check_crc=check_crc)
        if ack is None or ack.ptype!=TYPE_ACK or ack.msg_id !=msg_id:
         continue
        mask=int.from_bytes(ack.payload,"big")
        pending=set()
        for i in range(total):
         if not (mask>>i) & 1:
               pending.add(i)
        if not pending:
         return {"confirmed":True,"rounds":round_no}
    
    return {"confirmed":False,"rounds":max_retries+1}



