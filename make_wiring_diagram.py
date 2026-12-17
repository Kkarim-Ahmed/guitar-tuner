"""Generates the guitar tuner wiring diagram as SVG."""
import sys

W, H = 1500, 1000
out = []
def add(s): out.append(s)

COL = dict(red="#e11d48", blk="#111827", yel="#d4a20b", blu="#2563eb", grn="#16a34a",
           org="#ea580c", pur="#9333ea", tea="#0d9488", brn="#92400e", pnk="#db2777")

def box(x, y, w, h, title, sub, fill):
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="#334155" stroke-width="2"/>')
    add(f'<text x="{x+w/2}" y="{y+26}" class="title">{title}</text>')
    if sub: add(f'<text x="{x+w/2}" y="{y+46}" class="sub">{sub}</text>')

def pin(x, y, label, side):  # side: 'l' label inside on right of a left-edge pin, 'r' opposite
    add(f'<circle cx="{x}" cy="{y}" r="4.5" fill="#fff" stroke="#334155" stroke-width="2"/>')
    if side == "l":   add(f'<text x="{x+10}" y="{y+5}" class="pin" text-anchor="start">{label}</text>')
    elif side == "r": add(f'<text x="{x-10}" y="{y+5}" class="pin" text-anchor="end">{label}</text>')
    elif side == "b": add(f'<text x="{x}" y="{y-10}" class="pin" text-anchor="middle">{label}</text>')

def wire(points, color, hops=()):
    """Polyline; hops = list of (x,y) points on horizontal segments to draw a hop arc."""
    d = f"M{points[0][0]},{points[0][1]}"
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        if y1 == y2:
            hs = sorted([hx for hx, hy in hops if hy == y1 and min(x1, x2) < hx < max(x1, x2)],
                        reverse=(x2 < x1))
            for hx in hs:
                s = 1 if x2 > x1 else -1
                d += f" L{hx-7*s},{y1} A7,7 0 0 {1 if s>0 else 0} {hx+7*s},{y1}"
        d += f" L{x2},{y2}"
    add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"/>')

def dot(x, y, c): add(f'<circle cx="{x}" cy="{y}" r="6" fill="{c}"/>')

def label(x, y, t, cls="wl", anchor="middle"):
    add(f'<text x="{x}" y="{y}" class="{cls}" text-anchor="{anchor}">{t}</text>')

add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Segoe UI, Arial, sans-serif">')
add("""<style>
.title{font-size:19px;font-weight:700;text-anchor:middle;fill:#0f172a}
.sub{font-size:13px;text-anchor:middle;fill:#475569}
.pin{font-size:14px;font-weight:600;fill:#0f172a}
.wl{font-size:13px;fill:#334155;font-weight:600}
.note{font-size:14px;fill:#1e293b}
.h1{font-size:26px;font-weight:700;fill:#0f172a}
</style>""")
add(f'<rect width="{W}" height="{H}" fill="#f8fafc"/>')
add('<text x="40" y="48" class="h1">ESP32 Automatic Guitar Tuner — Wiring Diagram</text>')
add('<text x="40" y="74" class="note">Pin labels match the code. Box positions are schematic, not the physical pin order on the boards.</text>')

# ---------------- ESP32 ----------------
EX1, EX2 = 750, 950
box(EX1, 110, 200, 540, "ESP32", "DevKit (30/38 pin)", "#dbeafe")
L = {"3V3": 170, "GND": 210, "GPIO34": 250, "GPIO32": 365, "GPIO33": 415, "GPIO25": 470, "GPIO26": 520, "GPIO27": 570}
R = {"GND": 170, "VIN (5V)": 210, "GPIO21": 330, "GPIO22": 380}
for k, y in L.items(): pin(EX1, y, k, "l")
for k, y in R.items(): pin(EX2, y, k, "r")
label(EX1 + 100, 625, "USB → PC (programming)", "sub")

