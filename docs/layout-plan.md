# AltLog — PCB Layout Plan (pcb-design Step 3)

Companion to [schematic-plan.md](schematic-plan.md). Follows the skill's
`reference-pcb.md`. This is the floorplan + ruleset to execute in Pcbnew after the
schematic is wired and the netlist is pushed to the board; the actual placement
and routing happen in the KiCad GUI.

The project ([../hardware/altlog.kicad_pro](../hardware/altlog.kicad_pro)) already
carries the matching design rules: min track 0.15 mm, min via 0.6 mm / 0.3 mm
drill, and `Default` / `USB` / `Power` net classes.

---

## 1. Board outline & form factor

- **Outline:** ~**50 × 22 mm** rectangle (design intent §5) to fit a 24–29 mm body
  tube. Round the corners (R1–2 mm) so it slides without catching.
- **Mounting:** 2× **M2 (2.2 mm)** holes, one near each short edge, on the
  centerline; keep a 3 mm copper/courtyard keepout ring around each.
- **Connector edges:** USB-C (J1) centered on one short edge so the port reaches
  the tube wall; JST LiPo (J2) on the opposite short edge; SWD (J3) near a long
  edge for probe access. Keep tall parts (J1, J2, buzzer LS1) low-profile —
  no electrolytics (survives ~50 g launch).

---

## 2. Stackup (4-layer, 1.6 mm) — matches design intent §6

| Layer | Use | Notes |
|-------|-----|-------|
| **L1** (top) | Signal + all components | MCU, sensors, SPI, USB front end |
| **L2** | **Solid GND plane** | Continuous — the reference for USB + sensors |
| **L3** | **+3V3 power** | Pour `+3V3`; carve an `AVDD` island fed via FB1 |
| **L4** (bottom) | Signal + ground pour | Spillover routing; stitch pour to L2 |

Single-sided assembly (everything on L1) keeps reflow simple. Use a standard JLCPCB
4-layer 1.6 mm stack (e.g. **0.21 mm** L1–L2 prepreg) — needed to hit USB 90 Ω.

---

## 3. Net classes & trace widths

Computed with `scripts/trace_width.py` (IPC-2221, 1 oz, 10 °C rise) and rounded up
for margin:

| Net class | Nets | Width | Basis |
|-----------|------|-------|-------|
| **Power** | `+3V3`, `AVDD`, `VBAT`, `VBUS` | **0.40 mm** trace, pour where possible | charge path peaks ~213 mA → IPC external min 0.04 mm; 0.40 mm is generous + low-Z |
| **USB** | `USB_D+`, `USB_D-` | **0.20 mm** / **0.15 mm gap** | 90 Ω differential (tune to real stack) |
| **Default** | SPI, CS, INT, GPIO, SWD | **0.25 mm** | signal-level currents |
| (min) | — | 0.15 mm floor | fab cheap-tier minimum |

Whole-board peak draw is only ~90 mA (design intent §2 budget), so no trace is
thermally stressed; widths above are for impedance/IR-drop margin, not heat. Power
is delivered mainly by the L3 plane + vias, not long traces.

---

## 4. Floorplan (placement)

```
   ┌──────────────────────────────────────────────────────────────┐
   │ [J1 USB-C]   U7 ESD   R1/R2 CC      U6 chg  D2  R4      [J2  │
   │  (D± pair)──────────────┐            C12  C15          JST] │
   │                         │   ┌─────────┐   U5 LDO  C18/C19   │
   │  Y1  C20/C21            │   │  U1      │   C13              │
   │   └─ PH0/PH1 ───────────┼───┤ STM32F411├── SWD J3          │
   │                         │   │  UFQFPN48│   C1..C7,C16,C17   │
   │   ─ AVDD island (L3) ─  │   └────┬─────┘                    │
   │   FB1 ┌──────┐ ┌──────┐ │   SPI bus│  CS_BARO/IMU/FLASH     │
   │   C14 │U2 MS │ │U3 LSM│ │   ┌──────┴─┐                      │
   │       │5611  │ │6DSO32│ │   │U4 W25Q │  Q1 R7/R8 D3         │
   │   C8  └──────┘ └C9/C10┘ │   │ flash  │  LS1 buzzer  D1 R5   │
   │                         │   └────────┘  SW1                 │
   └──────────────────────────────────────────────────────────────┘
```

