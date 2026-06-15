# AltLog — Design Intent (pcb-design Step 1)

Captured per the `pcb-design` skill workflow before any schematic is drawn.

## 1. Function
Record a model rocket's flight to onboard non-volatile memory:
- Barometric pressure → altitude, at ~50 Hz.
- 6-axis motion (accel + gyro) at ~200–500 Hz, accel range high enough for
  launch (≥±32 g).
- Arm/erase via button; audible apogee + recovery beeper; status LEDs.
- Offload data and recharge over USB-C.

## 2. Power architecture
- **Source**: 1S LiPo, 3.0–4.2 V (use a 300–500 mAh pouch).
- **Charging**: USB-C VBUS → MCP73831 single-cell charger, program charge
  current with PROG resistor (~250 mA). Charge-status LED.
- **Rail**: single **+3V3** from a low-dropout LDO (AP2112K-3.3, 600 mA). LDO is
  fine here (low current, low noise) — a buck is unnecessary and noisier for the
  sensors.
- **Analog feed**: sensors get +3V3 through a ferrite bead + local bulk cap
  (`AVDD`) to keep digital switching noise off the baro/IMU.

### Current budget (worst case)
| Block | Current |
|-------|---------|
| MCU (STM32F411 @ 96 MHz) | ~30 mA |
| Barometer (MS5611) | ~1 mA |
| IMU (LSM6DSO32) | ~0.6 mA |
| SPI flash (W25Q128, write) | ~15 mA |
| Status LEDs | ~5 mA |
| Piezo buzzer (sounding) | ~30 mA |
| USB PHY | ~10 mA |
| **Peak total** | **~90 mA** |

LDO at 90 mA from 3.7 V is trivial thermally. A 400 mAh LiPo gives many hours of
logging — far beyond a flight.

## 3. Core components (defaults; escape hatches noted)
| Function | Part (default) | Why / alternative |
|----------|----------------|-------------------|
| MCU | STM32F411CEU6 | Cheap, capable, SWD, USB; strong "industry" signal. Alt: RP2040 (easier, dual-core). |
| Barometer | MS5611-01BA03 | 24-bit, the altimeter standard. Alt: BMP390. |
| IMU | LSM6DSO32 | ±32 g accel + gyro, handles launch. Stretch: add ADXL375 ±200 g. |
| Storage | W25Q128 (16 MB SPI NOR) | Fast, clean layout vs microSD. |
| LiPo charger | MCP73831 | Tiny, single-cell, sets current via 1 resistor. |
| 3V3 LDO | AP2112K-3.3 | 600 mA, low dropout, low cost. Alt: TPS7A low-noise for analog. |
| USB | USB-C receptacle + ESD array (TPD2E001) | Data + charging. 5.1 k CC pull-downs. |

## 4. Interfaces & connectors
- USB-C (data + charge), with 5.1 kΩ CC pull-downs and ESD protection on D±.
- 1S LiPo via JST-PH 2-pin.
- SWD debug: 2x5 1.27 mm header or Tag-Connect footprint.
- Buzzer (piezo), 2x status LEDs, 1 tactile button (arm/erase).
- 25 MHz crystal for STM32 HSE (required for USB).

## 5. Form factor & environment
- Target ~50 × 22 mm to fit a 24–29 mm body tube; 2× mounting holes.
- Survive ~50 g launch accel and vibration: low-profile parts, no tall
  electrolytics, secure the LiPo, generous via stitching on ground.
- Keep the barometer away from direct airflow; vent the enclosure, not the
  sensor port directly into the airstream.

## 6. Proposed stackup (4-layer, 1.6 mm)
```
L1  Signal + components
L2  GND (solid plane — critical for sensor noise + USB)
L3  +3V3 power
L4  Signal
```

## 7. Block diagram
```
                 USB-C (VBUS, D+, D-, CC)
                   |        |
            [ESD array]  [MCP73831]──charge──> 1S LiPo (JST-PH)
                   |        |                       |
                   |        +-----------+-----------+
                   |                    |  VBAT
                   |              [AP2112K-3.3]
                   |                    | +3V3
                   |        +-----------+-----------+----[ferrite]---> AVDD
                   |        |           |           |                   |
                 (D+/D-) STM32F411   W25Q128     LEDs/Buzzer/Btn   MS5611 + LSM6DSO32
                          |  SWD     (SPI)                          (SPI/I2C, on AVDD)
                          25MHz xtal
```

## 8. Design challenges & de-risking
- **Sensor noise** → isolate AVDD via ferrite + local decoupling; keep analog
  sensor traces over the solid ground plane; star-point AGND→GND.
- **High-g / vibration** → LSM6DSO32 (±32 g) for v1; ADXL375 (±200 g) as a v2
  add for the launch spike; mechanically secure all parts.
- **USB on STM32** → 25 MHz HSE crystal, route D± as a coupled pair, ESD at the
  connector.
- **Reflow of QFN/LGA sensors** → use a hot plate or hot-air; add thermal vias
  and proper paste mask; consider a board-house assembly option for the IMU.
- **Form factor** → lock the body-tube diameter first; it constrains width and
  connector placement.

## 9. Verification (skill Step 6 — to confirm at the end)
- Every BOM line has a footprint; every footprint maps to a reference designator.
- Caps rated ≥ rail with margin; LDO/charger rated ≥ load.
- ERC + DRC clean before ordering.
- Bring-up: 3V3 in spec, each sensor responds, data lands in flash, USB enumerates.
