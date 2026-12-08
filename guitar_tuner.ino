/*
  ESP32 Guitar Tuner  -  mic + 0.96" I2C OLED (SSD1306) + 2 buttons + L298N + N20 gear motor

  Wiring (see connections.png on the Desktop):
    MAX9814 OUT -> GPIO 34      OLED SDA -> GPIO 21, SCL -> GPIO 22
    Button 1    -> GPIO 32      Button 2 -> GPIO 33   (other leg to GND)
    L298N ENA/IN1/IN2 -> GPIO 25/26/27

  Buttons:
    Button 1  short press : change mode  AUTO -> E2 -> A2 -> D3 -> G3 -> B3 -> E4 -> AUTO
              hold 2 s    : power off (deep sleep). Press Button 1 again to turn on.
    Button 2  short press : auto-tune ON/OFF. Pluck the string; the motor turns the peg
                            until it is in tune, then stops. Keep plucking if it fades.

  Auto-tune:
    - Locks onto the first string it hears (or the string chosen with Button 1).
    - Learns how far each motor pulse moves the pitch and sizes the next pulse.
    - Always finishes by tightening (sharp -> goes a bit below, then comes up).
    - If the motor turns the wrong way it notices, reverses, and remembers it.
    - Stops if the peg doesn't move (check the socket) or after 60 s.

  Serial Monitor 115200 baud: tuning lines (also read by tuner_viewer.py) and events.
  Motor test from the Serial Monitor:  t = tighten pulse,  l = loosen pulse,
                                       r = reverse motor direction (saved)
*/

#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <math.h>
#include <Preferences.h>
#include "driver/rtc_io.h"

// ---------------- Pins ----------------
const int MIC_PIN  = 34;
const int BTN1_PIN = 32;          // mode / power
const int BTN2_PIN = 33;          // auto-tune
const int MOTOR_EN = 25;          // L298N ENA (PWM)
const int MOTOR_IN1 = 26;
const int MOTOR_IN2 = 27;

// ---------------- Tuning settings ----------------
const int   SAMPLE_RATE   = 8000;
const int   N             = 1024;
const float MIN_FREQ      = 70.0;
const float MAX_FREQ      = 380.0;
const float SILENCE_RMS   = 25.0;   // lower if plucks are ignored, raise if noise triggers it
const float IN_TUNE_CENTS = 5.0;
const float CLARITY_MIN   = 0.80;

// ---------------- Motor settings (auto-tune) ----------------
const int   MOTOR_PWM      = 255;   // 0..255 (full power: L298N already drops ~2 V)
const int   PULSE_MIN_MS   = 25;    // shortest motor pulse
const int   PULSE_MAX_MS   = 600;   // longest motor pulse
const int   SETTLE_MS      = 120;   // wait after a pulse before measuring
const float START_GAIN     = 0.3;   // first guess: cents of pitch change per ms of motor
const float SHARP_UNDERSHOOT = 15;  // when sharp, loosen to this many cents below, then tighten
const unsigned long AUTOTUNE_TIMEOUT_MS = 60000;

struct GuitarString { const char* name; const char* shortName; float freq; };
const GuitarString STRINGS[6] = {
  {"6th  E2 (low E)",  "E2", 82.41},
  {"5th  A2",          "A2", 110.00},
  {"4th  D3",          "D3", 146.83},
  {"3rd  G3",          "G3", 196.00},
  {"2nd  B3",          "B3", 246.94},
  {"1st  E4 (high E)", "E4", 329.63},
};

// ---------------- State ----------------
int   mode = -1;                    // -1 = AUTO, 0..5 = fixed string
bool  autoTune = false;
int   inTuneCount = 0;
float smoothFreq = 0;
int   lastString = -1;
unsigned long lastHeard = 0;

// auto-tune state
Preferences prefs;
bool  tightenIsIn1 = true;          // motor direction, learned and saved
int   lockedString = -1;
float gainCpm = START_GAIN;         // cents per ms of motor
bool  pulsePending = false;         // a pulse was made; next reading checks its effect
bool  lastPulseTighten = true;
int   lastPulseMs = 0;
float centsBefore = 0;
int   noMoveCount = 0, wrongDirCount = 0;
unsigned long autoStart = 0;

