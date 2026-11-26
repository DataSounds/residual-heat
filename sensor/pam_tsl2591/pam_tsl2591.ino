/*
  pam_tsl2591.ino — slow PAM fluorometer with a TSL2591 and a blue LED (Arduino Uno)

  Part of residual-heat (https://github.com/DataSounds/residual-heat)

  Idea
  ----
  A real PAM fluorometer uses microsecond pulses. The TSL2591 integrates light
  for 100–600 ms, so this sketch uses a SLOW version of the same idea:

    1. dark      LED off             -> background light (B)
    2. measure   weak blue light     -> resting fluorescence  F0
    3. flash     strong blue light   -> maximum fluorescence  Fm
    4. dark again, wait (dark adaptation), repeat

  Fluorescence "yield" = (reading - background) / LED power.
  Fv/Fm = (yield_Fm - yield_F0) / yield_Fm

  The value is an artistic signal, not a certified measurement: what matters is
  how it moves over hours and days (iron vs no iron), not its exact number.

  Wiring (Uno)
  ------------
  TSL2591   VIN -> 5V (or 3V3 if your board has no regulator — check it!)
            GND -> GND
            SDA -> A4 (SDA)
            SCL -> A5 (SCL)
  Blue LED  pin 9 (PWM) -> 220 ohm resistor -> LED (+, long leg) ; LED (-) -> GND
            For several / high-power LEDs use a logic-level MOSFET on pin 9.
  Put a RED filter in front of the sensor and keep everything in a dark box.

  Libraries (Arduino IDE -> Library Manager)
  ------------------------------------------
  "Adafruit TSL2591 Library" and "Adafruit Unified Sensor"

  Serial output (115200 baud), one line per event:
    R,<phase>,<millis>,<full>,<ir>          every raw reading
    P,<millis>,<bg>,<f0>,<fm>,<y0>,<ym>,<fvfm>   one line per PAM cycle
    I,<text>                                 info
  Serial commands: 'b' = record blank (cuvette with water only), 'c' = clear blank,
                   'f' = start a cycle now
*/

#include <Wire.h>
#include <Adafruit_Sensor.h>
#include <Adafruit_TSL2591.h>

// ---- settings you can change ----------------------------------------------
const uint8_t  LED_PIN        = 9;      // PWM pin
const uint8_t  MEASURE_PWM    = 20;     // weak "measuring" light (0-255)
const uint8_t  FLASH_PWM      = 255;    // strong "saturating" flash (0-255)
const uint16_t DARK_WAIT_S    = 30;     // dark time between cycles (seconds)
const uint8_t  READS_PER_STEP = 2;      // readings averaged per step
// --------------------------------------------------------------------------

Adafruit_TSL2591 tsl = Adafruit_TSL2591(2591);

float blank_y0 = 0, blank_ym = 0;       // scattered blue light measured with water only
unsigned long nextCycle = 0;

// One integration of the sensor; returns the full-spectrum count.
uint16_t readOnce(const char *phase) {
  uint32_t lum = tsl.getFullLuminosity();   // waits for one integration
  uint16_t ir = lum >> 16;
  uint16_t full = lum & 0xFFFF;
  Serial.print(F("R,")); Serial.print(phase); Serial.print(',');
  Serial.print(millis()); Serial.print(',');
  Serial.print(full); Serial.print(','); Serial.println(ir);
  return full;
}

float readStep(const char *phase, uint8_t pwm) {
  analogWrite(LED_PIN, pwm);
  readOnce(phase);                          // first reading: let LED and sensor settle
  float sum = 0;
  for (uint8_t i = 0; i < READS_PER_STEP; i++) sum += readOnce(phase);
  return sum / READS_PER_STEP;
}

void cycle(bool recordBlank) {
  float bg = readStep("dark", 0);
  float f0 = readStep("measure", MEASURE_PWM);
  float fm = readStep("flash", FLASH_PWM);
  analogWrite(LED_PIN, 0);

  // fluorescence yield = signal above background, divided by LED power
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
  if (!tsl.begin()) {
    Serial.println(F("I,TSL2591 not found: check SDA/SCL and power"));
    while (1) delay(1000);
  }
  tsl.setGain(TSL2591_GAIN_MAX);                     // weak light: maximum gain
  tsl.setTiming(TSL2591_INTEGRATIONTIME_200MS);     // 100..600 ms
  Serial.println(F("I,ready: b=blank c=clear f=cycle"));
  nextCycle = millis() + 2000;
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
  // while waiting in the dark, keep streaming the background for the sound
  static unsigned long lastIdle = 0;
  if (millis() - lastIdle > 1000) { lastIdle = millis(); readOnce("idle"); }
}