Placement priorities (highest first):
1. **USB front end together at J1:** D± → U7 ESD → series-free to PA11/PA12. Keep
   the pair short and parallel; CC resistors R1/R2 right at the connector.
2. **Crystal Y1 hugs PH0/PH1** with C20/C21; surround with a local ground guard
   and stitching vias. No fast signals cross underneath.
3. **Decoupling caps on the same side, touching each power pin** (C1–C7 around
   U1; C8/C9/C10 at sensors; C11 at U4) with a short via to L2.
4. **Quiet analog corner:** U2 + U3 sit over the **`AVDD` island** on L3, fed
   through **FB1**; the island connects to the main +3V3 pour at one point. Keep
   SPI edges (SCK) away from the baro.
5. **VCAP1 cap C17 as close as possible** to the STM32 VCAP pin (internal LDO
   stability).
6. **Power chain in a line:** J1 VBUS → U6 → C15 → VBAT → U5 → +3V3, short and
   compact on one end so switching/charge current stays away from sensors.

---

## 5. Planes, vias, thermal

- **L2 ground stays continuous** — never route signals on it; no splits under the
  USB pair or SPI. AGND/GND are one plane; the only "split" is the **AVDD pour
  island on L3**, joined to +3V3 at the FB1 star point.
- **Via stitching:** generous GND stitching around the board edge and along the
  USB pair (design intent §5). Tie the L4 bottom pour to L2 with a grid of vias.
- **Vias:** signal 0.3 mm drill / 0.6 mm pad; use 2–4 vias on each power-pin and
  AVDD transition for low inductance.
- **Thermal:** add thermal vias under the LDO (U5) and the MS5611/IMU thermal
  pads; SOT-23 LDO at 90 mA barely warms, so this is mostly for the QFN/LGA
  ground pads' solder/heat path.
- **Barometer port:** keep U2 away from direct airflow; do not route the vent
  hole straight into the airstream (design intent §5).

---

## 6. Pre-export DRC checklist (Week-3 exit: DRC zero errors)

```
- [ ] DRC zero errors (clearance, width, courtyard, unconnected)
- [ ] Ratsnest fully routed; no unconnected nets
- [ ] Power nets ≥ 0.40 mm / delivered by L3 plane + multi-via
- [ ] Decoupling caps hug their IC power pins, short via to L2
- [ ] L2 GND continuous under USB pair and SPI; no plane splits crossed
- [ ] USB D+/D- length-matched, coupled, 90 Ω, referenced to L2
- [ ] AVDD island fed only through FB1; single star tie to +3V3
- [ ] 2× M2 mounting holes + keepouts; rounded board outline
- [ ] Silk: refs readable, no silk on pads; fiducials for assembly
- [ ] Crystal guarded + stitched; no fast nets under Y1
```

---

## 7. Export & order (Step 5)

When DRC is clean:
1. **File → Plot** → Gerbers for `F.Cu, In1.Cu, In2.Cu, B.Cu, F/B.Mask,
   F/B.Silk, Edge.Cuts`.
2. **Generate Drill Files** (PTH + NPTH, Excellon).
3. Zip Gerbers + drill → upload to JLCPCB/PCBWay (4-layer, 1.6 mm, 1 oz; stays
   inside the cheap-tier minimums in `reference-pcb.md`).
4. Export **centroid/placement** + the revised **BOM**
   ([../bom/altlog-bom.csv](../bom/altlog-bom.csv), $27.55) for assembly.
5. Place Digi-Key (ICs/passives) + Amazon (LiPo, tools) orders — fill the blank
   `Digi-Key Part #` cells after confirming stock (rows are still marked
   `(verify)` per the integrity rule).
```
