# AltLog — Consistency Verification (pcb-design Step 6)

Confirms the three deliverables — schematic plan, layout plan, and BOM — agree.
Run again after the schematic is wired (ERC) and the board is routed (DRC); this
pass covers what's checkable today.

## 1. Reference-designator cross-check (BOM ↔ schematic plan)

Every BOM line maps to a block in [schematic-plan.md](schematic-plan.md), and every
designator used in the plan exists in the BOM. **47 parts, all unique.**

| Designators | In BOM | In schematic plan | Footprint |
|-------------|:------:|:-----------------:|-----------|
| U1 STM32F411 | ✓ | §2 | UFQFPN-48 |
| U2 MS5611 / U3 LSM6DSO32 / U4 W25Q128 | ✓ | §3 SPI bus | QFN-8 / LGA-14 / SOIC-8 |
| U5 AP2112K / U6 MCP73831 | ✓ | §1 power tree | SOT-23-5 |
| U7 TPD2E001 | ✓ | §4 USB | SOT-23-6 |
| Q1 2N7002 | ✓ | §6 buzzer | SOT-23 |
| D1 / D2 LEDs | ✓ | §6 / §1 | 0603 |
| **D3 Schottky** (added) | ✓ | §6 flyback | SOD-123 |
| J1 USB-C / J2 JST / J3 SWD | ✓ | §4 / §1 / §2 | per BOM |
| Y1 crystal | ✓ | §5 | Crystal_SMD_3225 |
| **FB1 ferrite** (added) | ✓ | §1 AVDD | 0603 |
| SW1 button / LS1 buzzer | ✓ | §6 | per BOM |
| C1–C21 (21 caps) | ✓ | §7 allocation table | 0402/0603/0805 |
| R1–R8 | ✓ | §1–§6 | 0402 |

**No orphans in either direction.** Every BOM row has a footprint; the two
fixes from Step 2 (FB1, D3) are now present in BOM **and** plan.

## 2. Ratings ≥ requirements

Rails: `+3V3` (3.3 V), `VBAT` (3.0–4.2 V), `VBUS` (5 V). Reference rule: ceramics
rated ≥ 2× rail.

| Part | Rating | Requirement | Margin |
|------|--------|-------------|--------|
| C1–C12 0.1 µF **50 V** | 50 V | ≤ 5 V rail | ✅ ≥10× |
| C13–C15 10 µF **16 V** | 16 V | VBAT 4.2 V / +3V3 | ✅ ≥3.8× |
| C16/C17/C18/C19 (16 V) | 16 V | +3V3 / VBAT | ✅ |
| C20/C21 27 pF **50 V C0G** | 50 V | crystal (low V) | ✅ (verify CL=18 pF) |
| U5 AP2112K-3.3 | 600 mA | ~90 mA peak load | ✅ 6.7× headroom |
| U6 MCP73831 + R4 4.7 k | ~213 mA chg | 300–500 mAh cell (0.4–0.7 C) | ✅ safe |
| Q1 2N7002 | 60 V VDS | 3.3 V switched (D3 clamps) | ✅ |
| D3 PMEG2005EH | 20 V / 0.5 A | 3.3 V flyback, ~30 mA | ✅ |
| FB1 BLM18PG600SN1D | 2 A | few mA sensor | ✅ |
| R1/R2 5.1 k 1% | — | USB-C Rd spec | ✅ exact |

## 3. Open items to close (carried from Step 2 findings)

| Item | Status |
|------|--------|
| FB1 ferrite added to BOM | ✅ done |
| D3 buzzer flyback added | ✅ done |
| Crystal caps → 27 pF (for 18 pF-CL xtal) | ✅ done — ABM8 **CL=18 pF confirmed** (datasheet); 27 pF correct |
| LSM6DSO32 + TPD2E001 KiCad symbols | ⏳ import/remap during capture |
| All `Digi-Key Part #` cells blank | ⏳ fill after stock check (rows marked `verify`) |
| No USB power-path (runs off battery) | ◻ accepted v1 limitation |

## 4. Tooling verification done

- `kicad-cli sch erc altlog.kicad_sch` → **0 errors, 7 benign warnings** (5
  generated-symbol-cache mismatches + 2 flash pull-high notices — both understood;
  see CURRENT_STATE §3). Netlist verified: SPI bus = STM32+baro+**IMU**+flash
  (4 nodes each), CS_IMU/INT1/INT2 → U3, USB D± → U7 → PA11/PA12, AVDD feeds
  U3 VDD+VDDIO via FB1.
- `python validate_bom.py altlog-bom.csv` → **OK: 47 parts, $27.55, 0 warnings.**

The schematic ([../hardware/altlog.kicad_sch](../hardware/altlog.kicad_sch)) is
auto-generated (netlist/label style) with **all 47 parts wired**. U3 (LSM6DSO32)
uses the pin-compatible `LSM6DS3` library symbol; U7 (TPD2E001) uses the project
custom symbol in `../hardware/altlog.kicad_sym`.

## 5. Remaining gates (interactive, in KiCad GUI)

- On first open accept **"Update symbols from library"** (clears the 5
  `lib_symbol_mismatch` warnings).
- All 47 parts have footprints — incl. project land patterns for **U2 (MS5611)**
  and **LS1 (buzzer)** in `hardware/altlog.pretty/` (built from datasheets).
- **D3 (buzzer flyback) is OPTIONAL/DNP** — LS1 is a piezo (capacitive) load, so
  the flyback diode is unnecessary. Decide keep-as-DNP vs delete.
- **DRC zero errors** after routing per [layout-plan.md](layout-plan.md)
  (Week-3 exit). Routing is the one step that cannot be auto-generated.
