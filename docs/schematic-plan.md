# AltLog — Net-by-Net Schematic Plan (pcb-design Step 2)

Companion to [design-intent.md](design-intent.md) and [../bom/altlog-bom.csv](../bom/altlog-bom.csv).
Drives capture of the KiCad project in [../hardware/altlog.kicad_pro](../hardware/altlog.kicad_pro).

Conventions follow the skill's `reference-schematic.md`: power nets by voltage
(`+3V3`, `VBUS`, `VBAT`, `AVDD`, `GND`); signal nets by function; one `0.1µF`
per IC power pin; cap voltage ≥ 2× rail. Reference designators match the BOM.

> **Part-number integrity:** no Digi-Key part numbers are invented here. All MPNs
> come straight from the validated BOM; the BOM rows remain marked `(verify)`.

---

## 0. Net dictionary

| Net | Class | Description |
|-----|-------|-------------|
| `VBUS` | Power | 5 V from USB-C, feeds charger only (not the system rail) |
| `VBAT` | Power | 1S LiPo node (3.0–4.2 V); system input to the LDO |
| `+3V3` | Power | LDO output, main digital rail |
| `AVDD` | Power | `+3V3` after ferrite bead FB1 — quiet sensor rail |
| `GND` | Power | Single ground (L2 plane); AGND merges at the FB1 star point |
| `USB_D+`, `USB_D-` | USB | USB 2.0 FS diff pair to STM32 (PA12 / PA11) |
| `CC1`, `CC2` | — | USB-C config channels, 5.1 k Rd to GND |
| `SPI_SCK`, `SPI_MOSI`, `SPI_MISO` | — | Shared SPI1 bus (sensors + flash) |
| `CS_BARO`, `CS_IMU`, `CS_FLASH` | — | Independent active-low chip selects |
| `IMU_INT1`, `IMU_INT2` | — | LSM6DSO32 data-ready / wake interrupts |
| `SWDIO`, `SWCLK` | — | SWD debug (PA13 / PA14) |
| `HSE_IN`, `HSE_OUT` | — | 25 MHz crystal to PH0 / PH1 |
| `NRST` | — | MCU reset (SWD + button-free, cap to GND) |
| `BOOT0` | — | Boot select, 10 k to GND |
| `BUZZER_PWM` | — | Timer PWM → MOSFET gate |
| `LED_STAT` | — | Green status LED (MCU-driven) |
| `BTN` | — | Arm/erase pushbutton to GND |

---

## 1. Power tree (USB-C → charger → LiPo → LDO → +3V3 → AVDD)

```
USB-C VBUS ──┬─[C12 0.1µF]─GND
             └─> MCP73831 (U6) VDD(pin4)
                   PROG(5) ─[R4 4.7k]─ GND        Ichg ≈ 1000/4.7k ≈ 213 mA
                   STAT(1) ─< D2 red ── R6 1k ── VBUS   (open-drain, lights while charging)
                   VSS(2)  ── GND
                   VBAT(3) ──┬── JST J2 pin1 (LiPo +)     J2 pin2 → GND
                             ├─[C15 10µF]─ GND
                             └──> VBAT  ───────────────┐
                                                       v
                                  AP2112K-3.3 (U5)  VIN(1)
                                       EN(3) ── VIN  (always on)
                                       GND(2) ── GND
                                       [C18 1µF] VIN→GND
                                       VOUT(5) ──┬─[C19 1µF]─GND
                                                 ├─[C13 10µF]─GND   (bulk)
                                                 └──> +3V3
+3V3 ── FB1 (FerriteBead) ──┬─[C14 10µF]─GND ──> AVDD   (sensor rail, star point = AGND→GND)
```

- **U6 MCP73831** charges the LiPo from `VBUS`. `PROG` resistor **R4 = 4.7 kΩ**
  sets ≈ **213 mA** (formula `I = 1000 / R_kΩ`). Design intent says "~250 mA" →
  4.7 k is within that envelope and a safe 0.4–0.7 C for a 300–500 mAh cell. Drop
  to **4.0 kΩ** if you want a true 250 mA.
- **D2 (red)** is the charge LED, driven by the charger's open-drain `STAT`, **not**
  by the MCU. Anode side to `VBUS` through **R6 1 k**, cathode to `STAT`.
- **U5 AP2112K-3.3** LDO: `EN` tied to `VIN` (always-on). 1 µF in (**C18**) and
  1 µF out (**C19**) per datasheet, plus 10 µF bulk (**C13**). 90 mA peak from
  ~3.7 V is thermally trivial in SOT-23-5.
- **FB1 ferrite bead** + **C14 10 µF** isolate `AVDD` for the baro/IMU. `AGND`
  merges to `GND` at this single star point.