# ---------------- MAX9814 ----------------
MX = 470
box(290, 120, 180, 200, "MAX9814", "microphone amp", "#fef3c7")
for k, y in {"VDD": 170, "GND": 210, "OUT": 250}.items(): pin(MX, y, k, "r")
for k, y in {"GAIN": 280, "AR": 305}.items(): pin(MX, y, k, "r")
label(MX + 12, 285, "not connected", "wl", "start")
label(MX + 12, 310, "not connected", "wl", "start")
wire([(MX, 170), (EX1, 170)], COL["red"]);  label(610, 162, "3.3 V")
wire([(MX, 210), (EX1, 210)], COL["blk"]);  label(610, 202, "GND")
wire([(MX, 250), (EX1, 250)], COL["yel"]);  label(610, 242, "audio signal")

# ---------------- Buttons ----------------
def button(x, y, name, gpio_y, color):
    # wire from ESP32 pin to button, button to ground symbol
    wire([(EX1, gpio_y), (x + 40, gpio_y)], color)
    add(f'<circle cx="{x+40}" cy="{gpio_y}" r="4" fill="{color}"/>')
    add(f'<circle cx="{x}" cy="{gpio_y}" r="4" fill="{COL["blk"]}"/>')
    add(f'<line x1="{x-2}" y1="{gpio_y-14}" x2="{x+42}" y2="{gpio_y-14}" stroke="#0f172a" stroke-width="3"/>')
    add(f'<line x1="{x+20}" y1="{gpio_y-14}" x2="{x+20}" y2="{gpio_y-26}" stroke="#0f172a" stroke-width="3"/>')
    label(x - 70, gpio_y + 5, name, "pin", "end")
    wire([(x, gpio_y), (x - 50, gpio_y), (x - 50, gpio_y + 14)], COL["blk"])
    gx, gy = x - 50, gpio_y + 14
    for i, w in enumerate((22, 14, 6)):
        add(f'<line x1="{gx-w/2}" y1="{gy+i*5}" x2="{gx+w/2}" y2="{gy+i*5}" stroke="#111827" stroke-width="3"/>')

button(620, 0, "BUTTON 1 (string / mode)", L["GPIO32"], COL["tea"])
button(620, 0, "BUTTON 2 (auto-tune start)", L["GPIO33"], COL["pnk"])

# ---------------- L298N ----------------
LX1, LX2, LY1, LY2 = 290, 570, 440, 720
box(LX1, LY1, LX2 - LX1, LY2 - LY1, "L298N", "motor driver", "#fee2e2")
for k, y in {"ENA": 470, "IN1": 520, "IN2": 570}.items(): pin(LX2, y, k, "r")
add(f'<text x="{LX2-60}" y="508" class="wl" text-anchor="end">remove ENA jumper</text>')
wire([(LX2, 470), (EX1, 470)], COL["org"]); label(660, 462, "PWM speed")
wire([(LX2, 520), (EX1, 520)], COL["pur"]); label(660, 512, "direction A")
wire([(LX2, 570), (EX1, 570)], COL["grn"]); label(660, 562, "direction B")
for k, y in {"OUT1": 560, "OUT2": 620}.items(): pin(LX1, y, k, "l")
PWR = {"12V": 330, "GND": 420, "5V": 520}
for k, x in PWR.items(): pin(x, LY2, k, "b")
label(430, 680, "keep 5V-EN jumper ON", "wl")

# Motor
add('<circle cx="140" cy="590" r="58" fill="#e2e8f0" stroke="#334155" stroke-width="2"/>')
add('<text x="140" y="600" class="title" style="font-size:30px">M</text>')
label(140, 672, "N20 gear motor", "pin")
label(140, 690, "(6 V, 30–150 RPM, 2 wires)", "wl")
label(140, 708, "+ 3D-printed peg socket", "wl")
wire([(LX1, 560), (240, 560), (190, 560)], COL["brn"])
wire([(LX1, 620), (190, 620)], COL["brn"])
add('<circle cx="190" cy="560" r="4" fill="#92400e"/><circle cx="190" cy="620" r="4" fill="#92400e"/>')

