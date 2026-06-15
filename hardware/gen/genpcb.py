#!/usr/bin/env python3
"""ONE-TIME PCB scaffold generator for AltLog.

!!! OBSOLETE SIZE: this scaffolds 50x22 mm, but the live board was ENLARGED to
57x27 mm on 2026-06-14 (done in pcbnew, see CURRENT_STATE T8e/Option-3). Do NOT
re-run this — it would both refuse (file exists) and regress the size. Kept only
for historical reference.

Creates a 4-layer board (Sig / GND / PWR / Sig) with the 50x22 mm rounded outline
and two M2 mounting holes, ready for 'Update PCB from Schematic' + placement.

!!! WARNING: run ONCE. Do NOT re-run after you start placing/routing in KiCad —
it overwrites ../altlog.kicad_pcb and would wipe your layout. The PCB is owned by
the GUI from then on (unlike the schematic, which is regenerated from schgen.py).
"""
import os, uuid, math

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "altlog.kicad_pcb")
U = lambda: str(uuid.uuid4())

# board outline: 50 (X) x 22 (Y) mm, rounded corners R, placed at (OX,OY) top-left
OX, OY, W, H, R = 100.0, 100.0, 50.0, 22.0, 2.0

def line(x1, y1, x2, y2, layer="Edge.Cuts", width=0.1):
    return (f'\t(gr_line\n\t\t(start {x1:.3f} {y1:.3f})\n\t\t(end {x2:.3f} {y2:.3f})\n'
            f'\t\t(stroke (width {width}) (type solid))\n\t\t(layer "{layer}")\n\t\t(uuid "{U()}")\n\t)')

def arc(sx, sy, mx, my, ex, ey, layer="Edge.Cuts", width=0.1):
    return (f'\t(gr_arc\n\t\t(start {sx:.3f} {sy:.3f})\n\t\t(mid {mx:.3f} {my:.3f})\n'
            f'\t\t(end {ex:.3f} {ey:.3f})\n\t\t(stroke (width {width}) (type solid))\n'
            f'\t\t(layer "{layer}")\n\t\t(uuid "{U()}")\n\t)')

def circle(cx, cy, r, layer="Edge.Cuts", width=0.1):
    return (f'\t(gr_circle\n\t\t(center {cx:.3f} {cy:.3f})\n\t\t(end {cx + r:.3f} {cy:.3f})\n'
            f'\t\t(stroke (width {width}) (type solid))\n\t\t(fill no)\n\t\t(layer "{layer}")\n\t\t(uuid "{U()}")\n\t)')

def text(s, x, y, layer="Cmts.User", size=1.0):
    return (f'\t(gr_text "{s}"\n\t\t(at {x:.3f} {y:.3f} 0)\n\t\t(layer "{layer}")\n\t\t(uuid "{U()}")\n'
            f'\t\t(effects (font (size {size} {size}) (thickness 0.15)) (justify left))\n\t)')

def rounded_outline():
    x0, y0, x1, y1 = OX, OY, OX + W, OY + H
    s = 0.70710678 * R   # R*sin45 offset for arc midpoints
    parts = [
        line(x0 + R, y0, x1 - R, y0),                         # top
        line(x1, y0 + R, x1, y1 - R),                         # right
        line(x1 - R, y1, x0 + R, y1),                         # bottom
        line(x0, y1 - R, x0, y0 + R),                         # left
        arc(x0, y0 + R, x0 + R - s, y0 + R - s, x0 + R, y0),  # top-left
        arc(x1 - R, y0, x1 - R + s, y0 + R - s, x1, y0 + R),  # top-right
        arc(x1, y1 - R, x1 - R + s, y1 - R + s, x1 - R, y1),  # bottom-right
        arc(x0 + R, y1, x0 + R - s, y1 - R + s, x0, y1 - R),  # bottom-left
    ]
    return parts

def mounting_holes():
    cy = OY + H / 2
    return [circle(OX + 6.0, cy, 1.1), circle(OX + W - 6.0, cy, 1.1)]   # M2 = 2.2mm dia

LAYERS = """\t(layers
\t\t(0 "F.Cu" signal)
\t\t(4 "In1.Cu" signal)
\t\t(6 "In2.Cu" signal)
\t\t(2 "B.Cu" signal)
\t\t(9 "F.Adhes" user "F.Adhesive")
\t\t(11 "B.Adhes" user "B.Adhesive")
\t\t(13 "F.Paste" user)
\t\t(15 "B.Paste" user)
\t\t(5 "F.SilkS" user "F.Silkscreen")
\t\t(7 "B.SilkS" user "B.Silkscreen")
\t\t(1 "F.Mask" user)
\t\t(3 "B.Mask" user)
\t\t(17 "Dwgs.User" user "User.Drawings")
\t\t(19 "Cmts.User" user "User.Comments")
\t\t(21 "Eco1.User" user "User.Eco1")
\t\t(23 "Eco2.User" user "User.Eco2")
\t\t(25 "Edge.Cuts" user)
\t\t(27 "Margin" user)
\t\t(31 "F.CrtYd" user "F.Courtyard")
\t\t(29 "B.CrtYd" user "B.Courtyard")
\t\t(35 "F.Fab" user)
\t\t(33 "B.Fab" user)
\t)"""

def build():
    body = rounded_outline() + mounting_holes() + [
        text("AltLog 4-layer (F.Cu / In1=GND / In2=+3V3 / B.Cu) - 50x22mm",
             OX, OY - 3.0, "Cmts.User", 1.0),
        text("Mounting holes M2 PROVISIONAL - adjust during placement",
             OX, OY + H + 3.0, "Cmts.User", 0.8),
    ]
    return f'''(kicad_pcb
\t(version 20241229)
\t(generator "genpcb")
\t(generator_version "9.0")
\t(general
\t\t(thickness 1.6)
\t\t(legacy_teardrops no)
\t)
\t(paper "A4")
\t(title_block
\t\t(title "AltLog - Flight Data Recorder")
\t\t(rev "A")
\t)
{LAYERS}
\t(setup
\t\t(pad_to_mask_clearance 0)
\t\t(allow_soldermask_bridges_in_footprints no)
\t)
\t(net 0 "")
{chr(10).join(body)}
)
'''

if __name__ == "__main__":
    if os.path.exists(OUT):
        raise SystemExit(f"REFUSING to overwrite existing {OUT}. Delete it first if you really mean to re-scaffold.")
    open(OUT, "w", encoding="utf-8").write(build())
    print("wrote", os.path.normpath(OUT))