float samples[N];
const int MIN_LAG = SAMPLE_RATE / MAX_FREQ;
const int MAX_LAG = SAMPLE_RATE / MIN_FREQ + 2;
float nsdf[MAX_LAG + 1];

// =====================================================================
// OLED display (SSD1306 128x64, I2C 0x3C)
// =====================================================================
const int OLED_W = 128, OLED_H = 64;
Adafruit_SSD1306* oled = nullptr;

void centerText(const char* t, int y, int size) {
  oled->setTextSize(size);
  int w = strlen(t) * 6 * size;
  oled->setCursor(max(0, (OLED_W - w) / 2), y);
  oled->print(t);
}

// Big text line + small text line
void showMessage(const char* big, const char* small) {
  if (!oled) return;
  oled->clearDisplay();
  centerText(big, 14, 2);
  centerText(small, 42, 1);
  oled->display();
}

void showIdle() {
  if (!oled) return;
  char top[22];
  snprintf(top, sizeof(top), "Mode: %s%s", mode < 0 ? "AUTO" : STRINGS[mode].shortName,
           autoTune ? "  MOTOR" : "");
  oled->clearDisplay();
  centerText(top, 0, 1);
  centerText("Pluck a", 20, 2);
  centerText("string", 40, 2);
  oled->display();
}

//  top:    "AUTO            110.0 Hz"
//  middle: big note "A2"        "+12c"
//  meter:  ----|----  with a marker,   bottom: "LOW - tighten"
void showReading(int s, float f, float cents) {
  if (!oled) return;
  char buf[24];
  bool ok = fabsf(cents) <= IN_TUNE_CENTS;
  oled->clearDisplay();

  oled->setTextSize(1);
  oled->setCursor(0, 0);
  oled->print(mode < 0 ? "AUTO" : "FIXED");
  if (autoTune) oled->print(" MOTOR");
  snprintf(buf, sizeof(buf), "%.1f Hz", f);
  oled->setCursor(OLED_W - strlen(buf) * 6, 0);
  oled->print(buf);

  oled->setTextSize(3);
  oled->setCursor(4, 12);
  oled->print(STRINGS[s].shortName);
  oled->setTextSize(2);
  snprintf(buf, sizeof(buf), "%+dc", (int)roundf(cents));
  oled->setCursor(OLED_W - strlen(buf) * 12, 16);
  oled->print(buf);

  // meter: -50..+50 cents across the screen
  const int y = 47, x0 = 4, x1 = OLED_W - 4, cx = OLED_W / 2;
  oled->drawLine(x0, y, x1, y, SSD1306_WHITE);
  oled->drawLine(cx, y - 6, cx, y + 6, SSD1306_WHITE);
  for (int c = -50; c <= 50; c += 25) {
    int x = cx + c * (x1 - cx) / 50;
    oled->drawLine(x, y - 2, x, y + 2, SSD1306_WHITE);
  }
  int mx = cx + (int)(constrain(cents, -50, 50) * (x1 - cx) / 50);
  if (ok) oled->fillRect(cx - 6, y - 5, 13, 11, SSD1306_WHITE);
  else    oled->fillTriangle(mx - 5, y - 7, mx + 5, y - 7, mx, y, SSD1306_WHITE);

  centerText(ok ? "IN TUNE" : (cents < 0 ? "LOW - tighten" : "HIGH - loosen"), 56, 1);
  oled->display();
}

void initDisplay() {
  Wire.begin(21, 22);
  Wire.beginTransmission(0x3C);
  if (Wire.endTransmission() != 0) {
    Serial.println("OLED NOT FOUND at 0x3C - check SDA->21, SCL->22, VCC, GND");
    return;
  }
  oled = new Adafruit_SSD1306(OLED_W, OLED_H, &Wire, -1);
  if (!oled->begin(SSD1306_SWITCHCAPVCC, 0x3C)) {
    Serial.println("OLED init failed");
    oled = nullptr;
    return;
  }
  oled->setTextColor(SSD1306_WHITE);
  Serial.println("OLED found at 0x3C");
}

