"""
Guitar tuner viewer for the ESP32 sketch (guitar_tuner.ino).

Reads the ESP32's serial output and shows a tuner window:
string name, frequency, a needle meter in cents and what to do.

    pip install pyserial
    python tuner_viewer.py            # auto-detects the ESP32 port
    python tuner_viewer.py COM6       # or name the port

Close the Arduino Serial Monitor first: only one program can use the port.
"""

import math
import queue
import re
import sys
import threading
import time
import tkinter as tk

import serial
import serial.tools.list_ports

BAUD = 115200
IN_TUNE_CENTS = 5.0
IDLE_AFTER_S = 1.5  # show "Pluck a string" after this long without a reading

# Matches: "5th  A2             110.05 Hz (target 110.00)   +0.8 cents ..."
LINE_RE = re.compile(
    r"^(?P<name>.+?)\s+(?P<hz>[\d.]+) Hz \(target\s+(?P<target>[\d.]+)\)\s+(?P<cents>[+-]?[\d.]+) cents"
)

BG, FG, DIM = "#16181d", "#e8e8e8", "#6b7280"
GREEN, YELLOW, RED = "#22c55e", "#eab308", "#ef4444"


def find_port():
    ports = list(serial.tools.list_ports.comports())
    for p in ports:
        if any(k in p.description for k in ("CP210", "CH340", "CH910", "USB Serial", "UART")):
            return p.device
    usb = [p for p in ports if "Bluetooth" not in p.description]
    return usb[0].device if usb else None


def reader(port, q):
    """Background thread: read lines from the ESP32 and queue them."""
    while True:
        try:
            with serial.Serial(port, BAUD, timeout=1) as ser:
                q.put(("status", f"Connected to {port}"))
                while True:
                    line = ser.readline().decode("utf-8", errors="ignore").strip()
                    if not line:
                        continue
                    m = LINE_RE.match(line)
                    if m:
                        q.put(("reading", (m["name"].strip(), float(m["hz"]),
                                           float(m["target"]), float(m["cents"]))))
                    else:
                        q.put(("status", line))
        except serial.SerialException as e:
            q.put(("status", f"{port}: {e}. Retrying..."))
            time.sleep(2)


class TunerApp:
    W, H = 560, 420

    def __init__(self, root, port):
        self.root = root
        self.q = queue.Queue()
        self.last_reading = 0.0
        root.title("ESP32 Guitar Tuner")
        root.configure(bg=BG)
        root.resizable(False, False)

        self.c = tk.Canvas(root, width=self.W, height=self.H, bg=BG, highlightthickness=0)
        self.c.pack()
        self.cx, self.cy, self.r = self.W / 2, 290, 210
        self.draw_scale()

        self.needle = self.c.create_line(self.cx, self.cy, self.cx, self.cy - self.r + 20,
                                         width=4, fill=DIM, capstyle="round")
        self.c.create_oval(self.cx - 9, self.cy - 9, self.cx + 9, self.cy + 9, fill=FG, outline="")
        self.t_string = self.c.create_text(self.cx, 40, text="Pluck a string",
                                           fill=FG, font=("Segoe UI", 26, "bold"))
        self.t_hz = self.c.create_text(self.cx, 325, text="", fill=FG, font=("Segoe UI", 16))
        self.t_action = self.c.create_text(self.cx, 360, text="", fill=DIM,
                                           font=("Segoe UI", 18, "bold"))
        self.t_status = self.c.create_text(10, self.H - 12, anchor="w", text="",
                                           fill=DIM, font=("Segoe UI", 9))

        threading.Thread(target=reader, args=(port, self.q), daemon=True).start()
        self.poll()

    def angle(self, cents):
        # -50..+50 cents -> -60..+60 degrees from vertical
        return math.radians(max(-50, min(50, cents)) * 60 / 50)

    def point(self, cents, radius):
        a = self.angle(cents)
        return self.cx + radius * math.sin(a), self.cy - radius * math.cos(a)

    def draw_scale(self):
        # green "in tune" zone
        a = IN_TUNE_CENTS * 60 / 50
        self.c.create_arc(self.cx - self.r, self.cy - self.r, self.cx + self.r, self.cy + self.r,
                          start=90 - a, extent=2 * a, style="arc", outline=GREEN, width=10)
        for cents in range(-50, 51, 10):
            x1, y1 = self.point(cents, self.r - 12)
            x2, y2 = self.point(cents, self.r + 6)
            self.c.create_line(x1, y1, x2, y2, fill=FG if cents == 0 else DIM,
                               width=3 if cents == 0 else 2)
            tx, ty = self.point(cents, self.r + 22)
            self.c.create_text(tx, ty, text=f"{cents:+d}" if cents else "0",
                               fill=DIM, font=("Segoe UI", 9))
        lx, ly = self.point(-50, self.r - 40)
        rx, ry = self.point(50, self.r - 40)
        self.c.create_text(lx + 25, ly, text="LOW", fill=DIM, font=("Segoe UI", 10, "bold"))
        self.c.create_text(rx - 25, ry, text="HIGH", fill=DIM, font=("Segoe UI", 10, "bold"))

    def show(self, name, hz, target, cents):
        off = abs(cents)
        if off <= IN_TUNE_CENTS:
            color, action = GREEN, "IN TUNE"
        elif cents < 0:
            color, action = (YELLOW if off < 20 else RED), "Too low - tighten (raise pitch)"
        else:
            color, action = (YELLOW if off < 20 else RED), "Too high - loosen (lower pitch)"
        x, y = self.point(cents, self.r - 20)
        self.c.coords(self.needle, self.cx, self.cy, x, y)
        self.c.itemconfig(self.needle, fill=color)
        self.c.itemconfig(self.t_string, text=name, fill=color)
        self.c.itemconfig(self.t_hz, text=f"{hz:.2f} Hz   (target {target:.2f})   {cents:+.1f} cents")
        self.c.itemconfig(self.t_action, text=action, fill=color)

    def idle(self):
        self.c.coords(self.needle, self.cx, self.cy, self.cx, self.cy - self.r + 20)
        self.c.itemconfig(self.needle, fill=DIM)
        self.c.itemconfig(self.t_string, text="Pluck a string", fill=FG)
        self.c.itemconfig(self.t_hz, text="")
        self.c.itemconfig(self.t_action, text="")

    def poll(self):
        while not self.q.empty():
            kind, data = self.q.get()
            if kind == "reading":
                self.last_reading = time.time()
                self.show(*data)
            else:
                self.c.itemconfig(self.t_status, text=data[:90])
        if self.last_reading and time.time() - self.last_reading > IDLE_AFTER_S:
            self.last_reading = 0.0
            self.idle()
        self.root.after(30, self.poll)


def main():
    port = sys.argv[1] if len(sys.argv) > 1 else find_port()
    if not port:
        sys.exit("No ESP32 serial port found. Plug it in, or run: python tuner_viewer.py COM6")
    root = tk.Tk()
    TunerApp(root, port)
    root.mainloop()


if __name__ == "__main__":
    main()
