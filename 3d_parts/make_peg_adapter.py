"""
Peg adapter: N20 gear motor (3 mm D-shaft)  ->  acoustic guitar tuning key.

Run:  python make_peg_adapter.py      (needs: pip install manifold3d numpy matplotlib)
Makes peg_adapter.stl and peg_adapter_preview.png next to this file.
All sizes in mm. Change the numbers below and run again to adjust the fit.
"""
import os
import struct
import numpy as np
from manifold3d import Manifold, CrossSection

# ---------------- Measurements ----------------
KEY_WIDTH     = 22.0   # tuning key width
KEY_THICK     = 8.0    # tuning key thickness
KEY_HEIGHT    = 13.5   # key height from metal tuner body to outer edge

SHAFT_D       = 3.0    # N20 shaft diameter
SHAFT_FLAT    = 2.5    # across the D: flat side to round side
SHAFT_LEN     = 9.0    # how far the shaft sticks out

# ---------------- Fit / design choices (PLA) ----------------
CLEAR_SLOT    = 1.0    # extra room around the key (each direction total)
CLEAR_SHAFT   = 0.30   # extra room for the shaft: small PLA holes print ~0.2-0.3 mm undersize
                       # still too tight -> 0.35 ; too loose/wobbly -> 0.25
BORE_CHAMFER  = 0.6    # funnel at the bore mouth so the shaft finds the hole and slides in
SLOT_DEPTH    = 10.0   # how deep the key goes in (< KEY_HEIGHT so it never touches the metal)
LEAD_IN       = 1.5    # chamfer at the slot opening so it slides on easily
WALL          = 3.5    # wall around the slot ends
FLOOR         = 2.0    # solid layer between bore and slot
HUB_D         = 10.0   # diameter of the part around the motor shaft
SCREW_HOLE_D  = 2.5    # optional M3 screw (self-taps into PLA) pressing on the shaft flat
SEG           = 96

slot_len = KEY_WIDTH + CLEAR_SLOT * 1.5
slot_w   = KEY_THICK + CLEAR_SLOT
cup_d    = slot_len + 2 * WALL
bore_depth = SHAFT_LEN - 0.5            # shaft doesn't bottom out
hub_h    = bore_depth + 1.0
cone_h   = 3.0
cup_h    = SLOT_DEPTH + FLOOR
total_h  = hub_h + cone_h + cup_h

# ---------------- Body ----------------
hub  = Manifold.cylinder(hub_h, HUB_D / 2, HUB_D / 2, SEG)
cone = Manifold.cylinder(cone_h, HUB_D / 2, cup_d / 2, SEG).translate([0, 0, hub_h])
cup  = Manifold.cylinder(cup_h, cup_d / 2, cup_d / 2, SEG).translate([0, 0, hub_h + cone_h])
body = hub + cone + cup

# ---------------- D-shaped bore for the N20 shaft ----------------
r = (SHAFT_D + CLEAR_SHAFT) / 2
flat_x = (SHAFT_FLAT + CLEAR_SHAFT) - r           # flat plane distance from centre
bore = Manifold.cylinder(bore_depth + 0.01, r, r, 96).translate([0, 0, -0.01])
keep = Manifold.cube([r + flat_x + 1, 2 * r + 2, bore_depth + 1]).translate([-r - 1, -r - 1, -0.5])
bore = bore ^ keep                                 # intersection -> D shape (same as the shaft)
# funnel: same D shape, flared at the mouth, so the shaft lines up and slides in
fr = r + BORE_CHAMFER
funnel = Manifold.cylinder(BORE_CHAMFER + 0.01, fr, r, 48).translate([0, 0, -0.01])
funnel = funnel ^ Manifold.cube([fr + flat_x + BORE_CHAMFER + 1, 2 * fr + 2, BORE_CHAMFER + 1]) \
    .translate([-fr - 1, -fr - 1, -0.5])
bore = bore + funnel

# optional screw hole through the hub wall onto the flat
screw = (Manifold.cylinder(HUB_D, SCREW_HOLE_D / 2, SCREW_HOLE_D / 2, 32)
         .rotate([0, 90, 0]).translate([0, 0, bore_depth / 2]))

# ---------------- Slot for the tuning key ----------------
slot = Manifold.cube([slot_len, slot_w, SLOT_DEPTH + 0.01], center=False) \
    .translate([-slot_len / 2, -slot_w / 2, total_h - SLOT_DEPTH])
lead = Manifold.extrude(
    CrossSection.square([slot_len, slot_w], center=True), LEAD_IN + 0.01,
    scale_top=((slot_len + 2 * LEAD_IN) / slot_len, (slot_w + 2 * LEAD_IN) / slot_w)
).translate([0, 0, total_h - LEAD_IN])

part = body - bore - screw - slot - lead

# ---------------- Export ----------------
here = os.path.dirname(os.path.abspath(__file__))
mesh = part.to_mesh()
v = np.asarray(mesh.vert_properties)[:, :3]
t = np.asarray(mesh.tri_verts)

stl = os.path.join(here, "peg_adapter.stl")
with open(stl, "wb") as f:
    f.write(b"N20 guitar peg adapter".ljust(80, b" "))
    f.write(struct.pack("<I", len(t)))
    for a, b, c in t:
        n = np.cross(v[b] - v[a], v[c] - v[a])
        n = n / (np.linalg.norm(n) or 1)
        f.write(struct.pack("<12fH", *n, *v[a], *v[b], *v[c], 0))

print(f"saved {stl}")
print(f"size: {cup_d:.1f} mm diameter x {total_h:.1f} mm tall, volume {part.volume()/1000:.1f} cm3")
print(f"slot {slot_len:.1f} x {slot_w:.1f} mm, {SLOT_DEPTH} mm deep; bore D {SHAFT_D+CLEAR_SHAFT:.2f}/{SHAFT_FLAT+CLEAR_SHAFT:.2f} mm, {bore_depth} mm deep")

# ---------------- Preview picture ----------------
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

fig = plt.figure(figsize=(12, 5))
views = [("Slot side (key goes in here)", 35, -60, False),
         ("Motor side (D-shaft hole)", -40, -60, False),
         ("Cut in half", 20, -90, True)]
for i, (title, elev, azim, cut) in enumerate(views, 1):
    m = part
    if cut:
        m = part ^ Manifold.cube([cup_d * 2, cup_d, total_h * 2]).translate([-cup_d, 0, -1])
    mm = m.to_mesh()
    vv = np.asarray(mm.vert_properties)[:, :3]
    tt = np.asarray(mm.tri_verts)
    tris = vv[tt]
    nrm = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-9
    light = np.array([0.4, -0.6, 0.7]); light /= np.linalg.norm(light)
    shade = 0.35 + 0.65 * np.clip(nrm @ light, 0, 1)
    ax = fig.add_subplot(1, 3, i, projection="3d")
    ax.add_collection3d(Poly3DCollection(tris, facecolors=plt.cm.Oranges(0.35 + 0.5 * shade),
                                         edgecolor="none"))
    lim = cup_d / 2 + 2
    ax.set_xlim(-lim, lim); ax.set_ylim(-lim, lim); ax.set_zlim(-2, total_h + 2)
    ax.set_box_aspect((1, 1, (total_h + 4) / (2 * lim)))
    ax.view_init(elev, azim); ax.set_axis_off(); ax.set_title(title)
plt.tight_layout()
png = os.path.join(here, "peg_adapter_preview.png")
plt.savefig(png, dpi=110)
print(f"saved {png}")
