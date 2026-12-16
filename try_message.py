"""Send your own sentence through the fake LoRa radio and see what happens.

Usage:  py try_message.py
"""

import random

from voidlink.channel import Channel
from voidlink.fragment import fragment
from voidlink.protocol import Receiver, send_message

text = input("Type a message: ")
loss = float(input("Packet loss % (e.g. 20): ")) / 100
corrupt = float(input("Corruption % (e.g. 10): ")) / 100

pieces = fragment(text)
print(f"\nYour message is {len(text.encode('utf-8'))} bytes -> {len(pieces)} piece(s)")

for crc_on in (True, False):
    rng = random.Random()
    forward = Channel(loss, corrupt, rng=rng)
    backward = Channel(loss, corrupt, rng=rng)
    receiver = Receiver(node_id=2, check_crc=crc_on)

    result = send_message(text, 1, forward, backward, receiver, check_crc=crc_on)

    print(f"\n--- CRC {'ON' if crc_on else 'OFF'} ---")
    print(f"Packets sent      : {forward.packets_sent} data + {backward.packets_sent} ACK")
    print(f"Damaged & rejected: {receiver.rejected}")
    print(f"Sender confirmed  : {result['confirmed']} (after {result['rounds']} round(s))")
    if receiver.inbox:
        heard = receiver.inbox[0][2]
        verdict = "CORRECT" if heard == text else "WRONG - garbled!"
        print(f"Receiver spoke    : {heard!r}  [{verdict}]")
    else:
        print("Receiver spoke    : nothing (message never fully arrived)")
