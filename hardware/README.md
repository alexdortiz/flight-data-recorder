# AltLog — KiCad project (hardware/)

4-layer flight data recorder. Open `altlog.kicad_pro` in **KiCad 10**.

## Files
| File | What it is |
|------|-----------|
| `altlog.kicad_pro` | Project: design rules (min track 0.15 mm), `USB`/`Power`/`Default` net classes |
| `altlog.kicad_sch` | Schematic — **auto-generated, ERC-clean (0 errors)**, **all 47 parts wired** |
| `altlog.kicad_pcb` | 4-layer board **scaffold** — 50×22 mm rounded outline + 2× M2 holes (empty, ready for placement) |
| `altlog.kicad_sym` | Project symbol library — the custom **TPD2E001** symbol (U7) |
| `sym-lib-table` | Registers the `altlog` symbol library with the project |
| `altlog.pretty/` | Project footprint library — **MS5611** (U2) land pattern (buzzer now uses a stock footprint) |
| `fp-lib-table` | Registers the `altlog` footprint library with the project |
| `gen/schgen.py` | Generates the schematic + `altlog.kicad_sym` |
| `gen/genfp.py` | Generates the `altlog.pretty` footprints (from datasheet land patterns) |

## Schematic notes (read before editing)
- **Style:** netlist-style capture — parts sit on a grid and are joined by **global
  labels**, not hand-drawn wires. It is electrically complete and ERC-clean; for a
  portfolio drawing you may want to re-arrange and wire it conventionally.
- **On first open:** accept **"Update symbols from library"** (clears 5
  `lib_symbol_mismatch` warnings from the generated symbol cache).
- **U3 LSM6DSO32** uses the pin-compatible `Sensor_Motion:LSM6DS3` library symbol
  (the part is LSM6DSO32 — same LGA-14 pinout). **U7 TPD2E001** uses the custom
  symbol in `altlog.kicad_sym` (pinout 1=IO1, 2=GND, 3=NC, 4=VCC, 5=IO2, per the
  TI datasheet). Both are fully wired.
- **Remaining ERC warnings are benign:** 5 symbol-cache mismatches (cleared by the
  symbol-update above) + 2 power/IO notices (flash `/WP`+`/HOLD` pulled to +3V3).
- **All 47 footprints assigned.** U2 (MS5611) uses a project land pattern in
  `altlog.pretty/`; **LS1 = Murata PKMCS0909E** (9×9 piezo, stock footprint —
  swapped from the 16×16 CMT-1603 so it fits the board). LS1 is **piezo**, so
  **D3** (flyback) is **OPTIONAL/DNP**.
- **Placement done:** all 47 parts are auto-placed on the board (no overlaps) via
  `gen/place.py` over the KiCad IPC API. Refine interactively, then route.

## Workflow from here
1. Open project → accept *Update symbols from library*. Footprints are already
   assigned (incl. the `altlog.pretty` ones via `fp-lib-table`).
2. **ERC** to zero (Week-2 exit).
3. Open **PCB Editor** (the 4-layer board scaffold with outline + holes is ready)
   → **Tools ▸ Update PCB from Schematic** (loads all 47 footprints + ratsnest)
   → place per [../docs/layout-plan.md](../docs/layout-plan.md) → add copper
   zones: **In1.Cu = GND**, **In2.Cu = +3V3** → route.
4. **DRC** to zero (Week-3 exit) → Gerbers + drill → order.

> ⚠ `altlog.kicad_pcb` is now **owned by the KiCad GUI**. Unlike the schematic,
> **do not regenerate it** (`gen/genpcb.py` is one-time and refuses to overwrite).

See [../docs/schematic-plan.md](../docs/schematic-plan.md) (net-by-net),
[../docs/layout-plan.md](../docs/layout-plan.md), and
[../docs/verification.md](../docs/verification.md).

## Regenerate the schematic
```
cd gen && python schgen.py ../altlog.kicad_sch
```
