/*
  MAX9814 mic test for ESP32 (mic OUT -> GPIO 34)

  Prints, 5 times a second:  min  max  avg  peak-to-peak
  Open Serial Monitor (115200) or Tools > Serial Plotter.

  What you should see:
    quiet room : avg ~1500 (the mic's 1.25 V bias), p2p small (< ~50)
    talk/pluck : p2p jumps to several hundred or more
    avg ~0     : OUT not connected / mic not powered / wrong pin
    avg ~4095  : OUT shorted to 3.3V or wrong pin
*/

const int MIC_PIN = 34;

void setup() {
  Serial.begin(115200);
  analogReadResolution(12);
  analogSetPinAttenuation(MIC_PIN, ADC_11db);
}

void loop() {
  int mn = 4095, mx = 0;
  long sum = 0;
  const int n = 1600;               // ~200 ms at ~8 kHz
  for (int i = 0; i < n; i++) {
    int v = analogRead(MIC_PIN);
    if (v < mn) mn = v;
    if (v > mx) mx = v;
    sum += v;
    delayMicroseconds(100);
  }
  Serial.printf("min:%d max:%d avg:%ld p2p:%d\n", mn, mx, sum / n, mx - mn);
}
