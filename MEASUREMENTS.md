# Guitar Tuner – Measurements

All lengths in millimetres unless noted.

## Guitar tuning key (measured on our acoustic guitar)

| What | Size |
|---|---|
| Key width (widest part) | 22.0 mm |
| Key thickness (thickest part) | 8.0 mm |
| Key height (metal tuner body → outer edge) | 13.5 mm |

## N20 gear motor

| What | Value | Source |
|---|---|---|
| Rated voltage | 6 V | motor label |
| Speed range chosen | 30–150 RPM | recommended for enough torque |
| Shaft diameter | 3.0 mm | standard N20 (not measured) |
| Shaft across the flat (D-shape) | 2.5 mm | standard N20 (not measured) |
| Shaft length | 9.0 mm | standard N20 (not measured) |
| Wires | 2 (no encoder) | assumed |
| Torque benchmark | 2.5 kg·cm at 110 RPM | Roadie 3/4 auto-tuner spec |

## Peg adapter (3d_parts/peg_adapter.stl, PLA)

| What | Size | Clearance |
|---|---|---|
| Key slot | 23.5 × 9.0 mm | +1.5 / +1.0 over the key |
| Slot depth | 10.0 mm | stays 3.5 mm clear of the metal tuner |
| Slot lead-in chamfer | 1.5 mm | |
| Shaft bore | D-shape, Ø 3.30 mm, 2.80 mm across the flat | +0.30 for PLA (holes print small) |
| Bore lead-in | 0.6 mm D-shaped funnel at the mouth | |
| Bore depth | 8.5 mm | 0.5 mm shorter than the shaft |
| Set-screw hole | Ø 2.5 mm (M3 self-tapping) | optional |
| Hub diameter | 10.0 mm | |
| Outer diameter | 30.5 mm | |
| Total height | 24.5 mm | |
| Volume | ~8.3 cm³ | |

Print slot-side down, no supports, 0.2 mm layers, 4 walls, ≥40 % infill.

## Motor holder (3d_parts/motor_holder.stl, PLA)

Stops the N20 body spinning when the key gets stiff: the twist goes into the handle.

| What | Size | Note |
|---|---|---|
| Motor pocket | 12.2 × 10.2 mm, 21.5 mm deep | +0.2 snug fit; N20 12 × 10 mm (standard, not measured) |
| Gearbox sticks out | 2.5 mm | adapter never rubs on the holder |
| Back wall | 2.0 mm, 9 × 4 mm wire slot | takes the push while tuning |
| Handle | 70 mm from motor centre, 14 × 8 mm | |
| Sleeve outside | 17.2 × 15.2 × 23.5 mm | |

Print standing on the back wall (as exported), no supports, 4 walls, ≥40 % infill.

## Electronics

| What | Value |
|---|---|
| Mic | MAX9814, VDD 3.3 V, GAIN + AR unconnected (60 dB) |
| Mic resting ADC reading (GPIO 34, 12-bit) | ~1400 (measured) |
| Display | 0.96" OLED SSD1306 128×64, I2C address 0x3C (measured) |
| Motor driver | L298N, ~2 V drop |
| Battery | 7.4 V (2S Li-ion) → ~6 V at the motor |

### ESP32 pins

| Pin | Connected to |
|---|---|
| GPIO 34 | MAX9814 OUT |
| GPIO 21 / 22 | OLED SDA / SCL |
| GPIO 32 | Button 1 (mode, hold 2 s = power off) |
| GPIO 33 | Button 2 (auto-tune) |
| GPIO 25 | L298N ENA (PWM) |
| GPIO 26 / 27 | L298N IN1 / IN2 |

## Standard tuning targets

| String | Note | Frequency |
|---|---|---|
| 6th (low) | E2 | 82.41 Hz |
| 5th | A2 | 110.00 Hz |
| 4th | D3 | 146.83 Hz |
| 3rd | G3 | 196.00 Hz |
| 2nd | B3 | 246.94 Hz |
| 1st (high) | E4 | 329.63 Hz |

In tune = within ±5 cents. Pitch detection samples at 8 kHz, 1024 samples per window (128 ms).
