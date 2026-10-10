# Plan to 15 Oct (delete this file before you make the repo public)

Each day ends with all of that day's tests passing and one `git commit` + `git push`.
Stuck for more than 30 minutes on one function? Ask Claude for a hint, then the answer.

## Thu 8 / Fri 9 — Setup + the idea (~1.5 h)
- [ ] Watch Mobilefish 2, 12 and 17 (~24 min). Links are in the LoRa Learning Guide.
- [ ] Install Python 3.10+ and Git. Make a GitHub account if you don't have one.
- [ ] Unzip this folder, open a terminal inside it, then:
      ```
      pip install -r requirements.txt
      python -m pytest
      ```
      Everything fails with NotImplementedError. That's correct: you haven't written it yet.
- [ ] Make the repo:
      ```
      git init
      git add .
      git commit -m "Starter structure and tests"
      ```
      Create an empty repo called `void-link-lora` on github.com, then run the
      two `git remote add` / `git push` lines GitHub shows you.

## Sat 10 — packet.py (~2 h)
- [ ] `crc16`, then `build_packet`, then `parse_packet`.
- [ ] `python -m pytest tests/test_packet.py` → 9 passed
- [ ] `git commit -am "Packet format with CRC-16"` and `git push`

## Sun 11 — fragment.py + RadioLib reading (~2 h)
- [ ] `fragment`, then `reassemble`.
- [ ] `python -m pytest tests/test_fragment.py` → 9 passed
- [ ] Commit + push.
- [ ] Skim RadioLib's SX126x transmit/receive examples (link in the guide). Send Smruthi the
      SX1262 pin list: SCK, MOSI, MISO, NSS, RESET, BUSY, DIO1.

## Mon 12 — protocol.py (~3 h, hardest day)
- [ ] `Receiver.on_packet` → run the first 5 tests in test_protocol.py
- [ ] `Receiver.make_ack` → 7 passing
- [ ] `send_message` → `python -m pytest` → 30 passed
- [ ] Commit + push.

## Tue 13 — Results (~1.5 h)
- [ ] `python run_experiment.py`
- [ ] Paste the table into README.md. Write 2–3 sentences on what it shows.
- [ ] Try changing CORRUPT_RATE or the spreading factor and see what moves.
- [ ] Commit + push.

## Wed 14 — Write-up (free morning till 15:50)
- [ ] Fill "What I learned" in the README.
- [ ] MDP report section for your part: requirements → packet format → reliability design →
      simulation results → integration plan (what you need from Himanshu and Smruthi).
- [ ] 2–3 slides: text vs audio table, packet format, results table.
- [ ] Final commit. Delete PLAN.md. Pin the repo on your GitHub profile.

## Thu 15 — Review
Show the repo, run `python run_experiment.py` live, explain the table.
