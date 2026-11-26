/*
  pam_ldr.ino — very simple "slow PAM" with a 5 mm LDR module (e.g. FZ0189) and a blue LED

  Part of residual-heat (https://github.com/DataSounds/residual-heat)

  The first, easy version of the sensor: cheap parts, quick to show in a workshop.
  An LDR is slow (it needs some hundreds of milliseconds to settle) and sees red light
  less well than green, so each step lasts more than one second. The signal shows the
  idea — light in, light back — more than an exact fluorescence value.

  Cycle:  dark -> weak blue light (F0) -> strong blue flash (Fm) -> dark wait, repeat
  yield = (reading - dark) / LED power ;  Fv/Fm = (yield_Fm - yield_F0) / yield_Fm

  Wiring (Arduino Uno)
  --------------------
  LDR module  VCC -> 5V
              GND -> GND
              AO  -> A0      (analog output; DO is not used)
  Blue LED    pin 9 (PWM) -> 220 ohm resistor -> LED (+, long leg) ; LED (-) -> GND
  Put a red filter in front of the LDR and keep it in a dark box with the culture.

  First test: open the Serial Monitor (115200). Cover the LDR with your finger:
  the "idle" value must go DOWN. If it goes UP, change INVERT below.

  Serial output (same format as pam_tsl2591.ino, so `residual-heat sensor` reads both):
    R,<phase>,<millis>,<value>,0
    P,<millis>,<bg>,<f0>,<fm>,<y0>,<ym>,<fvfm>
    I,<text>
  Serial commands: 'b' = record blank (water only), 'c' = clear blank, 'f' = cycle now
*/

// ---- settings you can change ----------------------------------------------
const uint8_t  LDR_PIN      = A0;
const uint8_t  LED_PIN      = 9;      // PWM pin
const bool     INVERT       = true;   // most modules: more light -> lower voltage
const uint8_t  MEASURE_PWM  = 40;     // weak light (0-255)
const uint8_t  FLASH_PWM    = 255;    // strong flash (0-255)
const uint16_t STEP_MS      = 1500;   // length of each step (LDR is slow)
const uint16_t AVERAGE_MS   = 500;    // average only the last part of each step
const uint16_t DARK_WAIT_S  = 20;     // dark time between cycles (seconds)
const uint16_t IDLE_EVERY_MS = 100;   // live stream while waiting (for the sound)
// --------------------------------------------------------------------------

float blank_y0 = 0, blank_ym = 0;
unsigned long nextCycle = 0;

int readLight() {
  int v = analogRead(LDR_PIN);
  return INVERT ? 1023 - v : v;       // higher number = more light
}

void printRaw(const char *phase, float value) {
  Serial.print(F("R,")); Serial.print(phase); Serial.print(',');
  Serial.print(millis()); Serial.print(',');
  Serial.print(value, 1); Serial.println(F(",0"));
}

// Turn the LED to `pwm`, wait for the LDR to settle, average the end of the step.
float readStep(const char *phase, uint8_t pwm) {
  analogWrite(LED_PIN, pwm);
  unsigned long start = millis();
  float sum = 0;
  long n = 0;
  unsigned long lastPrint = 0;
  while (millis() - start < STEP_MS) {
    int v = readLight();
    if (millis() - start >= STEP_MS - AVERAGE_MS) { sum += v; n++; }
    if (millis() - lastPrint >= IDLE_EVERY_MS) { lastPrint = millis(); printRaw(phase, v); }
    delay(2);
  }
  return n ? sum / n : 0;
}

void cycle(bool recordBlank) {
  float bg = readStep("dark", 0);
  float f0 = readStep("measure", MEASURE_PWM);
  float fm = readStep("flash", FLASH_PWM);
  analogWrite(LED_PIN, 0);

  float y0 = (f0 - bg) / MEASURE_PWM;
  float ym = (fm - bg) / FLASH_PWM;

  if (recordBlank) {
    blank_y0 = y0; blank_ym = ym;
    Serial.print(F("I,blank recorded ")); Serial.print(blank_y0, 4);
    Serial.print(' '); Serial.println(blank_ym, 4);
    return;
  }
  y0 -= blank_y0;
  ym -= blank_ym;
  float fvfm = (ym > 0) ? (ym - y0) / ym : 0;

  Serial.print(F("P,")); Serial.print(millis()); Serial.print(',');
  Serial.print(bg, 1); Serial.print(','); Serial.print(f0, 1); Serial.print(',');
  Serial.print(fm, 1); Serial.print(','); Serial.print(y0, 4); Serial.print(',');
  Serial.print(ym, 4); Serial.print(','); Serial.println(fvfm, 4);
}

void setup() {
  Serial.begin(115200);
  pinMode(LED_PIN, OUTPUT);
  analogWrite(LED_PIN, 0);
  Serial.println(F("I,LDR ready: b=blank c=clear f=cycle"));
  nextCycle = millis() + 3000;
}

void loop() {
  if (Serial.available()) {
    char c = Serial.read();
    if (c == 'b') cycle(true);
    if (c == 'c') { blank_y0 = blank_ym = 0; Serial.println(F("I,blank cleared")); }
    if (c == 'f') nextCycle = millis();
  }
  if ((long)(millis() - nextCycle) >= 0) {
    cycle(false);
    nextCycle = millis() + (unsigned long)DARK_WAIT_S * 1000UL;
  }
  static unsigned long lastIdle = 0;
  if (millis() - lastIdle >= IDLE_EVERY_MS) { lastIdle = millis(); printRaw("idle", readLight()); }
}
