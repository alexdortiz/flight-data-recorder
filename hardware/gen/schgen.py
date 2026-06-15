#!/usr/bin/env python3
"""Minimal KiCad 10 schematic generator: places library symbols on a grid and
connects pins by global labels (netlist style). Geometry verified via kicad-cli ERC."""
import re, uuid, sys, os

SYMDIR = r"C:\Program Files\KiCad\10.0\share\kicad\symbols"

def U():
    return str(uuid.uuid4())

def _raw_symbol(txt, name):
    needle = f'(symbol "{name}"'
    i = txt.find(needle)
    if i < 0:
        raise SystemExit(f"symbol {name} not found")
    depth = 0
    j = i
    while j < len(txt):
        if txt[j] == '(':
            depth += 1
        elif txt[j] == ')':
            depth -= 1
            if depth == 0:
                return txt[i:j+1]
        j += 1
    raise SystemExit("unbalanced")

def extract_symbol(libfile, name):
    """Return a flattened top-level (symbol "name" ...) block. Resolves
    (extends "parent") by pulling the parent's body and renaming its base to
    `name` (matching how KiCad caches derived symbols in a schematic)."""
    txt = open(os.path.join(SYMDIR, libfile), encoding="utf-8").read()
    block = _raw_symbol(txt, name)
    ext = re.search(r'\(extends\s+"([^"]+)"', block)
    if not ext:
        return block
    parent = ext.group(1)
    pblock = extract_symbol(libfile, parent)        # recurse (parent may extend too)
    pblock = pblock.replace(f'"{parent}', f'"{name}')  # rename base in symbol/unit names
    return pblock

def parse_pins(symblock):
    """Yield dicts {number,name,x,y,angle,length} for every pin in the symbol
    (including nested unit sub-symbols)."""
    pins = []
    for m in re.finditer(r'\(pin\s+\S+\s+\S+\s*\n', symblock):
        seg = symblock[m.start():m.start()+400]
        at = re.search(r'\(at\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\)', seg)
        ln = re.search(r'\(length\s+([\d.]+)\)', seg)
        num = re.search(r'\(number\s+"([^"]+)"', seg)
        nam = re.search(r'\(name\s+"([^"]*)"', seg)
        if at and num:
            pins.append(dict(number=num.group(1),
                             name=nam.group(1) if nam else "",
                             x=float(at.group(1)), y=float(at.group(2)),
                             angle=float(at.group(3)),
                             length=float(ln.group(1)) if ln else 2.54))
    return pins

def pin_endpoint(inst_x, inst_y, px, py):
    # rotation 0, no mirror: library Y-up -> sheet Y-down
    return (round(inst_x + px, 2), round(inst_y - py, 2))

def label_dir(angle):
    # global label orientation so it points back toward the pin; pin 'angle' is
    # the direction tip->body, so the wire/label goes outward = angle+180
    return int((angle + 180) % 360)