> **⚠ BOM gap 1 — ferrite bead missing.** `FB1` is in the design intent (§2 +
> block diagram) and is central to the analog-rail story, but there is **no
> ferrite-bead line in the BOM**. Add one, e.g. a 0402/0603 chip bead ~600 Ω @
> 100 MHz, ~0.3 Ω DCR (rated ≥ 200 mA). Symbol `Device:FerriteBead_Small`.

> **Note — no USB power-path / load sharing.** MCP73831 ties the system load to
> the `VBAT` node, so the board always runs off the battery; `VBUS` only charges.
> Drawing system current during charge perturbs the charger's termination
> detection. Acceptable for an intermittently-used logger (matches the simple
> topology in the design intent); call it out as a known limitation, or move to a
> power-path part (MCP73871 / load-share P-FET) in v2.

---

## 2. STM32F411CEU6 (U1, UFQFPN-48)

Symbol `MCU_ST_STM32F4:STM32F411CEUx`. Pins below are by **port name + alternate
function** (the symbol carries the exact pin numbers; verify AF in the datasheet
/ CubeMX).

### Power & core
| Pin(s) | Net | Decoupling |
|--------|-----|-----------|
| VDD ×4 | `+3V3` | one `0.1µF` each: **C1, C2, C3, C4** + 10 µF bulk (shared C13) |
| VDDA / VSSA | `+3V3` / `GND` | **C5 0.1µF** ∥ **C16 4.7µF** at VDDA |
| VBAT | `+3V3` | **C7 0.1µF** (tie VBAT to +3V3 — no coin cell) |
| VCAP1 | — | **C17 2.2µF** low-ESR X7R to GND (internal LDO) |
| NRST | `NRST` | **C6 0.1µF** to GND (internal pull-up; SWD drives reset) |
| VSS | `GND` | — |

### Clocks / boot
- **HSE:** `HSE_IN`=PH0 (OSC_IN), `HSE_OUT`=PH1 (OSC_OUT) → crystal **Y1 25 MHz**,
  load caps **C20 / C21** to GND. Required for USB.
- **LSE:** none — PC14/PC15 left as GPIO/NC.
- **BOOT0:** `BOOT0` ─ **R3 10 k** ─ GND → boot from flash. (PB2/BOOT1 stays low.)

### Debug
- **SWD header J3** (2×5 1.27 mm, `Connector_Generic:Conn_02x05_Odd_Even`,
  Cortex-Debug pinout): `SWDIO`=PA13, `SWCLK`=PA14, `NRST`, `+3V3`, `GND`. Leave
  SWO (PB3) optional; ground the key pin.

### Peripheral pin map (proposed — clean, no conflicts)
| Function | STM32 pin | AF / notes |
|----------|-----------|-----------|
| USB D− | PA11 | USB_DM (fixed) |
| USB D+ | PA12 | USB_DP (fixed) |
| SWDIO / SWCLK | PA13 / PA14 | SWD (fixed) |
| SPI1_SCK | PA5 | AF5 |
| SPI1_MISO | PA6 | AF5 |
| SPI1_MOSI | PA7 | AF5 |
| CS_BARO | PA4 | GPIO out, MS5611 |
| CS_IMU | PB0 | GPIO out, LSM6DSO32 |
| CS_FLASH | PB1 | GPIO out, W25Q128 |
| IMU_INT1 | PB12 | GPIO in (data-ready) |
| IMU_INT2 | PB13 | GPIO in (optional) |
| BUZZER_PWM | PB8 | TIM4_CH3 |
| LED_STAT | PB15 | GPIO out (green) |
| BTN (arm/erase) | PA1 | GPIO in, internal pull-up + button to GND |

Unused GPIO: leave as inputs (default), no floating logic-input ERC issues.

---

## 3. SPI bus — MS5611 + LSM6DSO32 + W25Q128 (shared, separate CS)

One SPI1 master, three slaves on shared `SPI_SCK / SPI_MOSI / SPI_MISO`, each with
its own chip-select. All three slave power pins are on **AVDD** (sensors) / `+3V3`
(flash). One `0.1µF` per device power pin.

```
STM32 SPI1 ──┬── SPI_SCK  ──┬── U2 SCLK   ┬── U3 SPC    ┬── U4 CLK
             ├── SPI_MOSI ──┼── U2 SDI    ┼── U3 SDI    ┼── U4 DI
             ├── SPI_MISO ──┼── U2 SDO    ┼── U3 SDO    ┼── U4 DO
             ├── CS_BARO ───┘ U2 /CS
             ├── CS_IMU ──────┘ U3 /CS
             └── CS_FLASH ──────┘ U4 /CS
```

