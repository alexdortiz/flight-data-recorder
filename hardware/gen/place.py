#!/usr/bin/env python3
"""Auto-place AltLog footprints on the board via the KiCad IPC API.
Anchors the ~14 bigger parts into functional zones; collision-packs the small
passives into the gaps. Board outline = (100,100)..(150,122) mm, 50x22.
Run with KiCad open (PCB editor) + IPC API enabled. Re-runnable (idempotent-ish).
"""
import time, json
from kipy import KiCad
from kipy.geometry import Vector2, Angle

# board interior bounds (mm), keep 0.6 from the edge
X0, Y0, X1, Y1 = 100.6, 100.6, 149.4, 121.4
CLR = 0.4  # min gap between courtyards

# Anchor centers (cx, cy, rotation_deg) for the larger / position-critical parts
ANCHOR = {
    "J1":  (106.6, 110.0, 0),    # USB-C, left edge
    "U7":  (107.0, 117.2, 0),    # ESD near USB
    "U6":  (114.6, 104.6, 0),    # charger
    "U5":  (114.6, 108.8, 0),    # LDO
    "Y1":  (114.8, 113.6, 0),    # crystal
    "U1":  (123.6, 105.4, 0),    # STM32 (center)
    "J3":  (122.5, 116.6, 0),    # SWD 2x5
    "Q1":  (129.5, 116.8, 0),    # buzzer FET
    "U4":  (133.2, 104.6, 0),    # flash
    "U2":  (131.0, 111.4, 0),    # MS5611 baro
    "U3":  (135.4, 111.2, 0),    # LSM6DSO32 imu (clear of LS1)
    "LS1": (143.6, 106.4, 0),    # 9x9 buzzer, right
    "J2":  (144.0, 117.2, 0),    # JST battery, bottom-right
    "SW1": (111.5, 118.4, 0),    # arm/erase button
}

def connect():
    for _ in range(12):
        try:
            k = KiCad(); k.get_version(); return k
        except Exception: time.sleep(0.4)
    raise SystemExit("NO_CONNECT")

def overlaps(a, b):
    # a,b = (x0,y0,x1,y1); True if they intersect (with CLR already applied)
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])

def rect(cx, cy, w, h):
    return (cx - w/2, cy - h/2, cx + w/2, cy + h/2)

def main():
    k = connect(); b = k.get_board()
    fps = {f.reference_field.text.value: f for f in b.get_footprints()}
    size = {}
    for ref, f in fps.items():
        bb = b.get_item_bounding_box(f)
        size[ref] = (bb.size.x/1e6, bb.size.y/1e6)

    placed = {}        # ref -> (cx,cy,rot)
    occ = []           # list of expanded rects

    def put(ref, cx, cy, rot=0):
        w, h = size[ref]
        if rot in (90, 270): w, h = h, w
        placed[ref] = (cx, cy, rot)
        occ.append(rect(cx, cy, w + CLR, h + CLR))

    # 1) anchors
    for ref, (cx, cy, rot) in ANCHOR.items():
        if ref in size: put(ref, cx, cy, rot)

    # 2) collision-pack the rest (small passives), largest-first
    rest = sorted([r for r in size if r not in placed],
                  key=lambda r: -size[r][0]*size[r][1])
    unplaced = []
    for ref in rest:
        w, h = size[ref]
        ew, eh = w + CLR, h + CLR
        done = False
        y = Y0 + eh/2
        while y <= Y1 - eh/2 and not done:
            x = X0 + ew/2
            while x <= X1 - ew/2:
                r = rect(x, y, ew, eh)
                if not any(overlaps(r, o) for o in occ):
                    put(ref, round(x, 2), round(y, 2)); done = True; break
                x += 0.5
            y += 0.5
        if not done: unplaced.append(ref)

    # 3) overlap audit (courtyard-to-courtyard, no clearance)
    refs = list(placed)
    bad = []
    for i in range(len(refs)):
        for j in range(i+1, len(refs)):
            ra, rb = refs[i], refs[j]
            wa, ha = size[ra]; wb, hb = size[rb]
            if placed[ra][2] in (90,270): wa, ha = ha, wa
            if placed[rb][2] in (90,270): wb, hb = hb, wb
            A = rect(placed[ra][0], placed[ra][1], wa, ha)
            B = rect(placed[rb][0], placed[rb][1], wb, hb)
            if overlaps(A, B): bad.append((ra, rb))

    # 4) apply
    to_update = []
    for ref, (cx, cy, rot) in placed.items():
        f = fps[ref]
        f.position = Vector2.from_xy_mm(cx, cy)
        f.orientation = Angle.from_degrees(rot)
        to_update.append(f)
    b.update_items(to_update)
    b.save()

    print(json.dumps({"placed": len(placed), "unplaced": unplaced,
                      "overlaps": bad}, indent=0))

if __name__ == "__main__":
    main()