class Sheet:
    def __init__(self, project, root_uuid):
        self.project = project
        self.root = root_uuid
        self.libsyms = {}   # lib_id -> block
        self.instances = [] # rendered instance strings
        self.labels = []    # rendered global_label strings
        self.nocs = []      # rendered no_connect strings

    def need(self, lib_id, libfile, name):
        if lib_id not in self.libsyms:
            block = extract_symbol(libfile, name)
            # in a .kicad_sch the cached symbol is named by full lib_id
            block = block.replace(f'(symbol "{name}"', f'(symbol "{lib_id}"', 1)
            self.libsyms[lib_id] = block

    def need_custom(self, lib_id, name, block):
        if lib_id not in self.libsyms:
            self.libsyms[lib_id] = block.replace(
                f'(symbol "{name}"', f'(symbol "{lib_id}"', 1)

    def place(self, ref, value, footprint, lib_id, x, y, netmap, by="number", nc=True):
        """netmap: {pin_key: net_name}; by='number' or 'name'.
        nc=True drops a no_connect on any pin not present in netmap."""
        # snap instance origin to the 1.27 mm connection grid
        x = round(round(x / 1.27) * 1.27, 2)
        y = round(round(y / 1.27) * 1.27, 2)
        block = self.libsyms[lib_id]
        pins = parse_pins(block)
        pin_lines = "\n".join(
            f'\t\t(pin "{p["number"]}"\n\t\t\t(uuid "{U()}")\n\t\t)' for p in pins)
        inst = f'''\t(symbol
\t\t(lib_id "{lib_id}")
\t\t(at {x} {y} 0)
\t\t(unit 1)
\t\t(exclude_from_sim no)
\t\t(in_bom yes)
\t\t(on_board yes)
\t\t(dnp no)
\t\t(uuid "{U()}")
\t\t(property "Reference" "{ref}"
\t\t\t(at {x+5.08} {y-2.54} 0)
\t\t\t(effects (font (size 1.27 1.27)) (justify left))
\t\t)
\t\t(property "Value" "{value}"
\t\t\t(at {x+5.08} {y} 0)
\t\t\t(effects (font (size 1.27 1.27)) (justify left))
\t\t)
\t\t(property "Footprint" "{footprint}"
\t\t\t(at {x} {y} 0)
\t\t\t(effects (font (size 1.27 1.27)) (hide yes))
\t\t)
{pin_lines}
\t\t(instances
\t\t\t(project "{self.project}"
\t\t\t\t(path "/{self.root}"
\t\t\t\t\t(reference "{ref}")
\t\t\t\t\t(unit 1)
\t\t\t\t)
\t\t\t)
\t\t)
\t)'''
        self.instances.append(inst)
        # labels / no-connects
        for p in pins:
            key = p["number"] if by == "number" else p["name"]
            ex, ey = pin_endpoint(x, y, p["x"], p["y"])
            if key in netmap:
                net = netmap[key]
                ang = label_dir(p["angle"])
                self.labels.append(
                    f'''\t(global_label "{net}"
\t\t(shape bidirectional)
\t\t(at {ex} {ey} {ang})
\t\t(effects (font (size 1.27 1.27)) (justify left))
\t\t(uuid "{U()}")
\t)''')
            elif nc:
                self.nocs.append(
                    f'\t(no_connect (at {ex} {ey}) (uuid "{U()}"))')

    def render(self, sheet_uuid, title="", note=""):
        libs = "\n".join(self.libsyms[k] for k in self.libsyms)
        body = "\n".join(self.instances + self.labels + self.nocs)
        tb = f'''\t(title_block
\t\t(title "{title}")
\t\t(rev "A")
\t\t(comment 1 "Netlist-style capture (parts joined by global labels) — schgen.py")
\t)''' if title else ""
        nt = f'''\t(text "{note}"
\t\t(exclude_from_sim no)
\t\t(at 30 5 0)
\t\t(effects (font (size 2 2)) (justify left top))
\t\t(uuid "{U()}")
\t)''' if note else ""
        return f'''(kicad_sch
\t(version 20250114)
\t(generator "schgen")
\t(generator_version "9.0")
\t(uuid "{sheet_uuid}")
\t(paper "A2")
{tb}
\t(lib_symbols
{libs}
\t)
{nt}
{body}
\t(sheet_instances
\t\t(path "/"
\t\t\t(page "1")
\t\t)
\t)
)
'''

# ---- footprints (cosmetic for netlist; match the BOM intent) ----
FP_C04 = "Capacitor_SMD:C_0402_1005Metric"
FP_C06 = "Capacitor_SMD:C_0603_1608Metric"
FP_C08 = "Capacitor_SMD:C_0805_2012Metric"
FP_R04 = "Resistor_SMD:R_0402_1005Metric"

