// V.O.I.D Link: packet.py + fragment.py + receiver from protocol.py, in C++ (ESP32 / Arduino)

const uint8_t VERSION   = 1;
const uint8_t TYPE_DATA = 0;
const uint8_t TYPE_ACK  = 1;

const size_t HEADER_SIZE = 8;
const size_t CRC_SIZE    = 2;
const size_t MAX_PAYLOAD = 100;
const size_t MAX_PACKET  = HEADER_SIZE + MAX_PAYLOAD + CRC_SIZE;   // 110

// Same fields as the Python dataclass. C++ arrays have a fixed size,
// so the payload lives in a 100-byte array plus a length.
struct Packet {
  uint8_t src;
  uint8_t dst;
  uint8_t ptype;
  uint8_t msg_id;
  uint8_t frag_idx;
  uint8_t frag_total;
  uint8_t payload[MAX_PAYLOAD];
  uint8_t payload_len;
};

// All types are declared up here, before any function, because Arduino IDE
// auto-generates function declarations just above the first function.

const int    MAX_FRAGMENTS = 16;                          // the ACK bitmask is 16 bits wide
const size_t MAX_MESSAGE   = MAX_FRAGMENTS * MAX_PAYLOAD;  // 1600 bytes

// One fragment = where it starts in the text + how long it is.
// (No copying: it just points into the original text.)
struct Chunk {
  const uint8_t *data;
  uint8_t len;
};

// Python kept a dict {frag_idx: bytes}. C++ keeps a fixed table, plus a
// 16-bit "have" mask: bit i = fragment i has arrived.
// (That mask is exactly what make_ack sends back later.)
struct PartialMsg {
  uint8_t  total;
  uint16_t have_mask;
  uint8_t  len[MAX_FRAGMENTS];
  uint8_t  data[MAX_FRAGMENTS][MAX_PAYLOAD];
};

// ---- receiver types (protocol.py) ----
// Python used dicts that grow forever. The ESP32 has fixed memory,
// so each dict becomes a small fixed-size table.
const int MAX_PARTIAL = 4;    // messages being rebuilt at the same time
const int MAX_DONE    = 32;   // finished messages remembered, to catch resends
const int INBOX_SIZE  = 16;   // finished messages waiting for the RK3576 / TTS

// one entry of self.partial: (src, msg_id) -> pile of fragments
struct Slot {
  bool used;
  uint8_t src;
  uint8_t msg_id;
  PartialMsg msg;
};

// one entry of self.done: (src, msg_id) -> total
struct DoneEntry {
  bool used;
  uint8_t src;
  uint8_t msg_id;
  uint8_t total;
};

// one entry of self.inbox: (src, msg_id, text)
struct InboxMsg {
  uint8_t src;
  uint8_t msg_id;
  uint16_t len;
  uint8_t text[MAX_MESSAGE + 1];
};

// Python: class Receiver
struct Receiver {
  uint8_t node_id;
  bool check_crc;
  Slot partial[MAX_PARTIAL];
  DoneEntry done[MAX_DONE];
  int done_next;              // next done[] entry to overwrite (oldest first)
  InboxMsg inbox[INBOX_SIZE];
  int inbox_count;
  int rejected;
};

// CRC-16/CCITT-FALSE, same as binascii.crc_hqx(data, 0xFFFF)
uint16_t crc16(const uint8_t *data, size_t len) {
  uint16_t crc = 0xFFFF;
  for (size_t i = 0; i < len; i++) {
    crc ^= (uint16_t)data[i] << 8;
    for (int b = 0; b < 8; b++)
      crc = (crc & 0x8000) ? (crc << 1) ^ 0x1021 : crc << 1;
  }
  return crc;
}

// Python: build_packet(p) -> bytes
// C++: writes the bytes into `out` (at least MAX_PACKET long) and returns
// how many bytes it wrote. Returns 0 if the payload is too long
// (Python raised ValueError instead).
size_t build_packet(const Packet &p, uint8_t *out) {
  if (p.payload_len > MAX_PAYLOAD) return 0;

  // header: same order as struct.pack(">8B", ...)
  out[0] = VERSION;
  out[1] = p.src;
  out[2] = p.dst;
  out[3] = p.ptype;
  out[4] = p.msg_id;
  out[5] = p.frag_idx;
  out[6] = p.frag_total;
  out[7] = p.payload_len;

  // body = header + payload
  memcpy(out + HEADER_SIZE, p.payload, p.payload_len);
  size_t body_len = HEADER_SIZE + p.payload_len;

  // CRC over the body, big-endian, like struct.pack(">H", crc16(body))
  uint16_t c = crc16(out, body_len);
  out[body_len]     = c >> 8;      // high byte first
  out[body_len + 1] = c & 0xFF;    // then low byte

  return body_len + CRC_SIZE;
}

