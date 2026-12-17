"""
Motor holder: stops the N20 body from spinning when the tuning key gets stiff.

The N20 gearbox and motor can fit inside a 12 x 10 mm rectangle. This part is a
rectangular sleeve the motor slides into (a rectangle can't turn, a round hole could)
plus a handle you hold. The twist goes into the handle instead of spinning the motor.

Run:  python make_motor_holder.py      (needs: pip install manifold3d numpy matplotlib)
Makes motor_holder.stl and motor_holder_preview.png next to this file. Sizes in mm.
"""
import os
import struct
import numpy as np
from manifold3d import Manifold

# ---------------- N20 measurements (standard N20, not measured) ----------------
MOTOR_W       = 12.0   # gearbox width (wide side)
MOTOR_T       = 10.0   # gearbox thickness (narrow side); the can has flats at this size too
MOTOR_LEN     = 24.0   # gearbox + motor can, without the shaft or rear terminals

# ---------------- Fit / design choices (PLA) ----------------
CLEAR         = 0.20   # extra room around the motor: snug slide-in fit
                       # too tight -> 0.30 ; motor wobbles -> 0.10
WALL          = 2.5    # sleeve wall
REAR_WALL     = 2.0    # back wall the motor pushes against while tuning
STICK_OUT     = 2.5    # gearbox face stays this far out of the sleeve, so the
                       # spinning peg adapter never rubs on the holder
WIRE_SLOT     = (9.0, 4.0)   # opening in the back wall for the terminals and wires
HANDLE_LEN    = 70.0   # from the motor centre to the handle end: longer = easier to hold
HANDLE_W      = 14.0
HANDLE_T      = 8.0
SEG           = 64

pocket_w = MOTOR_W + CLEAR
pocket_t = MOTOR_T + CLEAR
pocket_d = MOTOR_LEN - STICK_OUT
out_w = pocket_w + 2 * WALL
out_t = pocket_t + 2 * WALL
height = REAR_WALL + pocket_d

# ---------------- Sleeve (stands on its back wall) ----------------
sleeve = Manifold.cube([out_w, out_t, height]).translate([-out_w / 2, -out_t / 2, 0])
pocket = Manifold.cube([pocket_w, pocket_t, pocket_d + 0.01]) \
    .translate([-pocket_w / 2, -pocket_t / 2, REAR_WALL])
slot = Manifold.cube([WIRE_SLOT[0], WIRE_SLOT[1], REAR_WALL + 0.02]) \
    .translate([-WIRE_SLOT[0] / 2, -WIRE_SLOT[1] / 2, -0.01])
# small chamfer-like funnel at the mouth so the motor slides in straight
lead = Manifold.cube([pocket_w + 1.2, pocket_t + 1.2, 0.6 + 0.01]) \
    .translate([-(pocket_w + 1.2) / 2, -(pocket_t + 1.2) / 2, height - 0.6])

# ---------------- Handle (flat bar on the build plate, along +X) ----------------
bar_len = HANDLE_LEN - HANDLE_W / 2
bar = Manifold.cube([bar_len, HANDLE_W, HANDLE_T]).translate([0, -HANDLE_W / 2, 0])
tip = Manifold.cylinder(HANDLE_T, HANDLE_W / 2, HANDLE_W / 2, SEG).translate([bar_len, 0, 0])

part = sleeve + bar + tip - pocket - slot - lead

# ---------------- Export ----------------
here = os.path.dirname(os.path.abspath(__file__))
mesh = part.to_mesh()
v = np.asarray(mesh.vert_properties)[:, :3]
t = np.asarray(mesh.tri_verts)

stl = os.path.join(here, "motor_holder.stl")
with open(stl, "wb") as f:
    f.write(b"N20 motor holder".ljust(80, b" "))
    f.write(struct.pack("<I", len(t)))
    for a, b, c in t:
        n = np.cross(v[b] - v[a], v[c] - v[a])
        n = n / (np.linalg.norm(n) or 1)
        f.write(struct.pack("<12fH", *n, *v[a], *v[b], *v[c], 0))

print(f"saved {stl}")
print(f"pocket {pocket_w:.1f} x {pocket_t:.1f} mm, {pocket_d:.1f} mm deep; "
      f"sleeve {out_w:.1f} x {out_t:.1f} x {height:.1f} mm; handle {HANDLE_LEN:.0f} mm; "
      f"volume {part.volume()/1000:.1f} cm3")

# ---------------- Preview picture ----------------
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

fig = plt.figure(figsize=(12, 5))
views = [("Motor goes in here (gearbox first out)", 35, -60, False),
         ("Back: wire slot", -35, -60, False),
         ("Cut in half", 20, -90, True)]
for i, (title, elev, azim, cut) in enumerate(views, 1):
    m = part
    if cut:
        m = part ^ Manifold.cube([200, 50, 100]).translate([-50, 0, -1])
    mm = m.to_mesh()
    vv = np.asarray(mm.vert_properties)[:, :3]
    tt = np.asarray(mm.tri_verts)
    tris = vv[tt]
    nrm = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-9
    light = np.array([0.4, -0.6, 0.7]); light /= np.linalg.norm(light)
    shade = 0.35 + 0.65 * np.clip(nrm @ light, 0, 1)
    ax = fig.add_subplot(1, 3, i, projection="3d")
    ax.add_collection3d(Poly3DCollection(tris, facecolors=plt.cm.Blues(0.35 + 0.5 * shade),
                                         edgecolor="none"))
    x0, x1 = -out_w / 2 - 2, HANDLE_LEN + 2
    half = (x1 - x0) / 2; cx = (x0 + x1) / 2
    ax.set_xlim(x0, x1); ax.set_ylim(-half, half); ax.set_zlim(-2, height + 2)
    ax.set_box_aspect((1, 1, (height + 4) / (2 * half)))
    ax.view_init(elev, azim); ax.set_axis_off(); ax.set_title(title)
plt.tight_layout()
png = os.path.join(here, "motor_holder_preview.png")
plt.savefig(png, dpi=110)
print(f"saved {png}")
