
import math
import time
import tkinter as tk
from tkinter import font as tkfont
from typing import NamedTuple

try:
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

PANEL, GRAVITY, MASS = 365, 9.8, 2.0

RED, BLUE, PURPLE = (255, 85, 85), (70, 160, 255), (200, 110, 255)
GREEN, YELLOW, ORANGE = (60, 235, 130), (255, 210, 60), (255, 165, 0)
ACCENT, WHITE, GRAY = (64, 224, 208), (255, 255, 255), (140, 140, 150)
SURFACE, HOVER, DARK = (24, 33, 52), (43, 60, 92), (10, 14, 34)

HELP = ["BANTUAN", "", "SERET UJUNG PANAH : UBAH VEKTOR", "SHIFT + SERET : TEMPEL KE GRID",
        "N / INPUT ANGKA : KETIK KOORDINAT", "SCROLL : ZOOM", "WASD : A   PANAH : B   IJKL : C",
        "1-6 : MODE   T : VEKTOR C   M : METODE", "F1 F2 F3 : CONTOH KASUS   R : RESET",
        "SPASI : TEMBAK   F11 : LAYAR PENUH", "", "KLIK DI MANA SAJA UNTUK MENUTUP"]


class Vec(NamedTuple):
    x: float = 0.0
    y: float = 0.0

    def __add__(self, o): return Vec(self.x + o.x, self.y + o.y)
    def __sub__(self, o): return Vec(self.x - o.x, self.y - o.y)
    def __mul__(self, k): return Vec(self.x * k, self.y * k)
    def __truediv__(self, k): return Vec(self.x / k, self.y / k)
    def length(self): return math.hypot(self.x, self.y)
    def angle(self): return math.atan2(self.y, self.x)
    def dot(self, o): return self.x * o.x + self.y * o.y
    def cross(self, o): return self.x * o.y - self.y * o.x


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def rgb(color, alpha=1.0, base=(18, 16, 48)):
    """Tkinter tidak punya transparansi, jadi warna dicampur dengan warna latar."""
    alpha = clamp(alpha, 0, 1)
    return "#%02x%02x%02x" % tuple(int(b + (c - b) * alpha) for c, b in zip(color, base))