# Battery
BX1, BX2, BY1, BY2 = 280, 480, 850, 950
box(BX1, BY1, BX2 - BX1, BY2 - BY1, "Battery 7.4 V", "2S Li-ion / LiPo (or 6×AA)", "#dcfce7")
pin(330, BY1, "+", ""); pin(420, BY1, "−", ""); label(316, BY1-8, "+", "pin", "end"); label(434, BY1-8, "−", "pin", "start")
wire([(330, LY2), (330, BY1)], COL["red"])
wire([(420, LY2), (420, BY1)], COL["blk"])

# Power buses to ESP32 + LCD
B5, BG = 1000, 1050   # x of 5V bus and GND bus
wire([(520, LY2), (520, 780), (B5, 780), (B5, 210), (EX2, 210)], COL["red"])
wire([(420, 810), (BG, 810), (BG, 170), (EX2, 170)], COL["blk"])
dot(420, 810, COL["blk"])
label(760, 772, "5 V from L298N → ESP32 VIN + OLED", "wl")
label(760, 802, "common GND (battery − , L298N, ESP32, OLED)", "wl")

# ---------------- LCD ----------------
CX1, CX2 = 1180, 1440
box(CX1, 230, CX2 - CX1, 200, "0.96\" OLED", "SSD1306 · I2C 0x3C", "#ede9fe")
add(f'<rect x="{CX1+55}" y="{300}" width="{CX2-CX1-75}" height="50" fill="#0b1220" stroke="#334155" stroke-width="2"/>')
add(f'<text x="{(CX1+CX2)/2+20}" y="331" class="pin" text-anchor="middle" style="font-family:Consolas,monospace;fill:#7dd3fc">A2  +0c  IN TUNE</text>')
LCDP = {"GND": 260, "VCC": 290, "SDA": 330, "SCL": 380}
for k, y in LCDP.items(): pin(CX1, y, k, "l")
wire([(BG, 260), (CX1, 260)], COL["blk"]); dot(BG, 260, COL["blk"])
wire([(B5, 290), (CX1, 290)], COL["red"], hops=[(BG, 290)]); dot(B5, 290, COL["red"])
wire([(EX2, 330), (CX1, 330)], COL["blu"], hops=[(B5, 330), (BG, 330)]); label(1115, 322, "SDA")
wire([(EX2, 380), (CX1, 380)], COL["grn"], hops=[(B5, 380), (BG, 380)]); label(1115, 372, "SCL")

# ---------------- Notes ----------------
notes = [
    "Notes",
    "• Mic: VDD to 3V3 (not 5V). GAIN and AR left unconnected = maximum gain (60 dB).",
    "• Buttons: one leg to the GPIO, other leg to GND. Code uses INPUT_PULLUP (pressed = LOW).",
    "• L298N: take OFF the ENA jumper so GPIO25 controls speed. Keep the 5V-EN jumper ON (battery ≤ 12 V).",
    "• L298N loses ~2 V: 7.4 V battery → ~6 V at the N20. If your N20 is 12 V, use an 11.1 V (3-cell) battery instead.",
    "• All GNDs must be connected together. A dot on a wire = joined; a hop = crossing, not joined.",
    "• While the battery is connected, it powers everything through VIN. USB can stay plugged in for the Serial Monitor.",
    "• OLED: VCC works on 3.3 V or 5 V. Check the pin order printed on your OLED board (often GND VCC SCL SDA).",
]
y = 860
add(f'<rect x="560" y="835" width="900" height="150" rx="10" fill="#fff" stroke="#cbd5e1"/>')
for i, t in enumerate(notes):
    add(f'<text x="580" y="{y + i*17}" class="note" style="{"font-weight:700" if i == 0 else ""}">{t}</text>')

add("</svg>")
open(sys.argv[1], "w", encoding="utf-8").write("\n".join(out))