// Python: parse_packet(raw, check_crc) -> Packet or None
// C++: fills `p` and returns true, or returns false (= None, packet damaged)
bool parse_packet(const uint8_t *raw, size_t len, Packet &p, bool check_crc) {
  if (len < HEADER_SIZE + CRC_SIZE) return false;          // too short

  size_t body_len = len - CRC_SIZE;                         // body = raw[:-2]
  if (check_crc) {
    uint16_t got = ((uint16_t)raw[body_len] << 8) | raw[body_len + 1];
    if (got != crc16(raw, body_len)) return false;          // the whole point of the CRC
  }

  size_t payload_len = body_len - HEADER_SIZE;
  if (raw[0] != VERSION) return false;
  if (raw[7] != payload_len) return false;
  if (payload_len > MAX_PAYLOAD) return false;              // extra C++ safety: array is only 100 bytes

  p.src         = raw[1];
  p.dst         = raw[2];
  p.ptype       = raw[3];
  p.msg_id      = raw[4];
  p.frag_idx    = raw[5];
  p.frag_total  = raw[6];
  p.payload_len = payload_len;
  memcpy(p.payload, raw + HEADER_SIZE, payload_len);
  return true;
}

// ================= fragment.py =================

// Python: fragment(text) -> list of chunks
// C++: fills `chunks` and returns how many there are,
//      or -1 if the text needs more than 16 fragments (Python: ValueError).
int fragment(const uint8_t *text, size_t text_len, Chunk chunks[]) {
  if (text_len == 0) {                       // "" still sends one empty fragment
    chunks[0].data = text;
    chunks[0].len  = 0;
    return 1;
  }
  int n = 0;
  for (size_t start = 0; start < text_len; start += MAX_PAYLOAD) {   // range(0, len(data), 100)
    if (n == MAX_FRAGMENTS) return -1;                               // too long
    size_t len = text_len - start;
    if (len > MAX_PAYLOAD) len = MAX_PAYLOAD;                        // last chunk can be shorter
    chunks[n].data = text + start;
    chunks[n].len  = len;
    n++;
  }
  return n;
}

// Store one received fragment (this is the buf["pieces"][idx] = payload line)
void store_fragment(PartialMsg &m, const Packet &p) {
  m.len[p.frag_idx] = p.payload_len;
  memcpy(m.data[p.frag_idx], p.payload, p.payload_len);
  m.have_mask |= (1 << p.frag_idx);
}

// Python: reassemble(pieces, total) -> text or None
// C++: writes the joined bytes into `out` (MAX_MESSAGE + 1 long),
//      returns the length, or -1 if any fragment is missing (= None).
int reassemble(const PartialMsg &m, uint8_t *out) {
  for (int i = 0; i < m.total; i++)
    if (!((m.have_mask >> i) & 1)) return -1;          // fragment i missing
  size_t pos = 0;
  for (int i = 0; i < m.total; i++) {                  // b"".join(pieces[0], pieces[1], ...)
    memcpy(out + pos, m.data[i], m.len[i]);
    pos += m.len[i];
  }
  out[pos] = 0;                                        // end marker so it prints as text
  return pos;
}
// No .decode() needed: the bytes are already UTF-8, and they are joined
// BEFORE anyone reads them as text, so a Hindi letter split across two
// fragments still comes out whole.

// ================= protocol.py: the receiver =================

// Python: Receiver(node_id, check_crc)
void receiver_init(Receiver &r, uint8_t node_id, bool check_crc) {
  memset(&r, 0, sizeof(r));
  r.node_id = node_id;
  r.check_crc = check_crc;
}

// Python: key in self.done  ->  index, or -1 if not there
int find_done(Receiver &r, uint8_t src, uint8_t msg_id) {
  for (int i = 0; i < MAX_DONE; i++)
    if (r.done[i].used && r.done[i].src == src && r.done[i].msg_id == msg_id) return i;
  return -1;
}

// Python: self.partial.get(key)  ->  the slot, or nullptr (= None)
Slot *find_partial(Receiver &r, uint8_t src, uint8_t msg_id) {
  for (int i = 0; i < MAX_PARTIAL; i++)
    if (r.partial[i].used && r.partial[i].src == src && r.partial[i].msg_id == msg_id) return &r.partial[i];
  return nullptr;
}