class App:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Simulasi Vektor Fisika 2D - Python")
        self.root.geometry("1280x760")
        self.fullscreen = True
        self.root.attributes("-fullscreen", True)
        self.cv = tk.Canvas(self.root, highlightthickness=0, bg="#0c1220")
        self.cv.pack(fill="both", expand=True)

        self.fonts, self.held, self.hits = {}, {}, []
        self.mode, self.parallelogram, self.use_c = 1, True, False
        self.mouse, self.drag, self.slider = (0, 0), None, (0, 0, 1, 1)
        self.show_help, self.fields, self.active, self.error = False, None, 0, ""
        self.ox = self.oy = 0
        self.t, self.last = 0.0, time.perf_counter()
        self.reset_all()

        r = self.root
        r.bind("<KeyPress>", self.key_down)
        r.bind("<KeyRelease>", lambda e: self.held.pop(e.keycode, None))
        r.bind("<FocusOut>", lambda e: self.held.clear())
        self.cv.bind("<ButtonPress-1>", self.mouse_down)
        self.cv.bind("<ButtonRelease-1>", lambda e: setattr(self, "drag", None))
        self.cv.bind("<Motion>", self.mouse_move)
        r.bind("<MouseWheel>", lambda e: self.zoom(1 if e.delta > 0 else -1))
        r.bind("<Button-4>", lambda e: self.zoom(1))
        r.bind("<Button-5>", lambda e: self.zoom(-1))
        r.after(50, self.tick)

    def reset_all(self):
        self.a, self.b, self.c = Vec(4, 3), Vec(-2, 4), Vec(3, -2)
        self.k, self.scale = 1.5, 42.0
        self.reset_object()
        self.reset_projectile()

    def reset_object(self):
        self.pos, self.vel, self.trail = Vec(), Vec(), []

    def v0(self):
        return Vec(max(1, abs(self.a.x)) * 2.2, max(2, abs(self.a.y)) * 2.5)

    def reset_projectile(self):
        self.launched, self.ptime = False, 0.0
        self.ppos, self.pvel, self.ptrail = Vec(-8, 0), self.v0(), []

    def toggle_launch(self):
        was = self.launched
        self.reset_projectile()
        self.launched = not was

    def set_mode(self, m):
        self.mode = m
        if m == 5:
            self.reset_object()
        if m == 6:
            self.reset_projectile()

    def preset(self, n):
        self.use_c = False
        self.a, self.b = [(Vec(4, 3), Vec(-4, -3)), (Vec(4, 0), Vec(0, 3)),
                          (Vec(3, 2), Vec(6, 4))][n - 1]
        self.reset_object()

    def total(self):
        return self.a + self.b + self.c if self.use_c else self.a + self.b

    def zoom(self, step):
        self.scale = clamp(self.scale + 4 * step, 20, 85)

    def open_input(self):
        values = (*self.a, *self.b, *self.c, self.k)
        self.fields = [f"{v:.2f}".rstrip("0").rstrip(".") for v in values]
        self.active, self.error, self.show_help, self.drag = 0, "", False, None

    def apply_input(self):
        try:
            v = [float(s or 0) for s in self.fields]
        except ValueError:
            self.error = "FORMAT ANGKA TIDAK VALID!"
            return
        self.a, self.b, self.c = (Vec(clamp(v[i], -16, 16), clamp(v[i + 1], -11, 11))
                                  for i in (0, 2, 4))
        self.k = clamp(v[6], -3, 3)
        self.reset_object()
        self.reset_projectile()
        self.fields = None

    def shift(self):
        return any(k.startswith("shift") for k in self.held.values())

    def key_down(self, e):
        key = e.keysym.lower()
        new = e.keycode not in self.held
        self.held[e.keycode] = key
        if not new:
            return "break"
        if self.fields is not None:
            s = self.fields[self.active]
            if key == "escape":
                self.fields = None
            elif key in ("tab", "iso_left_tab"):
                self.active = (self.active + (-1 if self.shift() else 1)) % 7
            elif key in ("return", "kp_enter"):
                self.apply_input()
            elif key == "backspace":
                self.fields[self.active] = s[:-1]
            elif e.char and len(s) < 8:
                if e.char in "0123456789" or (e.char == "-" and not s):
                    self.fields[self.active] = s + e.char
                elif e.char in ".," and "." not in s:
                    self.fields[self.active] = (s or "0") + "."
        elif key == "escape":
            self.root.destroy()
        elif key == "f11":
            self.fullscreen = not self.fullscreen
            self.root.attributes("-fullscreen", self.fullscreen)
        elif len(key) == 1 and key in "123456":
            self.set_mode(int(key))
        elif key == "m":
            self.parallelogram = not self.parallelogram
        elif key == "t":
            self.use_c = not self.use_c
        elif key == "h":
            self.show_help = not self.show_help
        elif key == "n":
            self.open_input()
        elif key in ("f1", "f2", "f3"):
            self.preset(int(key[1]))
        elif key == "r":
            self.reset_all()
        elif key == "space" and self.mode == 6:
            self.toggle_launch()
        return "break"

    def mouse_down(self, e):
        self.mouse = (e.x, e.y)
        if self.show_help:
            self.show_help = False
            return
        for x, y, w, h, action in reversed(self.hits):
            if x <= e.x < x + w and y <= e.y < y + h:
                action()
                return
        if self.fields is not None or e.x < PANEL:
            return
        x, y, w, h = self.slider
        if self.mode == 4 and x <= e.x <= x + w and y <= e.y <= y + h:
            self.drag = "k"
        else:
            names = ("a", "b", "c") if self.use_c else ("a", "b")
            self.drag = next((n for n in names
                              if math.dist(self.screen(getattr(self, n)), self.mouse) <= 20), None)
        self.mouse_move(e)

    def mouse_move(self, e):
        self.mouse = (e.x, e.y)
        if self.drag == "k":
            x, _, w, _ = self.slider
            self.k = clamp(-3 + 6 * (e.x - x) / w, -3, 3)
        elif self.drag:
            wx, wy = (e.x - self.ox) / self.scale, (self.oy - e.y) / self.scale
            if self.shift():
                wx, wy = round(wx * 2) / 2, round(wy * 2) / 2
            setattr(self, self.drag, Vec(clamp(wx, -16, 16), clamp(wy, -11, 11)))

    def update(self, dt):
        keys = set(self.held.values())
        if self.fields is None:
            if keys & {"plus", "equal", "kp_add"}:
                self.k = min(3, self.k + dt)
            if keys & {"minus", "kp_subtract"}:
                self.k = max(-3, self.k - dt)
            controls = [("a", "w", "s", "a", "d"), ("b", "up", "down", "left", "right")]
            if self.use_c:
                controls.append(("c", "i", "k", "j", "l"))
            for name, up, down, left, right in controls:
                move = Vec((right in keys) - (left in keys), (up in keys) - (down in keys))
                setattr(self, name, getattr(self, name) + move * (3.5 * dt))

        if self.mode == 5:  # Hukum II Newton: a = F / m
            self.vel += self.total() / MASS * dt
            self.pos += self.vel * dt
            (x, y), (vx, vy) = self.pos, self.vel
            if abs(x) > 12:
                x, vx = math.copysign(12, x), -vx * 0.7
            if abs(y) > 8.5:
                y, vy = math.copysign(8.5, y), -vy * 0.7
            self.pos, self.vel = Vec(x, y), Vec(vx, vy)
            self.trail = (self.trail + [self.pos])[-220:]

        if self.mode == 6 and self.launched:  # GLB di sumbu X, GLBB di sumbu Y
            self.ptime += dt
            self.pvel += Vec(0, -GRAVITY * dt)
            self.ppos += self.pvel * dt
            self.ptrail.append(self.ppos)
            if self.ppos.y <= 0 and self.ptime > 0.1:
                self.ppos = Vec(self.ppos.x, 0)
                self.launched = False

    def screen(self, v):
        return (self.ox + v.x * self.scale, self.oy - v.y * self.scale)

    def line(self, p, q, color, width=1):
        self.cv.create_line(*p, *q, fill=color, width=width)

    def dot(self, p, r, color):
        self.cv.create_oval(p[0] - r, p[1] - r, p[0] + r, p[1] + r, fill=color, outline="")

    def round_rect(self, x, y, w, h, r, fill, outline=""):
        r = min(r, w / 2, h / 2)
        x2, y2 = x + w, y + h
        points = [x+r, y, x+r, y, x2-r, y, x2-r, y, x2, y, x2, y+r, x2, y+r, x2, y2-r, x2, y2-r,
                  x2, y2, x2-r, y2, x2-r, y2, x+r, y2, x+r, y2, x, y2, x, y2-r, x, y2-r,
                  x, y+r, x, y+r, x, y]
        self.cv.create_polygon(points, smooth=True, fill=fill, outline=outline)

    def font(self, size):
        if size not in self.fonts:
            self.fonts[size] = tkfont.Font(family="Segoe UI", size=-size, weight="bold")
        return self.fonts[size]

    def text(self, x, y, s, color=WHITE, size=13, anchor="nw"):
        self.cv.create_text(x, y, text=s, fill=rgb(color), font=self.font(size), anchor=anchor)

    def dashed(self, p, q, color):
        dist = math.dist(p, q)
        if dist < 1:
            return
        ux, uy = (q[0] - p[0]) / dist, (q[1] - p[1]) / dist
        for d in range(0, int(dist), 14):
            end = min(d + 8, dist)
            self.line((p[0] + ux * d, p[1] + uy * d), (p[0] + ux * end, p[1] + uy * end), color, 2)

    def arrow(self, p, q, color, width, label, alpha=1.0):
        dist = math.dist(p, q)
        if dist > 4:
            neck = (q[0] - (q[0] - p[0]) * min(1, 18 / dist), q[1] - (q[1] - p[1]) * min(1, 18 / dist))
            self.line(p, neck, rgb(color, 0.3 * alpha), width * 2.5)
            self.cv.create_line(*p, *q, fill=rgb(color, alpha), width=width + 1,
                                arrow="last", arrowshape=(18, 20, 9))
            for i in range(3):  # titik cahaya mengalir
                f = (self.t * 0.6 + i / 3) % 1
                self.dot((p[0] + (neck[0] - p[0]) * f, p[1] + (neck[1] - p[1]) * f), 2.5, "#dddddd")
        w = self.font(12).measure(label) + 18
        self.round_rect(q[0] + 10, q[1] - 28, w, 24, 12, rgb(DARK), rgb(color, alpha))
        self.text(q[0] + 10 + w / 2, q[1] - 16, label, size=12, anchor="center")

    def handle(self, v, color, name):
        p = self.screen(v)
        over = self.drag == name or math.dist(p, self.mouse) <= 20
        self.dot(p, 20 if over else 13 + 2 * math.sin(self.t * 3), rgb(color, 0.3))
        self.dot(p, 10 if over else 7, rgb(color))
        self.dot(p, 3, "#ffffff")
        if over:
            s = f"({v.x:.2f}, {v.y:.2f})"
            w = self.font(12).measure(s) + 16
            self.round_rect(p[0] + 16, p[1] + 12, w, 24, 6, rgb(SURFACE))
            self.text(p[0] + 16 + w / 2, p[1] + 24, s, size=12, anchor="center")

    def button(self, x, y, w, h, label, action, active=False):
        over = x <= self.mouse[0] < x + w and y <= self.mouse[1] < y + h
        fill = ACCENT if active else HOVER if over else SURFACE
        self.round_rect(x, y - 3 * over, w, h, 14, rgb(fill), rgb(ACCENT, 0.7 if over or active else 0.2))
        self.text(x + w / 2, y + h / 2 - 3 * over, label, (8, 20, 30) if active else WHITE, 13, "center")
        self.hits.append((x, y, w, h, action))

    def draw_trail(self, points, color, fade):
        for i in range(0, len(points) - 1, 10):
            coords = [z for v in points[i:i + 11] for z in self.screen(v)]
            alpha = (i + 10) / len(points) if fade else 0.8
            self.cv.create_line(coords, fill=rgb(color, alpha), width=2.5)

    def draw_background(self, W, H):
        for i in range(40):
            self.cv.create_rectangle(0, H * i / 40, W, H * (i + 1) / 40 + 1,
                                     fill=rgb((4, 12, 30), i / 39, (34, 20, 72)), outline="")
        for i in range(90):  # bintang
            p = ((i * 193.7 + self.t * (4 + i % 7)) % W, (i * 89.3) % H)
            self.dot(p, 1 + i % 3 * 0.5, rgb(WHITE, 0.25 + 0.2 * math.sin(self.t * 2 + i)))
        for n in range(-40, 41):
            color = rgb(ACCENT, 0.8) if n == 0 else rgb((110, 140, 255), 0.2 if n % 2 == 0 else 0.08)
            sx, sy = self.ox + n * self.scale, self.oy - n * self.scale
            if PANEL < sx < W:
                self.line((sx, 0), (sx, H), color, 2 if n == 0 else 1)
                if n and n % 2 == 0:
                    self.text(sx - 6, self.oy + 8, str(n), GRAY, 11)
            if 0 < sy < H:
                self.line((PANEL, sy), (W, sy), color, 2 if n == 0 else 1)
                if n and n % 2 == 0:
                    self.text(self.ox + 8, sy - 6, str(n), GRAY, 11)
        f = (self.t * 0.4) % 1  # cincin radar
        r = f * 320
        self.cv.create_oval(self.ox - r, self.oy - r, self.ox + r, self.oy + r,
                            outline=rgb(ACCENT, 1 - f), width=2)

    def draw_scene(self, W):
        o = (self.ox, self.oy)
        a, b, c = self.a, self.b, self.c
        sa, sb, sc = self.screen(a), self.screen(b), self.screen(c)
        if self.mode <= 4:  # busur sudut
            for r, start, end, color in ((38, a.angle(), b.angle(), (255, 220, 90)),
                                         (24, 0, a.angle(), (255, 100, 100))):
                extent = (math.degrees(end - start) + 180) % 360 - 180
                self.cv.create_arc(o[0] - r, o[1] - r, o[0] + r, o[1] + r, start=math.degrees(start),
                                   extent=extent, style="arc", outline=rgb(color, 0.7), width=2)

        if self.mode == 1:  # penjumlahan
            r = self.screen(self.total())
            if self.parallelogram and not self.use_c:
                self.dashed(sa, r, rgb(BLUE, 0.65))
                self.dashed(sb, r, rgb(RED, 0.65))
                self.arrow(o, sb, BLUE, 3.5, "B")
            else:
                ab = self.screen(a + b)
                self.arrow(sa, ab, BLUE, 3.5, "B")
                if self.use_c:
                    self.arrow(o, sc, PURPLE, 2, "C", 0.5)
                    self.arrow(ab, r, PURPLE, 3.5, "C")
            self.arrow(o, sa, RED, 3.5, "A")
            self.arrow(o, r, GREEN, 4.5, "R = A + B + C" if self.use_c else "R = A + B")
        elif self.mode == 2:  # pengurangan
            neg, d = self.screen(b * -1), self.screen(a - b)
            self.arrow(o, sb, BLUE, 2.5, "B", 0.5)
            self.arrow(o, neg, (190, 120, 255), 3.2, "-B")
            self.dashed(sa, d, rgb((190, 120, 255), 0.65))
            self.dashed(neg, d, rgb(RED, 0.65))
            self.arrow(o, sa, RED, 3.5, "A")
            self.arrow(o, d, YELLOW, 4.5, "D = A - B")
        elif self.mode == 3:  # komponen
            for v, tip, light, name in ((a, sa, (255, 150, 150), "A"), (b, sb, (150, 210, 255), "B")):
                for part, axis in ((Vec(v.x, 0), "X"), (Vec(0, v.y), "Y")):
                    p = self.screen(part)
                    self.dashed(tip, p, rgb(light, 0.7))
                    self.arrow(o, p, light, 3, name + axis)
            self.arrow(o, sa, RED, 4, "A")
            self.arrow(o, sb, BLUE, 4, "B")
        elif self.mode == 4:  # skalar & vektor satuan
            unit = a / a.length() if a.length() > 0.0001 else Vec()
            self.arrow(o, self.screen(a * self.k), (255, 190, 50), 4.5, f"K*A ({self.k:.1f}A)")
            self.arrow(o, sa, RED, 3, "A", 0.75)
            self.arrow(o, self.screen(unit), (80, 255, 220), 4, "U (SATUAN)")
        elif self.mode == 5:  # Newton
            self.draw_trail(self.trail, (80, 230, 160), True)
            px, py = self.screen(self.pos)
            self.cv.create_rectangle(px - 15, py - 15, px + 15, py + 15, fill="#f0f5ff", outline="")
            forces = [(a, RED, 3, "F1"), (b, BLUE, 3, "F2")]
            if self.use_c:
                forces.append((c, PURPLE, 3, "F3"))
            forces.append((self.total(), GREEN, 4, "F TOTAL"))
            s = self.scale * 0.45
            for f, color, width, label in forces:
                self.arrow((px, py), (px + f.x * s, py - f.y * s), color, width, label)
        else:  # parabola
            self.line((PANEL, self.oy), (W, self.oy), rgb((110, 200, 120)), 3)
            self.draw_trail(self.ptrail, (255, 210, 90), False)
            v = self.pvel if self.launched else self.v0()
            px, py = self.screen(self.ppos)
            self.cv.create_rectangle(px - 10, py - 10, px + 10, py + 10, fill="#ffa500", outline="")
            s = self.scale * 0.22
            vx, vy, end = (px + v.x * s, py), (px, py - v.y * s), (px + v.x * s, py - v.y * s)
            self.dashed(end, vx, rgb((120, 200, 255), 0.6))
            self.dashed(end, vy, rgb((255, 120, 120), 0.6))
            self.arrow((px, py), vx, (80, 180, 255), 3, "VX")
            self.arrow((px, py), vy, (255, 100, 100), 3, "VY")
            self.arrow((px, py), end, GREEN, 4, "V")

        if self.mode != 6:
            self.handle(a, (255, 120, 120), "a")
            self.handle(b, (120, 190, 255), "b")
            if self.use_c:
                self.handle(c, (210, 130, 255), "c")

    def draw_panel(self, H):
        self.cv.create_rectangle(0, 0, PANEL, H, fill="#080a1c", outline="")
        self.line((PANEL, 0), (PANEL, H), rgb(ACCENT), 2)
        self.text(18, 14, "LAB VEKTOR", ACCENT, 30)
        self.text(18, 54, "Simulasi fisika 2D interaktif", (211, 211, 211))

        def info(v):
            return f"|v| = {v.length():.2f}    sudut = {math.degrees(v.angle()):.1f}°"

        def pair(v):
            return f"({v.x:.2f}, {v.y:.2f})"

        a, b = self.a, self.b
        cards = [("A  " + pair(a), (255, 90, 130), [info(a)]),
                 ("B  " + pair(b), (80, 170, 255), [info(b)])]
        if self.use_c:
            cards.append(("C  " + pair(self.c), (200, 120, 255), [info(self.c)]))
        r = a - b if self.mode == 2 else self.total()
        cards.append((("Selisih  " if self.mode == 2 else "Resultan  ") + pair(r), GREEN, [info(r)]))
        lengths = a.length() * b.length()
        cos = clamp(a.dot(b) / lengths, -1, 1) if lengths > 0 else 0
        cards.append(("Perkalian A dan B", ACCENT, [f"Dot = {a.dot(b):.2f}", f"Cross = {a.cross(b):.2f} k",
                                                    f"Sudut apit = {math.degrees(math.acos(cos)):.1f}°"]))
        if self.mode == 4:
            cards.append((f"Skalar k = {self.k:.2f}", ORANGE, [f"|kA| = {(a * self.k).length():.2f}"]))
        if self.mode == 5:
            acc = r / MASS
            cards.append((f"Benda {MASS:.1f} kg", (144, 238, 144),
                          [f"Posisi ({self.pos.x:.1f}, {self.pos.y:.1f}) m",
                           f"a = ({acc.x:.2f}, {acc.y:.2f}) m/s²"]))
        if self.mode == 6:
            cards.append(("Gerak parabola", ORANGE, [f"v0 = {self.v0().length():.2f} m/s",
                                                     f"Waktu = {self.ptime:.2f} s", "Spasi untuk menembak"]))
        y = 80
        for title, color, lines in cards:
            h = 36 + len(lines) * 21
            self.round_rect(14, y, PANEL - 28, h, 14, "#1a1c2d")
            self.round_rect(14, y + 8, 5, h - 16, 2, rgb(color))
            self.text(32, y + 8, title, color, 15)
            for i, s in enumerate(lines):
                self.text(32, y + 31 + i * 21, s)
            y += h + 8

    def draw_controls(self, W, H):
        self.hits = []
        left, width, bottom = PANEL + 12, W - PANEL - 24, H - 52
        tabs = ("1 TAMBAH", "2 KURANG", "3 KOMPONEN", "4 SKALAR", "5 NEWTON", "6 PARABOLA")
        for i, label in enumerate(tabs):
            self.button(left + i * width / 6, 12, width / 6 - 6, 38, label,
                        lambda m=i + 1: self.set_mode(m), self.mode == i + 1)
        actions = [
            ("INPUT ANGKA", self.open_input, False),
            ("VEKTOR C", lambda: setattr(self, "use_c", not self.use_c), self.use_c),
            ("J.GENJANG" if self.parallelogram else "POLIGON",
             lambda: setattr(self, "parallelogram", not self.parallelogram), False),
            ("SETIMBANG", lambda: self.preset(1), False),
            ("TEGAK LURUS", lambda: self.preset(2), False),
            ("SEJAJAR", lambda: self.preset(3), False),
            ("RESET", self.reset_all, False),
            ("BANTUAN", lambda: setattr(self, "show_help", True), False)]
        if self.mode == 6:
            actions.insert(0, ("ULANGI" if self.launched else "TEMBAK!", self.toggle_launch, True))
        w = width / len(actions)
        for i, (label, action, active) in enumerate(actions):
            self.button(left + i * w, bottom, w - 6, 40, label, action, active)
        self.slider = (left + width / 4, bottom - 46, max(1, width / 2), 28)
        if self.mode == 4:
            x, y, sw, _ = self.slider
            self.round_rect(x, y + 11, sw, 6, 3, rgb(HOVER))
            self.dot((x + (self.k + 3) / 6 * sw, y + 14), 11, "#ffa500")
            self.text(x + sw + 18, y + 4, f"K = {self.k:.2f}", ORANGE, 17)
        self.text(PANEL + 14, 60, "SERET UJUNG PANAH ATAU KLIK 'INPUT ANGKA' (N)", GRAY, 12)

    def draw_input(self, W, H):
        w, h = 440, 340
        x, y = PANEL + (W - PANEL - w) / 2, max(70, (H - h) / 2)

        def close():
            self.fields = None

        self.cv.create_rectangle(0, 0, W, H, fill="black", stipple="gray50", outline="")
        self.hits = [(0, 0, W, H, close), (x, y, w, h, lambda: None)]
        self.round_rect(x, y, w, h, 18, rgb(SURFACE), rgb(ACCENT, 0.5))
        self.text(x + 28, y + 22, "INPUT KOORDINAT VEKTOR", ACCENT, 17)
        colors = [(255, 110, 110)] * 2 + [(100, 180, 255)] * 2 + [(200, 130, 255)] * 2 + [ORANGE]
        for i, label in enumerate(("AX:", "AY:", "BX:", "BY:", "CX:", "CY:", "K:")):
            fx, fy = x + 90 + 170 * (i % 2), y + 66 + 46 * (i // 2)
            self.text(fx - 42, fy + 6, label, colors[i], 15)
            self.round_rect(fx, fy, 120, 32, 6, "#0e1422", rgb(ACCENT if i == self.active else HOVER))
            cursor = "_" if i == self.active and int(self.t * 2) % 2 == 0 else ""
            self.text(fx + 10, fy + 6, self.fields[i] + cursor, size=15)
            self.hits.append((fx, fy, 120, 32, lambda i=i: setattr(self, "active", i)))
        self.text(x + 28, y + 248, "TAB: PINDAH   ENTER: TERAPKAN", GRAY, 12)
        if self.error:
            self.text(x + 28, y + 266, self.error, (255, 100, 100), 12)
        self.button(x + 40, y + h - 56, 170, 38, "TERAPKAN", self.apply_input, True)
        self.button(x + w - 210, y + h - 56, 170, 38, "TUTUP", close)

    def draw_help(self, W, H):
        self.cv.create_rectangle(0, 0, W, H, fill="black", stipple="gray50", outline="")
        x, y = W / 2 - 270, H / 2 - 170
        self.round_rect(x, y, 540, 340, 20, rgb(SURFACE))
        for i, s in enumerate(HELP):
            self.text(x + 28, y + 22 + i * 25, s, ACCENT if i == 0 else WHITE, 16)

    def tick(self):
        now = time.perf_counter()
        dt, self.last = min(now - self.last, 0.05), now
        self.t += dt
        self.update(dt)
        self.cv.delete("all")
        W, H = self.cv.winfo_width(), self.cv.winfo_height()
        self.ox, self.oy = PANEL + (W - PANEL) / 2, H * 0.52
        self.draw_background(W, H)
        self.draw_scene(W)
        self.draw_panel(H)
        self.draw_controls(W, H)
        if self.fields is not None:
            self.draw_input(W, H)
        elif self.show_help:
            self.draw_help(W, H)
        self.root.after(16, self.tick)


if __name__ == "__main__":
    App().root.mainloop()