// =====================================================================
// Motor
// =====================================================================
void motorStop() {
  analogWrite(MOTOR_EN, 0);
  digitalWrite(MOTOR_IN1, LOW);
  digitalWrite(MOTOR_IN2, LOW);
}

void motorPulse(bool tighten, int ms) {
  bool in1 = (tighten == tightenIsIn1);
  digitalWrite(MOTOR_IN1, in1 ? HIGH : LOW);
  digitalWrite(MOTOR_IN2, in1 ? LOW : HIGH);
  analogWrite(MOTOR_EN, MOTOR_PWM);
  delay(ms);
  motorStop();
  delay(SETTLE_MS);                  // let the string settle before measuring again
}

void reverseMotor() {
  tightenIsIn1 = !tightenIsIn1;
  prefs.putBool("dirIn1", tightenIsIn1);
  Serial.printf("[MOTOR] direction reversed (tighten = %s), saved\n", tightenIsIn1 ? "IN1" : "IN2");
}

void startAutoTune() {
  autoTune = true;
  lockedString = (mode >= 0) ? mode : -1;
  gainCpm = START_GAIN;
  pulsePending = false;
  noMoveCount = wrongDirCount = inTuneCount = 0;
  autoStart = millis();
  Serial.println("[AUTO] ON - pluck the string");
  showMessage("AUTO-TUNE", "ON - pluck the string");
}

void stopAutoTune(const char* big, const char* small) {
  autoTune = false;
  motorStop();
  pulsePending = false;
  lockedString = -1;
  Serial.printf("[AUTO] OFF - %s %s\n", big, small);
  showMessage(big, small);
}

// Called with every new pitch reading while auto-tune is on.
void autoTuneStep(float cents) {
  if (millis() - autoStart > AUTOTUNE_TIMEOUT_MS) { stopAutoTune("TIMEOUT", "took over 60 s"); return; }

  // 1) Check what the last pulse did, and learn from it
  if (pulsePending) {
    pulsePending = false;
    float moved = cents - centsBefore;                 // tightening should raise the pitch
    float useful = lastPulseTighten ? moved : -moved;  // > 0 = moved the right way
    if (useful > 2) {
      gainCpm = constrain(0.5f * gainCpm + 0.5f * useful / lastPulseMs, 0.02f, 3.0f);
      noMoveCount = wrongDirCount = 0;
    } else if (useful < -2) {
      noMoveCount = 0;
      if (++wrongDirCount >= 2) {                      // twice the wrong way -> motor is reversed
        wrongDirCount = 0;
        reverseMotor();
        showMessage("REVERSED", "motor direction fixed");
        delay(800);
      }
    } else if (++noMoveCount >= 6) {
      stopAutoTune("NO MOVE", "check motor & socket");
      return;
    }
  }

  // 2) Done?
  if (fabsf(cents) <= IN_TUNE_CENTS) {
    if (++inTuneCount >= 3) { stopAutoTune("TUNED!", "auto-tune off"); delay(1500); }
    return;
  }
  inTuneCount = 0;

  // 3) Next pulse. Flat -> tighten to just under target. Sharp -> loosen below, then tighten.
  bool tighten = cents < 0;
  float amount = tighten ? -cents * 0.8f : cents + SHARP_UNDERSHOOT;
  int ms = (int)(amount / gainCpm);
  if (noMoveCount > 0) ms *= (1 + noMoveCount);        // gear backlash / stiff peg: push longer
  ms = constrain(ms, PULSE_MIN_MS, PULSE_MAX_MS);

  Serial.printf("[AUTO] %s %d ms (gain %.2f c/ms)\n", tighten ? "tighten" : "loosen", ms, gainCpm);
  centsBefore = cents;
  lastPulseTighten = tighten;
  lastPulseMs = ms;
  pulsePending = true;
  motorPulse(tighten, ms);
}

void handleSerial() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == 't' || c == 'l') {
      Serial.printf("[MOTOR] test %s 300 ms\n", c == 't' ? "tighten" : "loosen");
      motorPulse(c == 't', 300);
    } else if (c == 'r') {
      reverseMotor();
    }
  }
}

