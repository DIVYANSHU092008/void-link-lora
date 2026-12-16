# V.O.I.D Link: ESP32 LoRa code (Divyanshu)

Two Arduino sketches. Board: **ESP32 Dev Module** (classic 30-pin DevKit). Library: **RadioLib** (Library Manager).

## voidlink_port/voidlink_port.ino
The LoRa protocol from the Python simulation, ported to C++, with self-tests. No radio needed.

- CRC-16/CCITT-FALSE (`crc16`)
- Packet format: `build_packet`, `parse_packet` (8-byte header + 0-100 B payload + CRC, big-endian)
- `fragment`, `reassemble` (100-byte chunks, up to 16 per message)
- Receiver: `receiver_init`, `on_packet` (CRC check, duplicate check, reassembly, inbox), `make_ack` (16-bit bitmask)

Upload, open Serial Monitor at 115200, press EN: all lines should say PASS. Packet and ACK bytes are checked against the Python output byte for byte.

Receiver limits: 4 messages rebuilt at once, last 32 finished messages remembered, inbox of 16. When the inbox is full the receiver stops answering, so the sender reports "not delivered".

## radio_setup/radio_setup.ino
Starts the SX1276 and applies the protocol's radio settings: 866 MHz, SF9, BW 125 kHz, CR 4/5, preamble 8, 2 dBm. Does not transmit.

**Important:** the installed RadioLib version takes frequency and bandwidth in **Hz** (`setFrequency(866000000.0)`, `setBandwidth(125000.0)`). It also starts with `radio.begin({})` and then the setters.

## Pins

| Signal | Node A (LILYGO shield, tested) | Node B (RFM95W, Haripriya's map, untested) |
| --- | --- | --- |
| SCK | 19 | 18 |
| MISO | 18 | 19 |
| MOSI | 23 | 23 |
| NSS | 5 | 5 |
| RST | not connected | 14 |
| DIO0 | being located | 26 |

Switch boards with `#define NODE_A` at the top of radio_setup.ino.

## Not done yet
- DIO0 pad on the LILYGO shield
- Sender with real ACK timeouts and retries (needs node B)
- UART frames to the laptop / RK3576, ALERT, encryption (designed: see the spec v2 PDF)

Never connect the shield's VIN_5V pad, and never transmit without the antenna.