// Python: self.partial.setdefault(key, {"total": total, "pieces": {}})
// Returns nullptr if all slots are busy with other messages.
Slot *get_or_create_partial(Receiver &r, uint8_t src, uint8_t msg_id, uint8_t total) {
  Slot *s = find_partial(r, src, msg_id);
  if (s) return s;
  for (int i = 0; i < MAX_PARTIAL; i++) {
    if (!r.partial[i].used) {
      s = &r.partial[i];
      memset(s, 0, sizeof(Slot));
      s->used = true;
      s->src = src;
      s->msg_id = msg_id;
      s->msg.total = total;
      return s;
    }
  }
  return nullptr;
}

// Python: self.done[key] = total  (oldest entry is overwritten when full)
void remember_done(Receiver &r, uint8_t src, uint8_t msg_id, uint8_t total) {
  DoneEntry &d = r.done[r.done_next];
  d.used = true;
  d.src = src;
  d.msg_id = msg_id;
  d.total = total;
  r.done_next = (r.done_next + 1) % MAX_DONE;
}

// Python: Receiver.on_packet(raw) -> True if it was a valid DATA packet for us
bool on_packet(Receiver &r, const uint8_t *raw, size_t len) {
  // 1. parse; damaged -> count it and throw it away
  Packet p;
  if (!parse_packet(raw, len, p, r.check_crc)) {
    r.rejected++;
    return false;
  }
  // 2. not for us, or not a DATA packet -> ignore
  if (p.dst != r.node_id || p.ptype != TYPE_DATA) return false;

  // 3. sanity check on the fragment numbers
  if (p.frag_total < 1 || p.frag_total > MAX_FRAGMENTS || p.frag_idx >= p.frag_total) {
    r.rejected++;
    return false;
  }

  // 4. already delivered -> this is a resend because our ACK got lost.
  //    Say yes (so an ACK goes back) but never speak it twice.
  if (find_done(r, p.src, p.msg_id) >= 0) return true;

  // (new in C++) inbox full -> act deaf, so no ACK goes back and the
  // sender reports "not delivered" instead of the message vanishing
  if (r.inbox_count == INBOX_SIZE) return false;

  // 5. setdefault: get this message's pile, or start a new one
  Slot *s = get_or_create_partial(r, p.src, p.msg_id, p.frag_total);
  if (!s) return false;                       // too many half-finished messages
  if (s->msg.total != p.frag_total) {         // fragments disagree on the total
    r.rejected++;
    return false;
  }

  // 6. store the payload in the pile
  store_fragment(s->msg, p);

  // 7. complete? -> inbox, remember as done, free the slot
  InboxMsg &m = r.inbox[r.inbox_count];
  int text_len = reassemble(s->msg, m.text);
  if (text_len >= 0) {
    m.src = p.src;
    m.msg_id = p.msg_id;
    m.len = text_len;
    r.inbox_count++;
    remember_done(r, p.src, p.msg_id, s->msg.total);
    s->used = false;                          // del self.partial[key]
  }
  // 8.
  return true;
}

// Python: Receiver.make_ack(src, msg_id) -> bytes
// C++: writes the ACK packet into `out` and returns its length
size_t make_ack(Receiver &r, uint8_t src, uint8_t msg_id, uint8_t *out) {
  uint8_t total = 0;
  uint16_t mask = 0;

  int d = find_done(r, src, msg_id);
  if (d >= 0) {                              // finished: all ones
    total = r.done[d].total;
    mask = (1UL << total) - 1;
  } else {
    Slot *s = find_partial(r, src, msg_id);
    if (s) {                                 // half-finished: the "have" bits
      total = s->msg.total;
      mask = s->msg.have_mask;               // Python built this with a loop of mask |= 1 << i
    }
  }

  Packet a = {};
  a.src = r.node_id;                         // FROM us
  a.dst = src;                               // TO the sender
  a.ptype = TYPE_ACK;
  a.msg_id = msg_id;
  a.frag_idx = 0;
  a.frag_total = total;
  a.payload_len = 2;
  a.payload[0] = mask >> 8;                  // mask.to_bytes(2, "big")
  a.payload[1] = mask & 0xFF;
  return build_packet(a, out);
}

// ================= tests =================
void printHex(const uint8_t *b, size_t n) {
  for (size_t i = 0; i < n; i++) Serial.printf("%02X ", b[i]);
  Serial.println();
}

void check(const char *name, bool ok) {
  Serial.printf("%s %s\n", ok ? "PASS" : "FAIL", name);
}

