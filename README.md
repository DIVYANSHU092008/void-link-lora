# V.O.I.D Link — reliable text messaging over LoRa

A simulation of the radio layer of **V.O.I.D Link** (Voice-Operated Off-Grid Intelligent Device), a handheld walkie-talkie that works with no internet or phone network. Instead of sending voice audio, it turns speech into text, sends the text over long-range LoRa radio, and speaks it out on the other device.

This repository is the part that gets the text across reliably: the packet format, fragmentation, error detection (CRC-16) and acknowledgement/retry protocol, tested through a simulated radio that loses and corrupts packets.

> Part of a first-year multidisciplinary project at VIT Chennai. My part: the LoRa communication layer.

## Why send text instead of audio?

LoRa reaches kilometres but carries very little data per second. At spreading factor 9:

| Sending one short sentence as | Size | Packets | Time on air |
| --- | --- | --- | --- |
| Text | 49 bytes | 1 | ~0.33 s |
| Raw audio (3 s, 8 kHz, 8-bit) | 24,000 bytes | 95 | ~119 s |

## Packet format

```
| version | src | dst | type | msg_id | frag_idx | frag_total | payload_len | payload  | crc16 |
|    1    |  1  |  1  |  1   |   1    |    1     |     1      |      1      | 0–100 B  |   2   |
```

- **Fragmentation**: messages longer than 100 bytes are split into up to 16 fragments.
- **CRC-16 (CCITT)**: over header + payload; a damaged packet is discarded, never spoken.
- **ACK with bitmask**: the receiver replies with one ACK whose 16 bits say which fragments arrived.
- **Selective retry**: the sender resends only the missing fragments, up to 3 times.
- **Duplicate detection**: a resent message (after a lost ACK) is never spoken twice.

## Results

<!-- TODO: run `python run_experiment.py` and paste its table here -->

<!-- TODO: 2-3 sentences on what the numbers show. For example: what happens to
     "wrong text spoken" when the CRC is turned off? Why is "sender confirmed"
     lower than "correct" at high loss? (Hint: which packet gets lost?) -->

## Run it

```bash
pip install -r requirements.txt
python -m pytest            # all tests
python run_experiment.py    # results table + results.csv
```

## Project structure

```
voidlink/packet.py     packet format, build/parse, CRC-16
voidlink/fragment.py   split long text into fragments and rebuild it
voidlink/protocol.py   receiver (dedupe, ACK bitmask) and sender (retry logic)
voidlink/channel.py    simulated LoRa link: packet loss, bit flips, time on air
run_experiment.py      runs thousands of messages and measures the protocol
tests/                 pytest tests for each part
```

## What I learned

<!-- TODO: 3-5 bullets in your own words. Interviewers read this part. -->

## Next steps

- Run the same protocol on real hardware: ESP32-S3 + SX1262 with RadioLib, at 865–867 MHz (India's licence-free band)
- Measure real range, RSSI and SNR
