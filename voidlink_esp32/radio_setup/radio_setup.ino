// V.O.I.D Link: SX1276 radio setup at the protocol's settings.
// Tested on node A (ESP32 DevKit + LILYGO 868 MHz shield): prints "Radio ready".
// Does not transmit.

#include <SPI.h>
#include <RadioLib.h>

// ---- pick the board this sketch runs on ----
#define NODE_A   // LILYGO shield (Divyanshu). Comment this out for node B (RFM95W).

#ifdef NODE_A
// Node A: pins as wired, confirmed by the SPI scan
const int SCK_P = 19, MISO_P = 18, MOSI_P = 23, NSS_P = 5;
const int DIO0_P = 26;                 // DIO0 pad on the shield not located yet
const int RST_P  = RADIOLIB_NC;        // reset not connected
#else
// Node B: RFM95W on a DevKit, Haripriya's VSPI map (not tested yet)
const int SCK_P = 18, MISO_P = 19, MOSI_P = 23, NSS_P = 5;
const int DIO0_P = 26;
const int RST_P  = 14;
#endif

SX1276 radio = new Module(NSS_P, DIO0_P, RST_P, RADIOLIB_NC, SPI);

// The installed RadioLib version takes frequency and bandwidth in Hz.
// (Passing 866.0 / 125.0 returns -12 / -8.)
const double FREQ_HZ = 866000000.0;   // 866 MHz, India 865-867 MHz band
const double BW_HZ   = 125000.0;      // 125 kHz

void setup() {
  Serial.begin(115200);
  delay(1000);
  SPI.begin(SCK_P, MISO_P, MOSI_P, NSS_P);   // our pins, not the default ones

  int s0 = radio.begin({});               // defaults first
  int s1 = radio.setFrequency(FREQ_HZ);
  int s2 = radio.setBandwidth(BW_HZ);
  int s3 = radio.setSpreadingFactor(9);
  int s4 = radio.setCodingRate(5);        // 4/5
  int s5 = radio.setOutputPower(2);       // 2 dBm for bench tests
  int s6 = radio.setPreambleLength(8);

  if (s0 == 0 && s1 == 0 && s2 == 0 && s3 == 0 && s4 == 0 && s5 == 0 && s6 == 0)
    Serial.println("Radio ready: 866 MHz, SF9, BW 125 kHz, CR 4/5, 2 dBm");
  else
    Serial.printf("Setup error: %d %d %d %d %d %d %d\n", s0, s1, s2, s3, s4, s5, s6);
}

void loop() {}