// =====================================================================
// Buttons
// =====================================================================
void powerOff() {
  Serial.println("[POWER] off - press Button 1 to turn on");
  motorStop();
  if (oled) { showMessage("Power off", "Button 1 = turn on"); delay(800); oled->ssd1306_command(SSD1306_DISPLAYOFF); }
  while (digitalRead(BTN1_PIN) == LOW) delay(10);   // wait for release
  delay(50);
  rtc_gpio_pullup_en(GPIO_NUM_32);
  rtc_gpio_pulldown_dis(GPIO_NUM_32);
  esp_sleep_enable_ext0_wakeup(GPIO_NUM_32, 0);
  Serial.flush();
  esp_deep_sleep_start();
}

bool b1Latch = false, b2Latch = false;   // set if a button was pressed during sampling

void handleButtons() {
  static bool b1Held = false, b2Held = false;
  static unsigned long b1Down = 0;
  bool b1 = digitalRead(BTN1_PIN) == LOW;
  bool b2 = digitalRead(BTN2_PIN) == LOW;

  // Button 1: short press = mode, hold 2 s = power off
  if (b1) {
    if (!b1Held) { b1Held = true; b1Down = millis(); }
    if (millis() - b1Down > 2000) powerOff();
  } else if (b1Held || b1Latch) {
    b1Held = false;
    mode = (mode >= 5) ? -1 : mode + 1;
    if (autoTune) stopAutoTune("AUTO-TUNE", "OFF");
    Serial.printf("[BTN1] mode = %s\n", mode < 0 ? "AUTO" : STRINGS[mode].shortName);
    showIdle();
  }

  // Button 2: press = auto-tune on/off
  if ((b2 || b2Latch) && !b2Held) {
    Serial.println("[BTN2] pressed");
    if (autoTune) stopAutoTune("AUTO-TUNE", "OFF");
    else          startAutoTune();
    delay(700);
    showIdle();
  }
  b2Held = b2;
  b1Latch = b2Latch = false;
}

// =====================================================================
// Pitch detection
// =====================================================================
float captureSamples() {
  const unsigned long periodUs = 1000000UL / SAMPLE_RATE;
  unsigned long next = micros();
  for (int i = 0; i < N; i++) {
    while ((long)(micros() - next) < 0) { }
    samples[i] = analogRead(MIC_PIN);
    next += periodUs;
    if ((i & 31) == 0) {                       // also catch quick button taps
      if (digitalRead(BTN1_PIN) == LOW) b1Latch = true;
      if (digitalRead(BTN2_PIN) == LOW) b2Latch = true;
    }
  }
  float mean = 0;
  for (int i = 0; i < N; i++) mean += samples[i];
  mean /= N;
  float sq = 0;
  for (int i = 0; i < N; i++) { samples[i] -= mean; sq += samples[i] * samples[i]; }
  return sqrtf(sq / N);
}

float detectPitch() {
  for (int tau = 0; tau <= MAX_LAG; tau++) {
    float acf = 0, m = 0;
    for (int i = 0; i < N - tau; i++) {
      acf += samples[i] * samples[i + tau];
      m   += samples[i] * samples[i] + samples[i + tau] * samples[i + tau];
    }
    nsdf[tau] = (m > 0) ? 2.0f * acf / m : 0;
  }
  int peaks[32], nPeaks = 0;
  float best = 0;
  int tau = 1;
  while (tau < MAX_LAG && nsdf[tau] > 0) tau++;
  while (tau < MAX_LAG && nPeaks < 32) {
    while (tau < MAX_LAG && nsdf[tau] <= 0) tau++;
    int peak = -1;
    while (tau < MAX_LAG && nsdf[tau] > 0) {
      if (peak < 0 || nsdf[tau] > nsdf[peak]) peak = tau;
      tau++;
    }
    if (peak > 0) { peaks[nPeaks++] = peak; if (nsdf[peak] > best) best = nsdf[peak]; }
  }
  if (nPeaks == 0 || best < CLARITY_MIN) return 0;
  int chosen = -1;
  for (int i = 0; i < nPeaks; i++)
    if (peaks[i] >= MIN_LAG && nsdf[peaks[i]] >= 0.9f * best) { chosen = peaks[i]; break; }
  if (chosen < 0) return 0;
  float y0 = nsdf[chosen - 1], y1 = nsdf[chosen], y2 = nsdf[chosen + 1];
  float denom = y0 - 2 * y1 + y2;
  float shift = (denom != 0) ? 0.5f * (y0 - y2) / denom : 0;
  return SAMPLE_RATE / (chosen + shift);
}