PartialMsg rx;                     // global: 1.6 KB, too big to keep inside setup()
uint8_t text_out[MAX_MESSAGE + 1];

// sends `text` through fragment -> build_packet -> parse_packet -> reassemble,
// delivering the fragments in the order given by `order`
bool round_trip(const char *text, const int order[], bool show) {
  size_t text_len = strlen(text);
  Chunk chunks[MAX_FRAGMENTS];
  int total = fragment((const uint8_t *)text, text_len, chunks);
  if (total < 0) return false;

  memset(&rx, 0, sizeof(rx));
  rx.total = total;

  for (int k = 0; k < total; k++) {
    int i = order ? order[k] : k;
    if (i >= total) return false;           // order list doesn't fit this message
    Packet p = {};
    p.src = 1; p.dst = 2; p.ptype = TYPE_DATA; p.msg_id = 9;
    p.frag_idx = i; p.frag_total = total;
    p.payload_len = chunks[i].len;
    memcpy(p.payload, chunks[i].data, chunks[i].len);

    uint8_t raw[MAX_PACKET];
    size_t n = build_packet(p, raw);          // "over the air"
    Packet q;
    if (!parse_packet(raw, n, q, true)) return false;
    store_fragment(rx, q);

    int got = reassemble(rx, text_out);
    if (show) {
      if (got < 0) Serial.printf("  got fragment %d of %d -> still waiting\n", i, total);
      else         Serial.printf("  got fragment %d of %d -> complete!\n", i, total);
    }
  }
  int len = reassemble(rx, text_out);
  return len == (int)text_len && memcmp(text_out, text, text_len) == 0;
}

// builds one DATA packet into `out`, returns its length
size_t data_packet(uint8_t src, uint8_t dst, uint8_t msg_id, uint8_t idx, uint8_t total,
                   const char *text, uint8_t *out) {
  Packet p = {};
  p.src = src; p.dst = dst; p.ptype = TYPE_DATA; p.msg_id = msg_id;
  p.frag_idx = idx; p.frag_total = total;
  p.payload_len = strlen(text);
  memcpy(p.payload, text, p.payload_len);
  return build_packet(p, out);
}

Receiver node2;                    // global: about 32 KB, too big for setup()