| Slave | Ref | Symbol | Power | Decoupling | CS |
|-------|-----|--------|-------|-----------|----|
| Barometer MS5611-01BA03 | **U2** | `Sensor_Pressure:MS5611-01BA` | AVDD | **C8 0.1µF** | `CS_BARO` (PA4) |
| IMU LSM6DSO32 | **U3** | *custom (see note)* | AVDD (VDD+VDDIO) | **C9** (VDD) + **C10** (VDDIO) | `CS_IMU` (PB0) |
| Flash W25Q128JVSIQ | **U4** | `Memory_Flash:W25Q128JVS` | +3V3 | **C11 0.1µF** | `CS_FLASH` (PB1) |

- **MS5611:** strap to 4-wire SPI (PS pin → GND), CSB = `CS_BARO`. No interrupt;
  polled conversions.
- **LSM6DSO32:** SPI mode = 4-wire (CS high idles I²C off); tie SDO as MISO.
  Route `INT1`→PB12 (data-ready) and optionally `INT2`→PB13. Tie unused
  mode/address pins per datasheet.
- **W25Q128:** drive `/WP` and `/HOLD` (IO2/IO3) to `+3V3` via the part's
  internal pulls or tie high if running in plain SPI (not QSPI).

> **Symbol availability:** `MS5611-01BA` and `W25Q128JVS` exist in the bundled
> KiCad libraries. **LSM6DSO32 has no stock symbol** — reuse an `LSM6DSxx` from
> `Sensor_Motion.kicad_sym` and remap pins if one matches LGA-14, else import from
> SnapEDA / Ultra Librarian. (`TPD2E001`, §4, is also not in stdlib.)

---

## 4. USB-C (J1) — CC pull-downs + ESD

Symbol `Connector:USB_C_Receptacle_USB2.0_16P` (matches GCT **USB4105-GF-A**,
16-pin). Sink/UFP configuration.

```
USB-C J1
  VBUS (A4,B9,A9,B4) ──> VBUS   (→ charger, §1) + [C12 0.1µF]
  GND  (A1,B12,A12,B1) ─ GND ;  Shield ── GND
  CC1 (A5) ─[R1 5.1k]─ GND        (Rd, advertises sink)
  CC2 (B5) ─[R2 5.1k]─ GND
  D+ (A6=B6) ──> USB_D+ ──> ESD ──> PA12
  D- (A7=B7) ──> USB_D- ──> ESD ──> PA11
  SBU1/SBU2 ── NC
```

- **CC pull-downs R1/R2 = 5.1 kΩ** to GND — one per CC (the receptacle exposes
  both; never share a single resistor).
- **ESD array U7 TPD2E001** (SOT-23-6) sits on `USB_D+` / `USB_D-` right at the
  connector; its `GND` to `GND`. *(Custom symbol — not in stdlib.)*
- D± is the **`USB` net class** (already defined in `altlog.kicad_pro`:
  0.2 mm / 0.15 mm gap) → route as a 90 Ω differential pair in layout.
- No series resistors: the STM32 USB FS PHY needs none.

---

## 5. Crystal (Y1) — 25 MHz HSE

```
PH0 (HSE_IN) ──┬── Y1 ──┬── PH1 (HSE_OUT)
               │        │
            [C20]     [C21]      Y1 GND pads ── GND (use Crystal_GND24)
               │        │
              GND      GND
```

Symbol `Device:Crystal_GND24` (4-pad 3225 has two ground pads to stitch).

> **✓ Load caps confirmed (T7).** The Abracon ABM8 datasheet gives **CL = 18.0 pF
> (standard, the `-B2-` option), C0 = 3.0 pF**. Load caps:
> `C = 2 × (CL − C_stray) = 2 × (18 − ~4.5) ≈ 27 pF`. So **C20/C21 = 27 pF C0G is
> correct** (acceptable range ~26–30 pF for C_stray ≈ 3–5 pF). The original 18 pF
> value would have under-loaded the crystal and run it fast — already fixed.
> If the assembled board's HSE is off, trim C20/C21 (±5 pF) at bring-up.

---

## 6. UI & buzzer

### Status LED (D1, green)
`+3V3 ─ R5 1k ─ D1 ─ PB15`  (MCU sinks; or source — pick a polarity and keep it).

### Arm/erase button (SW1)
`PA1 ─┬─ SW1 ─ GND`, internal pull-up enabled. Optional `0.1µF` across SW1 for
debounce (not in BOM; firmware debounce is fine). Symbol `Switch:SW_Push`.

### Buzzer driver (LS1 + Q1)
```
+3V3 ──┬───────────── LS1 (buzzer +)
       │                 │
      (D? flyback)    LS1 (−) ── Q1 drain
       │                 │
       └──────────────── Q1 drain
BUZZER_PWM (PB8) ─ R7 100Ω ─ Q1 gate ;  R8 100k gate→GND ;  Q1 source ── GND
```

