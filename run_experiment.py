"""Run the V.O.I.D Link protocol through a lossy, noisy simulated radio and measure it.

Usage:  python run_experiment.py
Writes results.csv and prints a Markdown table you can paste into the README.
"""

import csv
import random

from voidlink.channel import Channel, time_on_air
from voidlink.protocol import Receiver, send_message

SENTENCES = [
    "Help, I am injured near the north gate.",
    "Two people moving east along the river, looks suspicious.",
    "All clear here, moving to checkpoint three now.",
    "Need water and a first aid kit at the old bridge, one person has a deep cut on the leg and cannot walk.",
    "Copy that.",
    "Storm coming from the west in about twenty minutes, everyone get back to camp before the rain starts, "
    "and keep the radios dry. Check in again when you reach the tents.",
]

LOSS_RATES = [0.0, 0.1, 0.2, 0.3]
CORRUPT_RATE = 0.10        # 10% of packets get one bit flipped
MESSAGES = 2000            # messages per setting
SEED = 42                  # same seed = same results every run


def run(loss: float, check_crc: bool) -> dict:
    rng = random.Random(SEED)
    forward = Channel(loss, CORRUPT_RATE, rng=rng)
    backward = Channel(loss, CORRUPT_RATE, rng=rng)
    correct = wrong = confirmed = 0
    for n in range(MESSAGES):
        text = SENTENCES[n % len(SENTENCES)]
        receiver = Receiver(node_id=2, check_crc=check_crc)
        result = send_message(text, n % 256, forward, backward, receiver, check_crc=check_crc)
        confirmed += result["confirmed"]
        spoken = [got for _, _, got in receiver.inbox]
        correct += text in spoken                          # the right sentence came out
        wrong += any(got != text for got in spoken)        # something garbled came out
    total_packets = forward.packets_sent + backward.packets_sent
    return {
        "loss_rate": loss,
        "crc": "on" if check_crc else "off",
        "delivered_correct_pct": round(100 * correct / MESSAGES, 1),
        "delivered_wrong_pct": round(100 * wrong / MESSAGES, 1),
        "sender_confirmed_pct": round(100 * confirmed / MESSAGES, 1),
        "packets_per_message": round(total_packets / MESSAGES, 2),
        "airtime_per_message_s": round((forward.airtime + backward.airtime) / MESSAGES, 2),
    }


def main():
    rows = [run(loss, crc) for crc in (True, False) for loss in LOSS_RATES]

    with open("results.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    print(f"{MESSAGES} messages per row, {int(CORRUPT_RATE * 100)}% of packets corrupted, SF9, 125 kHz\n")
    print("| Loss | CRC | Correct | Wrong text spoken | Sender confirmed | Packets/msg | Airtime/msg (s) |")
    print("| --- | --- | --- | --- | --- | --- | --- |")
    for r in rows:
        print(f"| {int(r['loss_rate'] * 100)}% | {r['crc']} | {r['delivered_correct_pct']}% "
              f"| {r['delivered_wrong_pct']}% | {r['sender_confirmed_pct']}% "
              f"| {r['packets_per_message']} | {r['airtime_per_message_s']} |")

    # Why text instead of audio: same sentence, both ways
    text_bytes = 8 + len(SENTENCES[0].encode()) + 2
    audio_bytes = 3 * 8000                      # 3 s of 8 kHz, 8-bit audio
    audio_packets = -(-audio_bytes // 255)      # ceiling division, 255 bytes max per LoRa packet
    print("\nText vs raw audio for one short sentence (SF9):")
    print(f"  text : 1 packet, {text_bytes} bytes, {time_on_air(text_bytes):.2f} s on air")
    print(f"  audio: {audio_packets} packets, {audio_bytes} bytes, "
          f"{audio_packets * time_on_air(255):.0f} s on air")


if __name__ == "__main__":
    main()