void receiver_test() {
  uint8_t raw[MAX_PACKET], ack[MAX_PACKET];
  size_t n, k;

  receiver_init(node2, 2, true);

  // one-fragment message
  n = data_packet(1, 2, 7, 0, 1, "help", raw);
  check("valid packet accepted", on_packet(node2, raw, n));
  check("message goes to inbox", node2.inbox_count == 1 && strcmp((char *)node2.inbox[0].text, "help") == 0);
  k = make_ack(node2, 1, 7, ack);
  const uint8_t py_ack1[] = {0x01,0x02,0x01,0x01,0x07,0x00,0x01,0x02,0x00,0x01,0x77,0x1D};
  check("ACK matches Python byte for byte", k == 12 && memcmp(ack, py_ack1, 12) == 0);

  // the same packet again = resend after a lost ACK
  check("resend still answered", on_packet(node2, raw, n));
  check("resend NOT spoken twice", node2.inbox_count == 1);

  // damaged packet
  n = data_packet(1, 2, 8, 0, 1, "fire", raw);
  raw[9] ^= 0x01;
  check("damaged packet rejected", !on_packet(node2, raw, n) && node2.rejected == 1);
  check("damaged packet not in inbox", node2.inbox_count == 1);

  // packet for someone else
  n = data_packet(1, 3, 8, 0, 1, "fire", raw);
  check("packet for node 3 ignored", !on_packet(node2, raw, n) && node2.inbox_count == 1);

  // impossible fragment number
  n = data_packet(1, 2, 8, 5, 3, "x", raw);
  check("fragment 5 of 3 rejected", !on_packet(node2, raw, n) && node2.rejected == 2);

  // 3-fragment message, fragment 1 lost on the first try
  n = data_packet(1, 2, 9, 0, 3, "Need water ", raw);  on_packet(node2, raw, n);
  n = data_packet(1, 2, 9, 2, 3, "block C", raw);      on_packet(node2, raw, n);
  k = make_ack(node2, 1, 9, ack);
  const uint8_t py_ack2[] = {0x01,0x02,0x01,0x01,0x09,0x00,0x03,0x02,0x00,0x05,0x5A,0x52};
  check("ACK says 0b101: have 0 and 2, missing 1", k == 12 && memcmp(ack, py_ack2, 12) == 0);
  check("not delivered yet", node2.inbox_count == 1);

  n = data_packet(1, 2, 9, 1, 3, "at ", raw);          on_packet(node2, raw, n);
  check("resent fragment 1 completes it", node2.inbox_count == 2 &&
        strcmp((char *)node2.inbox[1].text, "Need water at block C") == 0);
  k = make_ack(node2, 1, 9, ack);
  check("ACK now says 0b111", ack[8] == 0x00 && ack[9] == 0x07);

  // ACK for a message we never saw
  k = make_ack(node2, 1, 42, ack);
  check("unknown message -> empty ACK", ack[6] == 0 && ack[8] == 0 && ack[9] == 0);

  Serial.println("Inbox (what would go to text-to-speech):");
  for (int i = 0; i < node2.inbox_count; i++)
    Serial.printf("  from node %u, msg %u: %s\n", node2.inbox[i].src, node2.inbox[i].msg_id,
                  (char *)node2.inbox[i].text);
}

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("\n=== packet.py ===");

  check("CRC of 123456789 = 0x29B1", crc16((const uint8_t *)"123456789", 9) == 0x29B1);

  Packet p = {};
  p.src = 1; p.dst = 2; p.ptype = TYPE_DATA; p.msg_id = 7;
  p.frag_idx = 0; p.frag_total = 1;
  p.payload_len = 4;
  memcpy(p.payload, "help", 4);
  uint8_t raw[MAX_PACKET];
  size_t n = build_packet(p, raw);
  const uint8_t python[] = {0x01,0x01,0x02,0x00,0x07,0x00,0x01,0x04,0x68,0x65,0x6C,0x70,0x16,0xAB};
  check("build_packet matches Python byte for byte", n == 14 && memcmp(raw, python, 14) == 0);
  Packet q;
  check("parse_packet reads it back", parse_packet(raw, n, q, true) && q.msg_id == 7);
  raw[9] ^= 0x01;
  check("damaged packet rejected", !parse_packet(raw, n, q, true));

  Serial.println("\n=== fragment.py ===");
  Chunk c[MAX_FRAGMENTS];
  int k;

  k = fragment((const uint8_t *)"help", 4, c);
  check("\"help\" -> 1 fragment of 4 bytes", k == 1 && c[0].len == 4);

  static char a250[251];
  memset(a250, 'a', 250); a250[250] = 0;
  k = fragment((const uint8_t *)a250, 250, c);
  check("250 bytes -> 100 + 100 + 50", k == 3 && c[0].len == 100 && c[1].len == 100 && c[2].len == 50);

  k = fragment((const uint8_t *)"", 0, c);
  check("\"\" -> 1 empty fragment", k == 1 && c[0].len == 0);

  static char big[1602];
  memset(big, 'x', 1601); big[1601] = 0;
  check("1600 bytes -> 16 fragments (the max)", fragment((const uint8_t *)big, 1600, c) == 16);
  check("1601 bytes -> too long (-1)", fragment((const uint8_t *)big, 1601, c) == -1);

  Serial.println("\n=== full trip: fragment -> packets -> out of order -> reassemble ===");
  const char *msg =
    "Team B at the north gate. Two people injured, one cannot walk. We need a stretcher, "
    "drinking water and a first aid kit. The road from the east side is blocked by fallen trees, "
    "so come in from the south.";
  Serial.printf("Message is %u bytes\n", (unsigned)strlen(msg));
  const int order[] = {2, 0, 1};             // 3 fragments, arriving out of order on purpose
  check("long message comes back exactly", round_trip(msg, order, true));
  Serial.printf("  Rebuilt: %s\n", (const char *)text_out);

  Serial.println("\n=== Hindi split in the middle of a letter ===");
  static char hindi[200];
  memset(hindi, 'a', 99);                     // 99 bytes, so byte 100 is the middle of the first Hindi letter
  strcpy(hindi + 99, "\xE0\xA4\xAE\xE0\xA4\xA6\xE0\xA4\xA6 \xE0\xA4\x9A\xE0\xA4\xBE\xE0\xA4\xB9\xE0\xA4\xBF\xE0\xA4\x8F");   // "मदद चाहिए" (help needed)
  check("UTF-8 letter split across fragments survives", round_trip(hindi, nullptr, false));
  Serial.printf("  Rebuilt ending: %s\n", (const char *)text_out + 99);
  Serial.println("\n=== receiver: on_packet + make_ack ===");
  receiver_test();
}

void loop() {}
