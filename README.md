# AltLog — Model-Rocket Flight Data Recorder

A 4-layer mixed-signal PCB that records a model rocket's full flight — barometric
altitude and 6-axis motion logged at high rate to onboard flash — powered by a
1S LiPo with USB-C charging and data offload, sized to fit a standard body tube.

![AltLog top side render](hardware/render_top_silk.png)

> **Status: design complete and fab-ready.** Schematic captured (ERC-clean), 4-layer
> board fully routed (DRC-clean, 0 unconnected), BOM validated, and the manufacturing
> package (Gerbers / drill / centroid) exported. **Not yet fabricated, assembled, or
> flown** — the build, bring-up, and flight-test phase is the next milestone (see
> [Roadmap](#roadmap)). I've kept this README honest about what is and isn't done.

---

## What it is

| | |
|---|---|
| **MCU** | STM32F411 (UFQFPN-48), USB FS, 25 MHz HSE for USB |
| **Sensors** | MS5611 barometer (~50 Hz) + LSM6DSO32 IMU (±32 g, ~200–500 Hz) |
| **Storage** | W25Q128 16 MB SPI NOR flash |
| **Power** | 1S LiPo → AP2112K-3.3 LDO; USB-C charging via MCP73831; TPD2E001 ESD on D± |
| **Bus** | Shared SPI1 (MCU + baro + IMU + flash), per-device chip-selects |
| **UI** | Status LEDs, arm/erase button, piezo buzzer |
| **Board** | 57 × 27 mm, 4-layer (Sig / GND / +3V3 / Sig), 1.6 mm, ~$28 BOM |

**Power architecture:** a single `+3V3` rail from the LDO, with a quiet sensor rail
(`AVDD`) ferrite-isolated from digital switching noise — the kind of mixed-signal
partitioning that keeps the barometer and IMU clean.

```
USB-C ──VBUS──► MCP73831 charger ──► 1S LiPo ──VBAT──► AP2112K LDO ──► +3V3 ──┬──► STM32F411
  │  D±                                                                        │     │ SPI1
 TPD2E001 ESD ───────────────────────────────────────────► STM32 USB          │     ├─► MS5611  (on AVDD)
                                            +3V3 ──ferrite──► AVDD ─────────────┘     ├─► LSM6DSO32 (on AVDD)
                                                                                      └─► W25Q128
```

## Why this project

A portfolio piece aimed at hardware internships, chosen to exercise the parts of PCB
design that actually come up on the job:

- **Mixed-signal layout** — a quiet analog sensor rail beside digital SPI and USB buses.
- **Power integrity** — LDO vs. buck reasoning, decoupling per pin, ferrite-isolated AVDD.
- **Manufacturability** — DRC-clean to a cheap JLCPCB 4-layer spec, real fab output.
- **Real constraints** — high-g launch, vibration, and a body-tube form factor.
- **A complete loop** — requirements → schematic → layout → DRC → fab package (and, next,
  assembly → bring-up → flight).

Design rationale and the key tradeoffs are written up in
[docs/design-tradeoffs.md](docs/design-tradeoffs.md), with the full requirements and
power budget in [docs/design-intent.md](docs/design-intent.md).

## How this was built — AI-augmented, human-directed

I built AltLog with AI assistants (Claude) as a co-engineer, and I'm documenting that
openly because it reflects how I actually work — not as a disclaimer.

**I was the engineer-of-record.** I set the requirements and power budget, selected the
parts and read their datasheets, decided the architecture, stackup, and floorplan, and
verified every result (ERC, DRC, netlist, BOM).

**AI accelerated the execution** under my direction and review:
- a **Python schematic generator** ([`hardware/gen/schgen.py`](hardware/gen/)) that builds
  the schematic programmatically instead of by hand,
- datasheet-accurate **custom footprints**,
- **DRC / clearance debugging** and **routing** assistance.

Where automated output was wrong, I caught and corrected it — e.g. diagnosing that the
net-class clearance was wider than the fine-pitch pad gaps (which both flagged false
violations *and* blocked the router), de-fragmenting the inner planes, and finishing the
last congested SPI escape by hand. The decisions, the verification, and the understanding
are mine; I can walk through any net, footprint, or tradeoff on this board and explain
why it's there.

## Repository layout

```
flight-data-recorder/
├── README.md                  ← this file
├── docs/
│   ├── design-intent.md       ← requirements, power budget, block diagram
│   ├── design-tradeoffs.md    ← the decisions and why I made them
│   ├── schematic-plan.md      ← net dictionary + STM32 pin map
│   ├── layout-plan.md         ← stackup, floorplan, trace widths, DRC checklist
│   └── verification.md        ← cross-checks and ratings
├── hardware/
│   ├── altlog.kicad_pro/_sch/_pcb   ← KiCad 10 project (DRC-clean, fully routed)
│   ├── altlog.kicad_sym, altlog.pretty/   ← custom symbol + footprints
│   ├── gen/                   ← Python generators (schematic, footprints, placement)
│   ├── fab/                   ← Gerbers, drill, centroid (manufacturing package)
│   └── render_top_silk.png    ← 3D render
├── bom/altlog-bom.csv         ← validated BOM (~$28)
├── firmware/                  ← logging firmware (next phase)
└── DEVELOPER_WORKFLOW.md      ← reproducible build/verify commands
```

## Roadmap

- [x] Requirements + part selection + power budget
- [x] Schematic capture, ERC-clean
- [x] 4-layer layout, DRC-clean, fully routed
- [x] Silkscreen polish + 3D render
- [x] Manufacturing package (Gerbers / drill / centroid) exported
- [ ] Fabricate (JLCPCB) + assemble (hot-plate / hot-air reflow)
- [ ] Bring-up firmware: read each sensor, log to flash, offload over USB
- [ ] Ground tests + first flight; recover and plot a real altitude-vs-time curve
- [ ] Writeup: assembly photos, scope/logic-analyzer captures, flight data

## License

[MIT](LICENSE) — hardware and code free to reuse with attribution.