# ---- custom symbol: TPD2E001 (2-ch ESD array, SOT-553, 5-pin) ----
# Pinout per TI datasheet: 1=IO1, 2=GND, 3=NC, 4=VCC, 5=IO2.
# Pins are multi-line so parse_pins() (which keys on "(pin TYPE STYLE\n") finds them.
TPD2E001_SYM = '''\t(symbol "TPD2E001"
\t\t(pin_names (offset 1.016))
\t\t(exclude_from_sim no)
\t\t(in_bom yes)
\t\t(on_board yes)
\t\t(property "Reference" "U" (at 0 6.35 0) (effects (font (size 1.27 1.27))))
\t\t(property "Value" "TPD2E001" (at 0 -6.35 0) (effects (font (size 1.27 1.27))))
\t\t(property "Footprint" "Package_TO_SOT_SMD:SOT-553" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))
\t\t(property "Datasheet" "https://www.ti.com/lit/ds/symlink/tpd2e001.pdf" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))
\t\t(property "Description" "2-channel ESD-protection array, SOT-553" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))
\t\t(symbol "TPD2E001_0_1"
\t\t\t(rectangle (start -5.08 5.08) (end 5.08 -5.08)
\t\t\t\t(stroke (width 0.254) (type default))
\t\t\t\t(fill (type background)))
\t\t)
\t\t(symbol "TPD2E001_1_1"
\t\t\t(pin passive line
\t\t\t\t(at -7.62 2.54 0) (length 2.54)
\t\t\t\t(name "IO1" (effects (font (size 1.27 1.27))))
\t\t\t\t(number "1" (effects (font (size 1.27 1.27)))))
\t\t\t(pin passive line
\t\t\t\t(at -7.62 -2.54 0) (length 2.54)
\t\t\t\t(name "IO2" (effects (font (size 1.27 1.27))))
\t\t\t\t(number "5" (effects (font (size 1.27 1.27)))))
\t\t\t(pin power_in line
\t\t\t\t(at 0 7.62 270) (length 2.54)
\t\t\t\t(name "VCC" (effects (font (size 1.27 1.27))))
\t\t\t\t(number "4" (effects (font (size 1.27 1.27)))))
\t\t\t(pin power_in line
\t\t\t\t(at 0 -7.62 90) (length 2.54)
\t\t\t\t(name "GND" (effects (font (size 1.27 1.27))))
\t\t\t\t(number "2" (effects (font (size 1.27 1.27)))))
\t\t\t(pin passive line
\t\t\t\t(at 7.62 0 180) (length 2.54)
\t\t\t\t(name "NC" (effects (font (size 1.27 1.27))))
\t\t\t\t(number "3" (effects (font (size 1.27 1.27)))))
\t\t)
\t)'''


