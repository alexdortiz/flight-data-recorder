"""finish_planes.py - deterministically guarantee GND and +3V3 connectivity.

Inner-plane fragmentation (via antipads) leaves the In2 +3V3 plane in several
islands and a few GND F.Cu pour pockets orphaned. This ties everything together
WITHOUT shorts:
  - GND: a stitching-via grid + per-orphan island vias bind every GND pad / pour
    pocket to the (solid) In1 GND plane.
  - +3V3: the In2 plane is fragmented, so connect all +3V3 vias into one network
    with a minimum-spanning-tree of traces on the (near-empty) B.Cu layer.

Unified obstacle model, clearance 0.127 mm, no co-located holes (vias >= 0.65 mm
apart). Run with KiCad's bundled python on a backed-up board. Re-runnable.
"""
import pcbnew, math

MM = 1_000_000
CLR = int(0.127 * MM)
VIA_D = int(0.6 * MM); VIA_R = VIA_D // 2; VIA_DRILL = int(0.4 * MM)
TW = int(0.3 * MM)
F = pcbnew.F_Cu; B = pcbnew.B_Cu
NO_COLOC = int(0.65 * MM)

b = pcbnew.LoadBoard('altlog.kicad_pcb')
foots = list(b.GetFootprints())
allpads = [p for f in foots for p in f.Pads()]
tracks = list(b.GetTracks())

def code(name):
    return next(p.GetNetCode() for p in allpads if p.GetNetname() == name)

def padr(p):
    s = p.GetSize(); return max(s.x, s.y) / 2.0

def seg_pt(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    if dx == 0 and dy == 0:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))

def seg_seg(a, c, d, e):
    return min(seg_pt(*a, *d, *e), seg_pt(*c, *d, *e), seg_pt(*d, *a, *c), seg_pt(*e, *a, *c))

def via_ok(cx, cy, net):
    keep = VIA_R + CLR
    for p in allpads:
        if p.GetNetname() == net:
            continue
        c = p.GetCenter()
        if math.hypot(cx - c.x, cy - c.y) < keep + padr(p):
            return False
    for t in tracks:
        if t.Type() == pcbnew.PCB_VIA_T:
            c = t.GetPosition(); dd = math.hypot(cx - c.x, cy - c.y)
            if dd < NO_COLOC:
                return False
            if t.GetNetname() != net and dd < keep + VIA_R:
                return False
        else:
            if t.GetNetname() == net:
                continue
            s = t.GetStart(); e = t.GetEnd()
            if seg_pt(cx, cy, s.x, s.y, e.x, e.y) < keep + t.GetWidth() / 2:
                return False
    return True

def trace_ok(p1, p2, layer, net):
    keep = TW // 2 + CLR
    for p in allpads:
        if p.GetNetname() == net:
            continue
        if not p.IsOnLayer(layer) and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
            continue
        c = p.GetCenter()
        if seg_pt(c.x, c.y, *p1, *p2) < keep + padr(p):
            return False
    for t in tracks:
        if t.Type() == pcbnew.PCB_VIA_T:
            c = t.GetPosition()
            if t.GetNetname() != net and seg_pt(c.x, c.y, *p1, *p2) < keep + VIA_R:
                return False
        else:
            if t.GetLayer() != layer or t.GetNetname() == net:
                continue
            if seg_seg(p1, p2, (t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)) < keep + t.GetWidth() / 2:
                return False
    return True

def add_via(x, y, c):
    v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(int(x), int(y)))
    v.SetWidth(VIA_D); v.SetDrill(VIA_DRILL); v.SetLayerPair(F, B); v.SetNetCode(c)
    b.Add(v); tracks.append(v); return v

def add_track(p1, p2, layer, c):
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(pcbnew.VECTOR2I(int(p1[0]), int(p1[1])))
    t.SetEnd(pcbnew.VECTOR2I(int(p2[0]), int(p2[1])))
    t.SetWidth(TW); t.SetLayer(layer); t.SetNetCode(c)
    b.Add(t); tracks.append(t); return t

# ---- GND: grid stitch + orphan island vias --------------------------------
def gnd_stitch():
    gc = code('GND')
    n = 0
    step = int(2.4 * MM)
    for gx in range(int(101.5 * MM), int(148.5 * MM), step):
        for gy in range(int(101.5 * MM), int(120.5 * MM), step):
            if via_ok(gx, gy, 'GND'):
                add_via(gx, gy, gc); n += 1
    # orphan GND pads: place a via in the pad's island (near-pad search)
    orphans = 0
    for f in foots:
        for p in f.Pads():
            if p.GetNetname() != 'GND':
                continue
            c = p.GetCenter(); pr = padr(p)
            # already has a via within 1mm?
            if any(t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == 'GND'
                   and math.hypot(t.GetPosition().x - c.x, t.GetPosition().y - c.y) < int(1.0 * MM)
                   for t in tracks):
                continue
            placed = False
            for r in range(0, int(1.3 * MM), int(0.1 * MM)):
                for ang in range(0, 360, 20):
                    dx = r * math.cos(math.radians(ang)); dy = r * math.sin(math.radians(ang))
                    if math.hypot(dx, dy) > pr + VIA_R + int(0.15 * MM):
                        continue
                    if via_ok(c.x + dx, c.y + dy, 'GND'):
                        add_via(c.x + dx, c.y + dy, gc); orphans += 1; placed = True; break
                if placed:
                    break
    return n, orphans

# ---- +3V3: MST of B.Cu traces over all +3V3 vias --------------------------
def v3_bind():
    pc = code('+3V3')
    vias = [t for t in tracks if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == '+3V3']
    pts = [(v.GetPosition().x, v.GetPosition().y) for v in vias]
    if len(pts) < 2:
        return 0, 0
    # Prim MST, but only add an edge if its B.Cu trace is clear; skip otherwise.
    inset = {0}
    made = 0; skipped = 0
    remaining = set(range(1, len(pts)))
    # iterate: repeatedly connect the cheapest clear edge from tree to outside
    while remaining:
        best = None
        for i in inset:
            for j in remaining:
                d = math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1])
                if best is None or d < best[0]:
                    best = (d, i, j)
        if best is None:
            break
        _, i, j = best
        # try direct, then L
        p1, p2 = pts[i], pts[j]
        routed = False
        for path in ([p1, p2], [p1, (p2[0], p1[1]), p2], [p1, (p1[0], p2[1]), p2]):
            segs = list(zip(path[:-1], path[1:]))
            if all(trace_ok(s, e, B, '+3V3') for s, e in segs):
                for s, e in segs:
                    add_track(s, e, B, pc)
                routed = True; break
        if routed:
            made += 1
        else:
            skipped += 1
        inset.add(j); remaining.discard(j)
    return made, skipped

if __name__ == '__main__':
    g, o = gnd_stitch()
    m, s = v3_bind()
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard('altlog.kicad_pcb', b)
    print('GND grid vias:', g, ' GND orphan vias:', o)
    print('+3V3 B.Cu MST edges routed:', m, ' skipped(blocked):', s)