- **Q1 2N7002** low-side switch, gate driven by `BUZZER_PWM` through **R7 100 Ω**;
  **R8 100 k** holds the gate low at reset. Symbol `Transistor_FET:2N7002`,
  buzzer `Device:Buzzer`.
- **LS1 = Murata PKMCS0909E** (9×9 mm SMD **piezo** transducer, externally driven,
  ~4 kHz). Swapped from the CUI CMT-1603 (16×16 mm) which was ¼ of the board —
  9×9 fits cleanly. Drive with `BUZZER_PWM` at ~4 kHz; piezo is **capacitive**, so
  the 3.3 V single-ended swing is modest but adequate for a beeper.

> **⚠ Correction — D3 flyback is NOT needed (piezo, not magnetic).** Earlier this
> part was assumed to be a magnetic (inductive) transducer, and a flyback Schottky
> **D3** was added. The datasheet confirms it is **piezo (capacitive)** — there is
> no inductive kick to clamp, so **D3 is electrically pointless**. It is harmless;
> the BOM now marks **D3 OPTIONAL/DNP**. Keep it DNP, or delete to save a part.

---

## 7. Decoupling / passive allocation (reconciles the BOM)

| Cap | Value | Net / role |
|-----|-------|-----------|
| C1–C4 | 0.1µF | STM32 VDD ×4 |
| C5 | 0.1µF | STM32 VDDA |
| C6 | 0.1µF | STM32 NRST |
| C7 | 0.1µF | STM32 VBAT pin |
| C8 | 0.1µF | MS5611 (AVDD) |
| C9 / C10 | 0.1µF | LSM6DSO32 VDD / VDDIO |
| C11 | 0.1µF | W25Q128 (+3V3) |
| C12 | 0.1µF | VBUS local at USB-C / charger |
| C13 | 10µF | +3V3 bulk (LDO out) |
| C14 | 10µF | AVDD bulk (after FB1) |
| C15 | 10µF | VBAT (charger out / LiPo) |
| C16 | 4.7µF | STM32 VDDA bulk |
| C17 | 2.2µF | STM32 VCAP1 (low-ESR) |
| C18 / C19 | 1µF | AP2112 VIN / VOUT |
| C20 / C21 | 18pF→**verify (~27pF)** | Crystal Y1 load caps |

All 12× 0.1 µF, 3× 10 µF, and the specialty caps in the BOM are now assigned —
quantities match. **Optional add:** a 4.7–10 µF bulk on `VBUS` at the charger
input (MCP73831 datasheet recommends input bulk); currently only C12 0.1 µF is
there.

---

## 8. Findings summary (deltas to feed back into the BOM)

| # | Severity | Finding | Action |
|---|----------|---------|--------|
| 1 | **Add part** | Ferrite bead `FB1` for AVDD is in the design intent but absent from the BOM | Add a chip bead (~600 Ω @100 MHz, ≥200 mA) |
| 2 | **Resolved** | Crystal CL confirmed 18 pF (ABM8 datasheet); load caps fixed 18 → **27 pF** C0G (correct) | none — done (T7) |
| 3 | **Corrected** | Buzzer is PIEZO (capacitive), not magnetic — D3 flyback is unnecessary | D3 marked OPTIONAL/DNP; keep or delete |
| 4 | Minor | PROG = 4.7 k → 213 mA (intent said ~250 mA) | Keep, or use 4.0 k for 250 mA |
| 5 | Minor | No USB power-path; system runs off battery during charge | Accept as v1 limitation, or MCP73871 in v2 |
| 6 | Tooling | No KiCad stock symbol for LSM6DSO32 or TPD2E001 | Reuse/remap or import (SnapEDA) |
| 7 | Optional | No VBUS input bulk cap on the charger | Add 4.7–10 µF if room |

---

## 9. Capture order in KiCad (Step 2 execution)

The project is scaffolded at [../hardware/altlog.kicad_pro](../hardware/altlog.kicad_pro)
(opens clean; ERC parses with 0 violations). Net classes `USB` / `Power` are
pre-defined. To capture:

1. Open `altlog.kicad_sch` in Eeschema. Place blocks left→right per §1–§6.
2. Use the library symbols named above; create/import symbols for **LSM6DSO32**
   and **TPD2E001**.
3. Wire by net name (use global labels for `+3V3`, `AVDD`, `VBAT`, `VBUS`, `GND`,
   `SPI_*`, `USB_D±`) rather than long wires.
4. **Tools → Annotate**, then **Tools → Assign Footprints** (footprints already
   chosen in the BOM column).
5. Run **ERC**; resolve to zero (Week-2 exit check), then export the netlist for
   Step 3 layout.

Pre-build deltas #1–#3 above into the BOM before ordering (Step 4 already done —
revise it), then proceed to Step 3 (4-layer layout, `reference-pcb.md`).