float centsOff(float f, float target) { return 1200.0f * log2f(f / target); }

int closestString(float f) {
  int best = 0;
  float bestAbs = 1e9;
  for (int i = 0; i < 6; i++) {
    float c = fabsf(centsOff(f, STRINGS[i].freq));
    if (c < bestAbs) { bestAbs = c; best = i; }
  }
  return best;
}

// =====================================================================
// Arduino
// =====================================================================
void setup() {
  Serial.begin(115200);
  rtc_gpio_deinit(GPIO_NUM_32);      // undo sleep wake-up setup BEFORE enabling the pull-up
  pinMode(BTN1_PIN, INPUT_PULLUP);
  pinMode(BTN2_PIN, INPUT_PULLUP);
  pinMode(MOTOR_IN1, OUTPUT);
  pinMode(MOTOR_IN2, OUTPUT);
  pinMode(MOTOR_EN, OUTPUT);
  motorStop();
  prefs.begin("tuner", false);
  tightenIsIn1 = prefs.getBool("dirIn1", true);

  analogReadResolution(12);
  analogSetPinAttenuation(MIC_PIN, ADC_11db);

  delay(300);
  Serial.println();
  Serial.println("=== ESP32 Guitar Tuner ===");
  if (esp_sleep_get_wakeup_cause() == ESP_SLEEP_WAKEUP_EXT0) Serial.println("[POWER] on (woken by Button 1)");
  initDisplay();
  showMessage("TUNER", "Ready!");
  delay(1000);
  showIdle();
  Serial.println("Button 1: mode (hold 2s = power off) | Button 2: auto-tune");
  Serial.printf("Motor: tighten = %s. Serial test: t / l / r\n", tightenIsIn1 ? "IN1" : "IN2");
}

void loop() {
  handleButtons();
  handleSerial();

  float rms = captureSamples();
  if (rms < SILENCE_RMS) {
    if (lastHeard && millis() - lastHeard > 1500) { lastHeard = 0; lastString = -1; showIdle(); }
    return;
  }

  float f = detectPitch();
  if (f <= 0) return;

  int s = (lockedString >= 0) ? lockedString : (mode < 0) ? closestString(f) : mode;
  float rawCents = centsOff(f, STRINGS[s].freq);
  if (fabsf(rawCents) > 600) return;   // ignore notes far from the chosen/locked string

  if (autoTune && lockedString < 0) {
    lockedString = s;
    Serial.printf("[AUTO] tuning %s\n", STRINGS[s].name);
  }

  // Smooth the display while playing; use raw readings during auto-tune (pitch is moving)
  if (autoTune || s != lastString || fabsf(f - smoothFreq) > smoothFreq * 0.06f) smoothFreq = f;
  else smoothFreq = 0.6f * smoothFreq + 0.4f * f;
  lastString = s;
  lastHeard = millis();

  float cents = centsOff(smoothFreq, STRINGS[s].freq);
  showReading(s, smoothFreq, cents);

  const char* action = fabsf(cents) <= IN_TUNE_CENTS ? "IN TUNE :)"
                     : (cents < 0 ? "TOO LOW  -> tighten (raise pitch)" : "TOO HIGH -> loosen (lower pitch)");
  Serial.printf("%-17s  %7.2f Hz (target %6.2f)  %+6.1f cents  %s\n",
                STRINGS[s].name, smoothFreq, STRINGS[s].freq, cents, action);

  if (autoTune) autoTuneStep(cents);
}
