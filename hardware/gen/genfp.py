#!/usr/bin/env python3
"""Generate the two project-specific KiCad footprints that have no stock land
pattern, with dimensions read directly from the manufacturer datasheets:

  MS5611-01BA  QFN-8 5.0x3.0mm  (TE datasheet 'RECOMMENDED PAD LAYOUT', 09/2015)
    pads 1.1(X) x 0.6(Y) mm; columns X=+/-1.1 (pitch 2.2); rows Y=+/-1.875,+/-0.625
    (pitch 1.25); CCW numbering, pin 1 top-left.
  CMT-1603-SMT  piezo buzzer 16x16mm  (CUI datasheet 'RECOMMENDED PCB LAYOUT')
    2 pads 5.7(X) x 4.3(Y) mm at X=+/-4.8 (pitch 9.6).

Writes into ../altlog.pretty/. Run: python genfp.py
"""
import os, uuid

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "altlog.pretty")
U = lambda: str(uuid.uuid4())

def pad(num, x, y, w, h, shape="roundrect"):
    extra = '\n\t\t(roundrect_rratio 0.25)' if shape == "roundrect" else ''
    return (f'\t(pad "{num}" smd {shape}\n\t\t(at {x} {y})\n\t\t(size {w} {h})\n'
            f'\t\t(layers "F.Cu" "F.Paste" "F.Mask"){extra}\n\t\t(uuid "{U()}")\n\t)')

def line(x1, y1, x2, y2, layer, width=0.12):
    return (f'\t(fp_line\n\t\t(start {x1} {y1})\n\t\t(end {x2} {y2})\n'
            f'\t\t(stroke\n\t\t\t(width {width})\n\t\t\t(type solid)\n\t\t)\n'
            f'\t\t(layer "{layer}")\n\t\t(uuid "{U()}")\n\t)')

def rect(x0, y0, x1, y1, layer, width=0.12):
    return "\n".join([line(x0, y0, x1, y0, layer, width), line(x1, y0, x1, y1, layer, width),
                      line(x1, y1, x0, y1, layer, width), line(x0, y1, x0, y0, layer, width)])

def circle(cx, cy, r, layer, width=0.12):
    return (f'\t(fp_circle\n\t\t(center {cx} {cy})\n\t\t(end {cx + r} {cy})\n'
            f'\t\t(stroke\n\t\t\t(width {width})\n\t\t\t(type solid)\n\t\t)\n'
            f'\t\t(fill no)\n\t\t(layer "{layer}")\n\t\t(uuid "{U()}")\n\t)')

def footprint(name, descr, tags, body, parts):
    head = (f'(footprint "{name}"\n\t(version 20240108)\n\t(generator "genfp")\n'
            f'\t(generator_version "9.0")\n\t(layer "F.Cu")\n\t(descr "{descr}")\n'
            f'\t(tags "{tags}")\n\t(attr smd)\n')
    refs = (f'\t(fp_text reference "REF**"\n\t\t(at 0 {-body-1.2} 0)\n\t\t(layer "F.SilkS")\n'
            f'\t\t(uuid "{U()}")\n\t\t(effects\n\t\t\t(font\n\t\t\t\t(size 1 1)\n'
            f'\t\t\t\t(thickness 0.15)\n\t\t\t)\n\t\t)\n\t)\n'
            f'\t(fp_text value "{name}"\n\t\t(at 0 {body+1.2} 0)\n\t\t(layer "F.Fab")\n'
            f'\t\t(uuid "{U()}")\n\t\t(effects\n\t\t\t(font\n\t\t\t\t(size 1 1)\n'
            f'\t\t\t\t(thickness 0.15)\n\t\t\t)\n\t\t)\n\t)\n')
    return head + refs + "\n".join(parts) + "\n)\n"


def ms5611():
    name = "MS5611-01BA_QFN-8_5x3mm"
    W, L = 3.0, 5.0          # body X x Y
    px, py = 1.1, 0.6        # pad size
    colx, rowy = 1.1, [-1.875, -0.625, 0.625, 1.875]
    parts = []
    # CCW: 1..4 down left column, 5..8 up right column
    left = [(-colx, y) for y in rowy]               # pads 1,2,3,4
    right = [(colx, y) for y in reversed(rowy)]      # pads 5,6,7,8
    for i, (x, y) in enumerate(left + right, start=1):
        parts.append(pad(str(i), x, y, px, py))
    parts.append(rect(-W/2, -L/2, W/2, L/2, "F.Fab", 0.1))                 # body
    parts.append(rect(-W/2-0.25, -L/2-0.25, W/2+0.25, L/2+0.25, "F.CrtYd", 0.05))
    parts.append(circle(-colx-0.9, -L/2+0.2, 0.15, "F.SilkS"))            # pin-1 dot
    parts.append(line(-W/2, -L/2, W/2, -L/2, "F.SilkS"))                  # top silk edge
    parts.append(line(-W/2, L/2, W/2, L/2, "F.SilkS"))                    # bottom silk edge
    descr = ("MS5611-01BA barometric pressure sensor, QFN-8 5.0x3.0mm, "
             "datasheet recommended pad layout (TE 09/2015)")
    open(os.path.join(OUT, name + ".kicad_mod"), "w", encoding="utf-8").write(
        footprint(name, descr, "MS5611 QFN8 pressure sensor", L/2, parts))
    return name


def buzzer():
    name = "Buzzer_CUI_CMT-1603-SMT_16x16mm"
    B = 16.0
    px, py = 5.7, 4.3
    parts = [pad("1", -4.8, 0, px, py, "rect"), pad("2", 4.8, 0, px, py, "rect")]
    parts.append(rect(-B/2, -B/2, B/2, B/2, "F.Fab", 0.1))
    parts.append(rect(-B/2-0.25, -B/2-0.25, B/2+0.25, B/2+0.25, "F.CrtYd", 0.05))
    parts.append(rect(-B/2, -B/2, B/2, B/2, "F.SilkS", 0.12))
    parts.append(circle(0, 0, 2.0, "F.Fab"))   # sound emitting hole (reference)
    descr = ("CUI CMT-1603-SMT piezo audio transducer, 16x16x2.6mm, externally "
             "driven, datasheet recommended PCB layout")
    open(os.path.join(OUT, name + ".kicad_mod"), "w", encoding="utf-8").write(
        footprint(name, descr, "buzzer piezo transducer CMT-1603 SMD", B/2, parts))
    return name


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    print("wrote", ms5611())
    # NOTE: buzzer() (CMT-1603 16x16) is retired — LS1 now uses the smaller stock
    # footprint Buzzer_Beeper:Buzzer_Murata_PKMCS0909E (9x9mm). buzzer() kept for ref.
    print("into", os.path.normpath(OUT))
