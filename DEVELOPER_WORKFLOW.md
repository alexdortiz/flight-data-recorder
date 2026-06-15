# DEVELOPER_WORKFLOW

How to do future work on AltLog. Commands assume **Git Bash** on Windows; paths
are absolute where KiCad is involved. Working dir = repo root unless noted.

## 0. Environment
- **KiCad 10.0.3** installed at `C:\Program Files\KiCad\10.0\`.
- `kicad-cli` → `C:\Program Files\KiCad\10.0\bin\kicad-cli.exe`.
- **Python 3.11** on PATH (stdlib only; no venv, no pip installs needed).
- pcb-design skill + scripts at `~/.cursor/skills/pcb-design/`.
- No build system, no package manager, no tests framework — this is an EDA repo.

Convenience (optional): `alias kcli='/c/Program Files/KiCad/10.0/bin/kicad-cli.exe'`

## 1. Regenerate the schematic (primary "build")
The schematic is **generated** — edit `hardware/gen/schgen.py`, never the
`.kicad_sch` directly.
```bash
cd hardware/gen
python schgen.py ../altlog.kicad_sch       # writes the schematic
```
The generator prints e.g. `wrote ../altlog.kicad_sch with N symbols, … labels, … no-connects`.

## 2. Verify the schematic (ERC) — the main check
```bash
KCLI="/c/Program Files/KiCad/10.0/bin/kicad-cli.exe"
"$KCLI" sch erc --exit-code-violations -o /tmp/erc.rpt hardware/altlog.kicad_sch
echo "errors: $(grep -c '; error' /tmp/erc.rpt)  warnings: $(grep -c '; warning' /tmp/erc.rpt)"
grep -oE '^\[[a-z_]+\]' /tmp/erc.rpt | sort | uniq -c     # warning/error breakdown
```
**Target: 0 errors.** Known-benign warnings are catalogued in CURRENT_STATE §3.
`--exit-code-violations` makes the CLI exit non-zero if any violation exists.

## 3. Inspect connectivity (netlist) — confirm nets are right
```bash
"$KCLI" sch export netlist -o /tmp/altlog.net hardware/altlog.kicad_sch
# then grep the .net for a net's members, e.g. SPI_SCK / +3V3 / GND
```
Use this to confirm a net has exactly the pins it should (e.g. SPI bus = MCU +
each sensor + flash).

## 4. Validate the BOM
```bash
python ~/.cursor/skills/pcb-design/scripts/validate_bom.py bom/altlog-bom.csv
# OK: BOM valid (47 parts, total $27.55, 0 warning(s))
```
Run after any BOM edit. **Quote** any cell containing commas (multi-designator
lines). Never invent Digi-Key part #s (validator enforces the integrity rule).

## 5. Trace-width calc (for layout)
```bash
python ~/.cursor/skills/pcb-design/scripts/trace_width.py --current 0.5 --layer both
```

## 5b. Regenerate project footprints / read a datasheet drawing
Custom footprints (MS5611 only; the buzzer now uses a stock footprint) live in `hardware/altlog.pretty/` and
are produced by `gen/genfp.py`:
```bash
cd hardware/gen && python genfp.py          # writes ../altlog.pretty/*.kicad_mod
"$KCLI" fp export svg --output /tmp/fp hardware/altlog.pretty   # verify they parse
```
To get land-pattern dimensions from a datasheet PDF (text/images aren't directly
readable; `pdftoppm` is absent, distributor HTML 403s):
```bash
python -m pip install pymupdf pypdf        # one-time
# WebFetch the PDF (it saves a local copy under .../tool-results/*.pdf), then:
python - <<'PY'
import fitz                                 # pymupdf
d=fitz.open("saved.pdf")
d[PAGE].get_pixmap(dpi=400).save("page.png")  # then Read page.png visually
PY
```

## 6. Resolve KiCad symbol/footprint names (when adding parts)
```bash
D="/c/Program Files/KiCad/10.0/share/kicad/symbols"
grep -oE '\(symbol "PARTNAME[^"]*"' "$D/SomeLib.kicad_sym"     # find a symbol
# footprints:
ls "/c/Program Files/KiCad/10.0/share/kicad/footprints/SomeLib.pretty/" | grep -i NAME
```
Get a symbol's pin map quickly (used to build `netmap`s):
```bash
cd hardware/gen && python - <<'PY'
import schgen
b = schgen.extract_symbol("Device.kicad_sym", "R")   # (libfile, symbol name)
for p in schgen.parse_pins(b): print(p["number"], p["name"], p["x"], p["y"], p["angle"])
PY
```

## 6b. PCB scaffold (one-time) — already done
`hardware/altlog.kicad_pcb` was created once by `gen/genpcb.py` (4-layer, 50×22 mm
rounded outline, 2× M2 holes). It is **GUI-owned now** — `genpcb.py` refuses to
overwrite an existing board. Verify it still parses any time with:
```bash
"$KCLI" pcb drc --exit-code-violations hardware/altlog.kicad_pcb     # expect 0
"$KCLI" pcb render --output /tmp/b.png --side top hardware/altlog.kicad_pcb  # visual
```
Layer IDs in the file: F.Cu=0, In1.Cu=4, In2.Cu=6, B.Cu=2 (KiCad-10 numbering).

## 6c. Autoroute with Freerouting (headless — works, no GUI)
Full pipeline (done once; re-runnable). `KPY="/c/Program Files/KiCad/10.0/bin/python.exe"`,
`JAVA=~/.tools/freerouting/jre25/jdk-25.0.3+9-jre/bin/java.exe`,
`JAR=~/.tools/freerouting/freerouting-2.2.4.jar`.
```bash
# 1. fill zones (so GND/+3V3 export as PLANES) + export DSN
"$KPY" -c "import pcbnew;b=pcbnew.LoadBoard('altlog.kicad_pcb');pcbnew.ZONE_FILLER(b).Fill(b.Zones());pcbnew.SaveBoard('altlog.kicad_pcb',b);pcbnew.ExportSpecctraDSN(b,'altlog.dsn')"
# 2. autoroute (run_in_background; ~2-5 min). Routes signals + power fan-out vias.
"$JAVA" -jar "$JAR" -de altlog.dsn -do altlog.ses -mp 20
# 3. import routes + refill + save
"$KPY" -c "import pcbnew;b=pcbnew.LoadBoard('altlog.kicad_pcb');pcbnew.ImportSpecctraSES(b,'altlog.ses');pcbnew.ZONE_FILLER(b).Fill(b.Zones());pcbnew.SaveBoard('altlog.kicad_pcb',b)"
# 4. DRC
"$KCLI" pcb drc -o /tmp/d.rpt altlog.kicad_pcb; grep -iE "Found .* unconnected" /tmp/d.rpt
```
**Lessons:** route with **solid inner planes only** (GND In1, +3V3 In2) — Freerouting
fans power pads out to them with vias. `--help`/no -do launches the GUI; always pass
`-de`/`-do`.

**Clearance is the highest-leverage knob (2026-06-14).** The net-class clearance was
0.2 mm, which is *wider than the pad-to-pad gap of the fine-pitch parts* (LSM6DSO32
LGA-14 P0.5 = 0.15 mm gap; TPD2E001 SOT-553). That (a) flagged every adjacent-pad
pair as a clearance violation and (b) **blocked Freerouting from fanning tracks into
those pads**. Setting all three net classes to **0.127 mm (5 mil)** in
`altlog.kicad_pro` (cheap at JLCPCB) cleared all 15 clearance violations *and*
dropped unrouted signals ~10 → 4. Sanity-check clearance vs. the tightest footprint
pitch before blaming the router.

**De-fragment inner planes via zone settings, not extra copper.** Via antipads slice
In1/In2 into islands (false "unconnected"). Clean fix (adds no copper): per-zone
**clearance 0.127, min thickness 0.1 mm, thermal gap 0.3, island-removal = ALWAYS**,
then refill — thin necks survive and merge islands (+3V3 6→1). Do NOT chase islands
with scattered stitching vias headlessly; it reliably creates `hole_to_hole`,
`via_dangling`, `holes_co_located`, and shorts in dense areas. Stitch the few genuine
orphan pads in the **GUI** ("Add Free Via").

**Freerouting is deterministic here.** 20- and 100-pass runs gave the identical score
(984) and the same 4 unrouted nets — they are **placement / pin-assignment limited**
(e.g. C17 VCAP cap 13 mm from U1.22; CS/BUZZER lines cross-board), not spacing-bound.
Fix by reassigning those STM32 GPIOs in `schgen.py` to nearer pins and/or moving the
caps adjacent to their pins, then re-route — or finish in the GUI. `gen/finish_planes.py`
holds reusable collision-checked GND-grid / +3V3-MST stitching logic (experimental;
the shipped board is a pure autoroute + zone-tuning).

## 7. PCB layout, DRC, Gerbers (Step 3 & 5 — GUI)
Some steps are **GUI-only**. In KiCad:
1. Open `hardware/altlog.kicad_pro` → Schematic Editor → accept *Update symbols
   from library* (clears symbol-cache warnings) → **Tools ▸ Annotate** →
   **Tools ▸ Assign Footprints** → **ERC** = 0.
2. Open PCB Editor → **Update PCB from Schematic** → place + route per
   `docs/layout-plan.md` (4-layer: Sig/GND/PWR/Sig; net classes preset).
3. DRC to zero:
   ```bash
   "$KCLI" pcb drc --exit-code-violations hardware/altlog.kicad_pcb
   ```
4. Export: **File ▸ Plot** (Gerbers) + **Generate Drill Files**, or
   `"$KCLI" pcb export gerbers/drill/pos …`. Zip → upload to JLCPCB/PCBWay.

## 8. Common troubleshooting
| Symptom | Cause | Fix |
|---------|-------|-----|
| ERC shows `Pin N [???, ?]` at instance origin | symbol cached under bare name | cache must use full lib_id (`Lib:Name`); `schgen.need()` handles this |
| Pins won't connect / `endpoint_off_grid` | instance origin off 1.27 mm grid | `place()` snaps to 1.27 mm — keep custom symbol pins on grid too |
| `lib_symbol_mismatch` | flattened `extends` symbol ≠ library | accept *Update symbols from library* in GUI, or `kicad-cli sch upgrade` |
| `power_pin_not_driven` | source net has no power-output pin | add a `PWR_FLAG` for that net in `build_board()` (already on GND/VBUS/AVDD) |
| `footprint_link_issues` | footprint name not in installed libs | use a name verified to exist (DEVELOPER_WORKFLOW §6) |
| Generator can't find a symbol | wrong libfile/name, or it `extends` a parent | `extract_symbol` auto-resolves `extends`; check the parent exists in same lib |
| PDF datasheet won't read | no `pdftoppm`/PDF libs installed | use HTML sources / web-search snippets instead |

## 9. Definition of done (per step)
- **Schematic**: `kicad-cli sch erc` → 0 errors; every symbol has a footprint.
- **BOM**: `validate_bom.py` → 0 warnings; refs match schematic.
- **PCB**: DRC → 0 errors; all nets routed; power widths per plan.
- After **any** change: re-run the relevant check **and update CURRENT_STATE.md**.