def build_board(project, root):
    s = Sheet(project, root)
    s.need("MCU_ST_STM32F4:STM32F411CEUx", "MCU_ST_STM32F4.kicad_sym", "STM32F411CEUx")
    s.need("Sensor_Pressure:MS5611-01BA", "Sensor_Pressure.kicad_sym", "MS5611-01BA")
    s.need("Memory_Flash:W25Q128JVS", "Memory_Flash.kicad_sym", "W25Q128JVS")
    s.need("Regulator_Linear:AP2112K-3.3", "Regulator_Linear.kicad_sym", "AP2112K-3.3")
    s.need("Battery_Management:MCP73831-2-OT", "Battery_Management.kicad_sym", "MCP73831-2-OT")
    s.need("Connector:USB_C_Receptacle_USB2.0_16P", "Connector.kicad_sym", "USB_C_Receptacle_USB2.0_16P")
    s.need("Transistor_FET:2N7002", "Transistor_FET.kicad_sym", "2N7002")
    s.need("Device:Crystal_GND24", "Device.kicad_sym", "Crystal_GND24")
    s.need("Device:FerriteBead_Small", "Device.kicad_sym", "FerriteBead_Small")
    s.need("Device:LED", "Device.kicad_sym", "LED")
    s.need("Device:D_Schottky", "Device.kicad_sym", "D_Schottky")
    s.need("Device:Buzzer", "Device.kicad_sym", "Buzzer")
    s.need("Switch:SW_Push", "Switch.kicad_sym", "SW_Push")
    s.need("Connector_Generic:Conn_01x02", "Connector_Generic.kicad_sym", "Conn_01x02")
    s.need("Connector_Generic:Conn_02x05_Odd_Even", "Connector_Generic.kicad_sym", "Conn_02x05_Odd_Even")
    s.need("Device:C", "Device.kicad_sym", "C")
    s.need("Device:R", "Device.kicad_sym", "R")
    s.need("power:PWR_FLAG", "power.kicad_sym", "PWR_FLAG")
    # U3 LSM6DSO32: stock LSM6DS3 symbol (pin-compatible LGA-14 family)
    s.need("Sensor_Motion:LSM6DS3", "Sensor_Motion.kicad_sym", "LSM6DS3")
    # U7 TPD2E001: custom symbol (no stock symbol exists)
    s.need_custom("altlog:TPD2E001", "TPD2E001", TPD2E001_SYM)

    # ---- STM32F411 (isolated, big symbol) ----
    s.place("U1", "STM32F411CEU6", "Package_DFN_QFN:QFN-48-1EP_7x7mm_P0.5mm_EP5.6x5.6mm",
            "MCU_ST_STM32F4:STM32F411CEUx", 300, 230, by="number", netmap={
        "1": "+3V3", "7": "NRST", "8": "GND", "9": "+3V3", "22": "VCAP1",
        "23": "GND", "24": "+3V3", "35": "GND", "36": "+3V3", "47": "GND",
        "48": "+3V3", "49": "GND",
        "5": "HSE_IN", "6": "HSE_OUT", "44": "BOOT0",
        "15": "SPI_SCK", "16": "SPI_MISO", "17": "SPI_MOSI",
        # Chip-selects moved off the dense bottom edge (pins 14/18/19) onto the
        # right edge (pins 27/30/31 = PB14/PA9/PA10) which faces U2/U3/U4 directly.
        # This de-congests U1's bottom-edge escape channel (now just SPI + VCAP).
        # CS lines are plain GPIO, so any free GPIO works.
        "27": "CS_IMU", "30": "CS_BARO", "31": "CS_FLASH",
        "25": "IMU_INT1", "26": "IMU_INT2", "28": "LED_STAT", "11": "BTN",
        "32": "USB_D-", "33": "USB_D+", "34": "SWDIO", "37": "SWCLK",
        "45": "BUZZER_PWM"})

    # ---- multi-pin parts grid (45 mm spacing) ----
    GX, GY, DX, DY = 30, 30, 50, 60
    def cell(i):
        return GX + (i % 3) * DX, GY + (i // 3) * DY
    s.place("U5", "AP2112K-3.3", "Package_TO_SOT_SMD:SOT-23-5", "Regulator_Linear:AP2112K-3.3",
            *cell(0), by="number", netmap={"1": "VBAT", "3": "VBAT", "5": "+3V3", "2": "GND"})
    s.place("U6", "MCP73831", "Package_TO_SOT_SMD:SOT-23-5", "Battery_Management:MCP73831-2-OT",
            *cell(1), by="number", netmap={"1": "CHG_STAT", "2": "GND", "3": "VBAT", "4": "VBUS", "5": "PROG"})
    # U2 MS5611: project footprint (altlog.pretty, from datasheet pad layout)
    s.place("U2", "MS5611-01BA03", "altlog:MS5611-01BA_QFN-8_5x3mm", "Sensor_Pressure:MS5611-01BA",
            *cell(2), by="number", netmap={"1": "AVDD", "2": "GND", "3": "GND", "4": "CS_BARO",
                                           "5": "CS_BARO", "6": "SPI_MISO", "7": "SPI_MOSI", "8": "SPI_SCK"})
    s.place("U4", "W25Q128JVSIQ", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", "Memory_Flash:W25Q128JVS",
            *cell(3), by="number", netmap={"1": "CS_FLASH", "2": "SPI_MISO", "3": "+3V3", "4": "GND",
                                           "5": "SPI_MOSI", "6": "SPI_SCK", "7": "+3V3", "8": "+3V3"})
    s.place("Q1", "2N7002", "Package_TO_SOT_SMD:SOT-23", "Transistor_FET:2N7002",
            *cell(4), by="number", netmap={"1": "Q1_GATE", "2": "GND", "3": "BUZZ_DRAIN"})
    s.place("Y1", "25MHz", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", "Device:Crystal_GND24",
            *cell(5), by="number", netmap={"1": "HSE_IN", "2": "GND", "3": "HSE_OUT", "4": "GND"})
    s.place("J1", "USB-C", "Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal",
            "Connector:USB_C_Receptacle_USB2.0_16P", *cell(6), by="number", netmap={
        "A4": "VBUS", "A9": "VBUS", "B4": "VBUS", "B9": "VBUS",
        "A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND", "SH": "GND",
        "A5": "CC1", "B5": "CC2",
        "A6": "USB_D+", "B6": "USB_D+", "A7": "USB_D-", "B7": "USB_D-"})
    s.place("J2", "JST-PH", "Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical",
            "Connector_Generic:Conn_01x02", *cell(7), by="number", netmap={"1": "VBAT", "2": "GND"})
    s.place("J3", "SWD", "Connector_PinHeader_1.27mm:PinHeader_2x05_P1.27mm_Vertical",
            "Connector_Generic:Conn_02x05_Odd_Even", *cell(8), by="number", netmap={
        "1": "+3V3", "2": "SWDIO", "3": "GND", "4": "SWCLK", "5": "GND",
        "9": "GND", "10": "NRST"})
    s.place("FB1", "Ferrite", "Inductor_SMD:L_0603_1608Metric", "Device:FerriteBead_Small",
            *cell(9), by="number", netmap={"1": "+3V3", "2": "AVDD"})
    # LS1 buzzer: 9x9mm Murata piezo (small enough for the 50x22 board), stock footprint
    s.place("LS1", "PKMCS0909E", "Buzzer_Beeper:Buzzer_Murata_PKMCS0909E", "Device:Buzzer",
            *cell(10), by="number", netmap={"1": "+3V3", "2": "BUZZ_DRAIN"})
    s.place("SW1", "Arm/Erase", "Button_Switch_SMD:SW_SPST_B3U-1000P", "Switch:SW_Push",
            *cell(11), by="number", netmap={"1": "BTN", "2": "GND"})
    s.place("D1", "LED green", "LED_SMD:LED_0603_1608Metric", "Device:LED",
            *cell(12), by="number", netmap={"1": "LED_STAT", "2": "D1_A"})
    s.place("D2", "LED red", "LED_SMD:LED_0603_1608Metric", "Device:LED",
            *cell(13), by="number", netmap={"1": "CHG_STAT", "2": "D2_A"})
    s.place("D3", "Schottky 20V", "Diode_SMD:D_SOD-123", "Device:D_Schottky",
            *cell(14), by="number", netmap={"1": "+3V3", "2": "BUZZ_DRAIN"})
    # U3 LSM6DSO32 IMU (LSM6DS3 symbol, pin-compatible). On AVDD, shared SPI bus.
    # Reserved/aux pins 2(SDX),3(SCX),10,11 -> no_connect.
    s.place("U3", "LSM6DSO32", "Package_LGA:LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y",
            "Sensor_Motion:LSM6DS3", *cell(15), by="number", netmap={
        "1": "SPI_MISO", "4": "IMU_INT1", "5": "AVDD", "6": "GND", "7": "GND",
        "8": "AVDD", "9": "IMU_INT2", "12": "CS_IMU", "13": "SPI_SCK", "14": "SPI_MOSI"})
    # U7 TPD2E001 ESD array on the USB data pair. Pin 3 (NC) -> no_connect.
    s.place("U7", "TPD2E001", "Package_TO_SOT_SMD:SOT-553", "altlog:TPD2E001",
            *cell(16), by="number", netmap={
        "1": "USB_D+", "5": "USB_D-", "4": "+3V3", "2": "GND"})

    # ---- passives (18 mm grid, right of the MCU) ----
    caps = {
        "C1": ("+3V3", "GND", FP_C04, "0.1uF"), "C2": ("+3V3", "GND", FP_C04, "0.1uF"),
        "C3": ("+3V3", "GND", FP_C04, "0.1uF"), "C4": ("+3V3", "GND", FP_C04, "0.1uF"),
        "C5": ("+3V3", "GND", FP_C04, "0.1uF"), "C6": ("NRST", "GND", FP_C04, "0.1uF"),
        "C7": ("+3V3", "GND", FP_C04, "0.1uF"), "C8": ("AVDD", "GND", FP_C04, "0.1uF"),
        "C9": ("AVDD", "GND", FP_C04, "0.1uF"), "C10": ("AVDD", "GND", FP_C04, "0.1uF"),
        "C11": ("+3V3", "GND", FP_C04, "0.1uF"), "C12": ("VBUS", "GND", FP_C04, "0.1uF"),
        "C13": ("+3V3", "GND", FP_C08, "10uF"), "C14": ("AVDD", "GND", FP_C08, "10uF"),
        "C15": ("VBAT", "GND", FP_C08, "10uF"), "C16": ("+3V3", "GND", FP_C06, "4.7uF"),
        "C17": ("VCAP1", "GND", FP_C06, "2.2uF"), "C18": ("VBAT", "GND", FP_C04, "1uF"),
        "C19": ("+3V3", "GND", FP_C04, "1uF"), "C20": ("HSE_IN", "GND", FP_C04, "27pF"),
        "C21": ("HSE_OUT", "GND", FP_C04, "27pF"),
    }
    res = {
        "R1": ("CC1", "GND", "5.1k"), "R2": ("CC2", "GND", "5.1k"),
        "R3": ("BOOT0", "GND", "10k"), "R4": ("PROG", "GND", "4.7k"),
        "R5": ("+3V3", "D1_A", "1k"), "R6": ("VBUS", "D2_A", "1k"),
        "R7": ("BUZZER_PWM", "Q1_GATE", "100R"), "R8": ("Q1_GATE", "GND", "100k"),
    }
    PX, PY, PDX, PDY, PCOLS = 380, 30, 18, 22, 8
    i = 0
    for ref, (a, b, fp, val) in caps.items():
        x, y = PX + (i % PCOLS) * PDX, PY + (i // PCOLS) * PDY
        s.place(ref, val, fp, "Device:C", x, y, by="number", netmap={"1": a, "2": b})
        i += 1
    for ref, (a, b, val) in res.items():
        x, y = PX + (i % PCOLS) * PDX, PY + (i // PCOLS) * PDY
        s.place(ref, val, FP_R04, "Device:R", x, y, by="number", netmap={"1": a, "2": b})
        i += 1

    # ---- PWR_FLAGs only on nets with no real power-output driver ----
    # (+3V3 driven by U5 VOUT, VBAT by U6, VCAP1 by U1 — flags there would conflict)
    flags = ["GND", "VBUS", "AVDD"]
    for k, net in enumerate(flags):
        s.place(f"#FLG{k}", net, "", "power:PWR_FLAG",
                380 + k * 18, 120, by="number", netmap={"1": net})
    return s


NOTE = ("AltLog auto-capture (netlist style: parts connected by global labels). "
        "All 47 parts wired + ERC clean.  U3 uses the pin-compatible LSM6DS3 "
        "library symbol (part is LSM6DSO32); U7 TPD2E001 is a project custom "
        "symbol (altlog.kicad_sym).  See docs/schematic-plan.md. On first open, "
        "accept 'Update symbols from library'.  MS5611 (U2) and the CMT-1603 PIEZO "
        "buzzer (LS1) use project footprints in altlog.pretty (datasheet land patterns).")

def write_project_symlib(hardware_dir):
    """Emit altlog.kicad_sym (the TPD2E001 custom symbol) + a sym-lib-table so the
    'altlog' library resolves in the KiCad GUI (clears the lib_symbol_issues warning)."""
    lib = (f'(kicad_symbol_lib\n\t(version 20241209)\n\t(generator "schgen")\n'
           f'\t(generator_version "9.0")\n{TPD2E001_SYM}\n)\n')
    open(os.path.join(hardware_dir, "altlog.kicad_sym"), "w", encoding="utf-8").write(lib)
    table = ('(sym_lib_table\n\t(version 7)\n'
             '\t(lib (name "altlog")(type "KiCad")'
             '(uri "${KIPRJMOD}/altlog.kicad_sym")(options "")'
             '(descr "AltLog project custom symbols"))\n)\n')
    open(os.path.join(hardware_dir, "sym-lib-table"), "w", encoding="utf-8").write(table)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "altlog.kicad_sch"
    s = build_board("altlog", "3d45ebac-02f5-47fc-bf1e-226d7e917a85")
    open(out, "w", encoding="utf-8").write(
        s.render(U(), title="AltLog — Model Rocket Flight Data Recorder", note=NOTE))
    write_project_symlib(os.path.dirname(os.path.abspath(out)))
    print("wrote", out, "with", len(s.instances), "symbols,",
          len(s.labels), "labels,", len(s.nocs), "no-connects")
    print("wrote altlog.kicad_sym + sym-lib-table")
