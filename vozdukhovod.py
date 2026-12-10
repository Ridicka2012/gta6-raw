# -*- coding: utf-8 -*-
"""
Конструктор схемы вертикального воздуховода (стояка).

Однофайловый визуальный редактор: слева панель инструментов, справа белый
холст (Canvas) с прокруткой. Масштаб: 1 м = 40 пикселей, слева разметка
в метрах, фоновая сетка с шагом 0,5 м. Программа ничего не считает — только
рисует схему, сохраняет/загружает её в JSON и экспортирует в PNG.

Запуск:
    python vozdukhovod.py
или двойной клик по файлу (если Python установлен и связан с .py файлами).

Используются только стандартные библиотеки: tkinter, json, math, struct,
zlib, binascii.
"""

import binascii
import json
import math
import struct
import zlib
import tkinter as tk
from tkinter import filedialog, messagebox

# -------------------- Настройки рисования --------------------
PX_PER_M = 40          # масштаб: 1 метр = 40 пикселей
X0 = 170               # x-координата оси стояка на холсте
Y0 = 70                # y-координата верха стояка (отметка 0 м)
CANVAS_W = 900         # ширина холста, пикселей
CANVAS_PAD_BOTTOM = 80 # поле снизу схемы, пикселей
MIN_SPACING = 0.3      # минимальное расстояние между элементами, м
MIN_BRANCH = 0.1       # минимальная длина отвода, м
MAX_BRANCH = 6.0       # максимальная длина отвода, м
MIN_RISER = 1.0        # минимальная длина стояка, м
DEFAULT_LENGTH = 10.0  # начальная длина стояка, м

# Цвета
COL_STOK = "#222222"   # стояк, стрелка, заглушка
COL_ITEM = "#1f5fbf"   # тройники и крестовины
COL_GRID_MAJOR = "#eeeeee"
COL_GRID_MINOR = "#f7f7f7"
COL_RULER = "#666666"
COL_TEXT = "#333333"


def fmt(x):
    """Форматирует число с точкой: 2.5 -> '2.5', 3.0 -> '3'."""
    return f"{x:g}"


# -------------------- Векторный шрифт для экспорта в PNG --------------------
# Каждый глиф — список штрихов; штрих — список точек в квадрате 1x1
# (x: 0..1 слева направо, y: 0..1 сверху вниз). Ширина глифа — 0.62 em.
_FONT = {
    "0": [[(0.15, 0.05), (0.85, 0.05), (0.85, 0.95), (0.15, 0.95), (0.15, 0.05)]],
    "1": [[(0.28, 0.72), (0.52, 0.05), (0.52, 0.95)], [(0.22, 0.95), (0.82, 0.95)]],
    "2": [[(0.15, 0.18), (0.22, 0.05), (0.78, 0.05), (0.85, 0.18),
           (0.85, 0.35), (0.15, 0.95), (0.85, 0.95)]],
    "3": [[(0.15, 0.05), (0.85, 0.05), (0.55, 0.48), (0.85, 0.55),
           (0.78, 0.95), (0.18, 0.95)]],
    "4": [[(0.68, 0.95), (0.68, 0.05), (0.15, 0.62), (0.90, 0.62)]],
    "5": [[(0.85, 0.05), (0.20, 0.05), (0.15, 0.48), (0.78, 0.50),
           (0.85, 0.95), (0.18, 0.95)]],
    "6": [[(0.82, 0.08), (0.25, 0.05), (0.15, 0.95), (0.80, 0.95),
           (0.85, 0.50), (0.15, 0.50), (0.20, 0.05)]],
    "7": [[(0.15, 0.05), (0.85, 0.05), (0.42, 0.95)]],
    "8": [[(0.20, 0.05), (0.80, 0.05), (0.85, 0.50), (0.80, 0.95),
           (0.20, 0.95), (0.15, 0.50), (0.20, 0.05)],
          [(0.15, 0.50), (0.85, 0.50)]],
    "9": [[(0.85, 0.05), (0.20, 0.05), (0.15, 0.50), (0.85, 0.50),
           (0.85, 0.95), (0.15, 0.95)]],
    ".": [[(0.20, 0.90), (0.20, 0.90)]],
    ",": [[(0.30, 0.85), (0.15, 1.00)]],
    ":": [[(0.20, 0.30), (0.20, 0.30)], [(0.20, 0.85), (0.20, 0.85)]],
    "-": [[(0.10, 0.50), (0.90, 0.50)]],
    " ": [],
    "Т": [[(0.05, 0.05), (0.95, 0.05)], [(0.50, 0.05), (0.50, 0.95)]],
    "К": [[(0.15, 0.05), (0.15, 0.95)], [(0.88, 0.05), (0.15, 0.52)],
          [(0.38, 0.34), (0.90, 0.95)]],
    "н": [[(0.15, 0.05), (0.15, 0.95)], [(0.85, 0.05), (0.85, 0.95)],
          [(0.15, 0.52), (0.85, 0.52)]],
    "и": [[(0.15, 0.05), (0.15, 0.95), (0.85, 0.05), (0.85, 0.95)]],
    "з": [[(0.15, 0.05), (0.85, 0.05), (0.50, 0.50), (0.85, 0.95), (0.15, 0.95)]],
    "м": [[(0.08, 0.95), (0.08, 0.05), (0.50, 0.62), (0.92, 0.05), (0.92, 0.95)]],
}
_FONT_ADV = {" ": 0.35, ".": 0.30, ",": 0.30, ":": 0.30, "-": 0.50}
_FONT_W = 0.62  # ширина глифа в em


def _rgb(col):
    """Приводит цвет ('#rrggbb' или (r,g,b)) к кортежу (r,g,b)."""
    if isinstance(col, str):
        col = col.lstrip("#")
        return tuple(int(col[i:i + 2], 16) for i in (0, 2, 4))
    return tuple(col)


class PngCanvas:
    """
    Минимальный растеризатор: рисует ту же схему, что и Canvas, но в
    собственном буфере и сохраняет результат в PNG (без сторонних библиотек).
    """

    def __init__(self, width, height, bg=(255, 255, 255)):
        self.w = max(1, int(width))
        self.h = max(1, int(height))
        self.buf = bytearray(bytes(bg) * (self.w * self.h))

    # ---------- примитивы ----------
    def _px(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.buf[i:i + 3] = bytes(color)

    def _disc(self, cx, cy, r, color):
        r = int(r)
        if r < 0:
            return
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if dx * dx + dy * dy <= r * r:
                    self._px(cx + dx, cy + dy, color)

    def line(self, x1, y1, x2, y2, width, color):
        color = _rgb(color)
        x1, y1, x2, y2 = float(x1), float(y1), float(x2), float(y2)
        length = math.hypot(x2 - x1, y2 - y1)
        r = int(round(max(0.0, width) / 2.0))
        steps = max(1, int(length / max(0.5, r * 0.6)))
        for i in range(steps + 1):
            t = i / steps
            self._disc(int(round(x1 + (x2 - x1) * t)),
                       int(round(y1 + (y2 - y1) * t)), r, color)

    def circle(self, cx, cy, r, width, color, fill=None):
        color = _rgb(color)
        if fill:
            fr = int(round(r - width / 2.0))
            if fr > 0:
                self._disc(int(round(cx)), int(round(cy)), fr, _rgb(fill))
        steps = max(24, int(2 * math.pi * r * 1.5))
        pr = max(0, int(round(width / 2.0)))
        for i in range(steps):
            a = 2 * math.pi * i / steps
            self._disc(int(round(cx + r * math.cos(a))),
                       int(round(cy + r * math.sin(a))), pr, color)

    def polygon(self, pts, fill, outline=None, width=1):
        pts = [(float(x), float(y)) for x, y in pts]
        if fill:
            fill = _rgb(fill)
            ys = [p[1] for p in pts]
            y0, y1 = int(math.floor(min(ys))), int(math.ceil(max(ys)))
            n = len(pts)
            for y in range(y0, y1 + 1):
                xs = []
                for i in range(n):
                    xa, ya = pts[i]
                    xb, yb = pts[(i + 1) % n]
                    if (ya <= y < yb) or (yb <= y < ya):
                        xs.append(xa + (y - ya) * (xb - xa) / (yb - ya))
                xs.sort()
                for i in range(0, len(xs) - 1, 2):
                    for x in range(int(math.ceil(xs[i])), int(math.floor(xs[i + 1])) + 1):
                        self._px(x, y, fill)
        if outline:
            for i in range(len(pts)):
                xa, ya = pts[i]
                xb, yb = pts[(i + 1) % len(pts)]
                self.line(xa, ya, xb, yb, width, outline)

    def text(self, x, y, s, anchor="center", size=10, color=(0, 0, 0), bold=False):
        color = _rgb(color)
        size = float(size)
        widths = [_FONT_ADV.get(ch, _FONT_W) * size for ch in s]
        total = sum(widths)
        if anchor == "e":
            x0 = x - total
        elif anchor == "center":
            x0 = x - total / 2.0
        else:
            x0 = x
        top = y - size * 0.5
        pen = max(1, int(round(size * 0.11 * (1.6 if bold else 1.0))))
        cx = x0
        for ch, w in zip(s, widths):
            glyph = _FONT.get(ch)
            if glyph:
                for stroke in glyph:
                    pts = [(cx + px * _FONT_W * size, top + py * size)
                           for px, py in stroke]
                    for i in range(len(pts) - 1):
                        self.line(pts[i][0], pts[i][1], pts[i + 1][0],
                                  pts[i + 1][1], pen, color)
            cx += w

    # ---------- сохранение ----------
    def save(self, path):
        """Пишет буфер в PNG (RGB, 8 бит) через zlib — только stdlib."""
        raw = bytearray()
        row = self.w * 3
        for y in range(self.h):
            raw.append(0)  # фильтр None
            raw += self.buf[y * row:(y + 1) * row]
        comp = zlib.compress(bytes(raw), 6)

        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data +
                    struct.pack(">I", binascii.crc32(tag + data) & 0xFFFFFFFF))

        png = b"\x89PNG\r\n\x1a\n"
        png += chunk(b"IHDR", struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0))
        png += chunk(b"IDAT", comp)
        png += chunk(b"IEND", b"")
        with open(path, "wb") as f:
            f.write(png)


class InputDialog(tk.Toplevel):
    """
    Модальный диалог ввода: направление (необязательно) + одно или два поля
    длины. validate(values) возвращает (успех, результат, текст_ошибки).
    При неверном вводе диалог остаётся открытым и показывает подсказку —
    запрос повторяется, пока пользователь не введёт корректное значение
    или не нажмёт «Отмена».
    """

    def __init__(self, parent, title, prompt, validate,
                 with_direction=False, fields=("Длина, м:",)):
        super().__init__(parent)
        self.title(title)
        self.resizable(False, False)
        self.result = None
        self.validate = validate
        self.with_direction = with_direction
        self.side = tk.StringVar(value="вправо")  # направление по умолчанию

        row = 0
        tk.Label(self, text=prompt, wraplength=320, justify="left").grid(
            row=row, column=0, columnspan=2, padx=12, pady=(12, 4), sticky="w")
        row += 1

        if with_direction:
            frame = tk.Frame(self)
            frame.grid(row=row, column=0, columnspan=2, padx=12, sticky="w")
            tk.Label(frame, text="Направление отвода:").pack(side="left")
            tk.Radiobutton(frame, text="влево", variable=self.side,
                           value="влево").pack(side="left", padx=8)
            tk.Radiobutton(frame, text="вправо", variable=self.side,
                           value="вправо").pack(side="left", padx=8)
            row += 1

        self.entries = []
        for label in fields:
            tk.Label(self, text=label).grid(
                row=row, column=0, padx=12, pady=4, sticky="w")
            e = tk.Entry(self, width=12)
            e.grid(row=row, column=1, padx=12, pady=4, sticky="w")
            self.entries.append(e)
            row += 1

        self.error = tk.Label(self, text="", fg="red", wraplength=320, justify="left")
        self.error.grid(row=row, column=0, columnspan=2, padx=12, pady=(0, 4), sticky="w")
        row += 1

        btns = tk.Frame(self)
        btns.grid(row=row, column=0, columnspan=2, pady=10)
        tk.Button(btns, text="OK", width=10, command=self.ok).pack(side="left", padx=6)
        tk.Button(btns, text="Отмена", width=10, command=self.destroy).pack(side="left", padx=6)

        for e in self.entries:
            e.bind("<Return>", lambda event: self.ok())
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.transient(parent)
        self.grab_set()
        if self.entries:
            self.entries[0].focus_set()

    def ok(self):
        """Проверяет ввод; при ошибке показывает подсказку и ждёт повтора."""
        values = [e.get() for e in self.entries]
        ok, result, msg = self.validate(values)
        if not ok:
            self.error.config(text=msg)
            for e in self.entries:
                e.delete(0, "end")
            self.entries[0].focus_set()
            return
        if self.with_direction:
            self.result = (self.side.get(), result)
        else:
            self.result = result
        self.destroy()


class App:
    """Главное приложение конструктора схемы."""

    def __init__(self, root):
        self.root = root
        self.root.title("Конструктор схемы вертикального воздуховода")
        self.root.geometry("1100x700")
        self.root.minsize(820, 520)

        # Состояние схемы
        self.riser_length = DEFAULT_LENGTH   # длина стояка, м
        self.cap_pos = None                  # позиция заглушки, м (None — нет)
        # элементы верху вниз: тройник или крестовина
        #   {"kind": "tee",   "pos": м, "side": "влево"/"вправо", "length": м}
        #   {"kind": "cross", "pos": м, "length_left": м, "length_right": м}
        self.items = []
        self.tool = None                     # текущий инструмент: "tee"/"cross"/"cap"/None

        self._build_ui()
        self.redraw()

    # -------------------- Построение интерфейса --------------------
    def _build_ui(self):
        # Левая панель с кнопками
        left = tk.Frame(self.root, width=235, bg="#f0f0f0", padx=10, pady=10)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)

        tk.Label(left, text="Инструменты", font=("Segoe UI", 11, "bold"),
                 bg="#f0f0f0").pack(anchor="w", pady=(0, 6))

        self.btn_tee = tk.Button(left, text="Добавить тройник", width=24,
                                 command=lambda: self.select_tool("tee"))
        self.btn_tee.pack(fill="x", pady=3)
        self.btn_cross = tk.Button(left, text="Добавить крестовину", width=24,
                                   command=lambda: self.select_tool("cross"))
        self.btn_cross.pack(fill="x", pady=3)
        self.btn_cap = tk.Button(left, text="Низ стояка (заглушка)", width=24,
                                 command=lambda: self.select_tool("cap"))
        self.btn_cap.pack(fill="x", pady=3)

        tk.Frame(left, height=1, bg="#cccccc").pack(fill="x", pady=6)
        tk.Button(left, text="Отменить последнее", width=24,
                  command=self.undo).pack(fill="x", pady=3)
        tk.Button(left, text="Длина стояка", width=24,
                  command=self.change_riser_length).pack(fill="x", pady=3)

        tk.Frame(left, height=1, bg="#cccccc").pack(fill="x", pady=6)
        tk.Button(left, text="Сохранить", width=24, command=self.save).pack(fill="x", pady=3)
        tk.Button(left, text="Открыть", width=24, command=self.open).pack(fill="x", pady=3)
        tk.Button(left, text="Экспорт PNG", width=24,
                  command=self.export_png).pack(fill="x", pady=3)
        tk.Button(left, text="Очистить", width=24, command=self.clear).pack(fill="x", pady=3)

        tk.Label(left, text="Подсказка", font=("Segoe UI", 10, "bold"),
                 bg="#f0f0f0").pack(anchor="w", pady=(16, 4))
        tk.Label(left, text="Выберите инструмент и кликните мышью по вертикальной "
                            "линии стояка — элемент появится на этой высоте. "
                            "Позиция округляется до 0,1 м. Крестовина имеет отводы "
                            "в обе стороны, стояк проходит сквозь неё.",
                 bg="#f0f0f0", justify="left", wraplength=205).pack(anchor="w")

        # Статус и сводка внизу левой панели
        bottom = tk.Frame(left, bg="#f0f0f0")
        bottom.pack(side="bottom", fill="x")
        self.status = tk.Label(bottom, text="", bg="#f0f0f0", fg="#0a7a0a",
                               justify="left", wraplength=205)
        self.status.pack(anchor="w")
        self.info = tk.Label(bottom, text="", bg="#f0f0f0", justify="left")
        self.info.pack(anchor="w")

        # Правая часть: холст с прокруткой
        right = tk.Frame(self.root)
        right.pack(side="right", fill="both", expand=True)

        self.canvas = tk.Canvas(right, bg="white", width=CANVAS_W, highlightthickness=0)
        self.vsb = tk.Scrollbar(right, orient="vertical", command=self.canvas.yview)
        self.hsb = tk.Scrollbar(right, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=self.vsb.set, xscrollcommand=self.hsb.set)

        self.vsb.pack(side="right", fill="y")
        self.hsb.pack(side="bottom", fill="x")
        self.canvas.pack(side="left", fill="both", expand=True)

        self.canvas.bind("<Button-1>", self.on_canvas_click)
        self.root.bind("<Escape>", lambda event: self.select_tool(None))

    # -------------------- Координаты --------------------
    def y_of(self, pos):
        """метры -> пиксели холста (y)"""
        return Y0 + pos * PX_PER_M

    def pos_of(self, y):
        """пиксели холста (y) -> метры, округление до 0,1 м"""
        return round((y - Y0) / PX_PER_M, 1)

    # -------------------- Команды рисования --------------------
    def build_commands(self):
        """
        Возвращает список команд рисования схемы. Один и тот же список
        используется и для Canvas, и для экспорта в PNG.
        Формат: ("line", x1,y1,x2,y2, width, color)
                ("circle", cx,cy,r, width, color, fill)
                ("polygon", [(x,y),...], fill, outline, width)
                ("text", x, y, текст, anchor, size, color, bold)
        """
        ops = []

        # Низ стояка: если есть заглушка, стояк не рисуется ниже неё
        bottom = self.riser_length
        if self.cap_pos is not None:
            bottom = min(bottom, self.cap_pos)

        # Фоновая сетка: шаг 0,5 м (мелкая) и 1 м (крупная)
        max_m = int(bottom) + 1
        m = 0.0
        while m <= max_m + 1e-9:
            y = self.y_of(m)
            major = abs(m - round(m)) < 1e-9
            ops.append(("line", 40, y, CANVAS_W - 20, y, 1,
                        COL_GRID_MAJOR if major else COL_GRID_MINOR))
            m = round(m + 0.5, 1)

        # Разметка в метрах слева от стояка
        for mm in range(0, max_m + 1):
            y = self.y_of(mm)
            ops.append(("line", X0 - 10, y, X0, y, 1, COL_RULER))
            ops.append(("text", X0 - 16, y, str(mm), "e", 9, COL_TEXT, False))

        # Стояк — жирная вертикальная линия
        y_top = self.y_of(0)
        y_bot = self.y_of(bottom)
        ops.append(("line", X0, y_top, X0, y_bot, 6, COL_STOK))

        # Стрелка вверху — символ подачи воздуха
        ops.append(("polygon", [(X0, y_top - 26), (X0 - 9, y_top - 6),
                                (X0 + 9, y_top - 6)], COL_STOK, COL_STOK, 1))

        # Элементы: тройники и крестовины (нумерация сквозная, сверху вниз)
        tee_num = 0
        cross_num = 0
        for it in self.items:
            if it["kind"] == "tee":
                tee_num += 1
                self._tee_ops(ops, tee_num, it)
            else:
                cross_num += 1
                self._cross_ops(ops, cross_num, it)

        # Заглушка (низ стояка)
        if self.cap_pos is not None:
            y = self.y_of(self.cap_pos)
            ops.append(("line", X0 - 22, y, X0 + 22, y, 5, COL_STOK))
            ops.append(("text", X0 + 30, y, "низ", "w", 9, COL_STOK, True))

        return ops

    def _tee_ops(self, ops, num, it):
        """Команды отрисовки тройника."""
        x = X0
        y = self.y_of(it["pos"])
        dx = it["length"] * PX_PER_M * (1 if it["side"] == "вправо" else -1)
        x_end = x + dx

        ops.append(("circle", x, y, 8, 2, COL_ITEM, (255, 255, 255)))
        ops.append(("line", x + (8 if dx > 0 else -8), y, x_end, y, 3, COL_ITEM))
        if dx > 0:
            tri = [(x_end, y), (x_end - 10, y - 6), (x_end - 10, y + 6)]
        else:
            tri = [(x_end, y), (x_end + 10, y - 6), (x_end + 10, y + 6)]
        ops.append(("polygon", tri, COL_ITEM, COL_ITEM, 1))
        ops.append(("text", (x + x_end) / 2, y - 14,
                    f"Т{num}: {fmt(it['length'])} м", "center", 9, COL_ITEM, True))

    def _cross_ops(self, ops, num, it):
        """Команды отрисовки крестовины (отводы в обе стороны)."""
        x = X0
        y = self.y_of(it["pos"])
        xl = x - it["length_left"] * PX_PER_M
        xr = x + it["length_right"] * PX_PER_M

        ops.append(("circle", x, y, 8, 2, COL_ITEM, (255, 255, 255)))
        ops.append(("line", x - 8, y, xl, y, 3, COL_ITEM))
        ops.append(("line", x + 8, y, xr, y, 3, COL_ITEM))
        ops.append(("polygon", [(xl, y), (xl + 10, y - 6), (xl + 10, y + 6)],
                    COL_ITEM, COL_ITEM, 1))
        ops.append(("polygon", [(xr, y), (xr - 10, y - 6), (xr - 10, y + 6)],
                    COL_ITEM, COL_ITEM, 1))
        ops.append(("text", (x + xl) / 2, y - 14,
                    f"К{num}: {fmt(it['length_left'])} м", "center", 9, COL_ITEM, True))
        ops.append(("text", (x + xr) / 2, y - 14,
                    f"К{num}: {fmt(it['length_right'])} м", "center", 9, COL_ITEM, True))

    def draw_op_canvas(self, c, op):
        """Выполняет одну команду рисования на Tk-холсте."""
        kind = op[0]
        if kind == "line":
            _, x1, y1, x2, y2, w, col = op
            c.create_line(x1, y1, x2, y2, width=w, fill=col, capstyle="round")
        elif kind == "circle":
            _, cx, cy, r, w, col, fill = op
            c.create_oval(cx - r, cy - r, cx + r, cy + r,
                          fill=fill, outline=col, width=w)
        elif kind == "polygon":
            _, pts, fill, outline, w = op
            c.create_polygon(pts, fill=fill, outline=outline, width=w)
        elif kind == "text":
            _, x, y, s, anchor, size, col, bold = op
            c.create_text(x, y, text=s, anchor=anchor,
                          font=("Segoe UI", size, "bold" if bold else "normal"),
                          fill=col)

    def draw_op_png(self, img, op):
        """Выполняет одну команду рисования в буфере PNG."""
        kind = op[0]
        if kind == "line":
            _, x1, y1, x2, y2, w, col = op
            img.line(x1, y1, x2, y2, w, col)
        elif kind == "circle":
            _, cx, cy, r, w, col, fill = op
            img.circle(cx, cy, r, w, col, fill)
        elif kind == "polygon":
            _, pts, fill, outline, w = op
            img.polygon(pts, fill, outline, w)
        elif kind == "text":
            _, x, y, s, anchor, size, col, bold = op
            img.text(x, y, s, anchor, size, col, bold)

    # -------------------- Отрисовка --------------------
    def redraw(self):
        c = self.canvas
        c.delete("all")
        for op in self.build_commands():
            self.draw_op_canvas(c, op)

        # Область прокрутки — по самому нижнему элементу
        need = max([self.riser_length, self.cap_pos or 0] +
                   [it["pos"] for it in self.items])
        c.config(scrollregion=(0, 0, CANVAS_W, self.y_of(need) + CANVAS_PAD_BOTTOM))
        self.update_info()

    # -------------------- Инструменты --------------------
    def select_tool(self, tool):
        """Включает/выключает инструмент и подсвечивает его кнопку."""
        if tool is not None and self.tool == tool:
            self.tool = None          # повторный клик — выключить
        else:
            self.tool = tool
        active = "#cfe8ff"
        normal = "SystemButtonFace"
        self.btn_tee.config(bg=active if self.tool == "tee" else normal)
        self.btn_cross.config(bg=active if self.tool == "cross" else normal)
        self.btn_cap.config(bg=active if self.tool == "cap" else normal)
        self.canvas.config(cursor="crosshair" if self.tool else "default")
        self.update_info()

    def on_canvas_click(self, event):
        """Клик по холсту: ставим элемент на высоте клика."""
        if self.tool is None:
            messagebox.showinfo("Инструмент не выбран",
                                "Сначала выберите «Добавить тройник», "
                                "«Добавить крестовину» или «Низ стояка (заглушка)».")
            return
        # canvasy учитывает прокрутку холста
        pos = self.pos_of(self.canvas.canvasy(event.y))
        if pos < 0:
            pos = 0.0
        if self.tool == "tee":
            self.add_tee(pos)
        elif self.tool == "cross":
            self.add_cross(pos)
        elif self.tool == "cap":
            self.add_cap(pos)

    # -------------------- Общие проверки позиции --------------------
    def check_position(self, pos):
        """
        Общие правила для тройника и крестовины:
        - нельзя ниже заглушки (там стояка уже нет);
        - не менее 0,3 м ниже предыдущего элемента.
        Возвращает True, если позиция допустима.
        """
        if self.cap_pos is not None and pos >= self.cap_pos:
            messagebox.showwarning("Недопустимая позиция",
                                   f"Элемент нельзя ставить ниже заглушки "
                                   f"({fmt(self.cap_pos)} м).")
            return False
        if self.items:
            last = self.items[-1]["pos"]
            if pos < last + MIN_SPACING:
                messagebox.showwarning(
                    "Слишком близко",
                    f"Элемент должен быть не менее {fmt(MIN_SPACING)} м ниже предыдущего.\n"
                    f"Предыдущий элемент на {fmt(last)} м, минимальная позиция — "
                    f"{fmt(round(last + MIN_SPACING, 1))} м.")
                return False
        return True

    def after_add(self, pos, what):
        """Действия после добавления элемента: автоподлив и перерисовка."""
        if pos > self.riser_length:
            self.riser_length = pos
            self.set_status(f"{what} добавлен. Стояк удлинён до {fmt(pos)} м.")
        else:
            self.set_status(f"{what} добавлен на {fmt(pos)} м.")
        self.redraw()

    # -------------------- Тройник --------------------
    def add_tee(self, pos):
        if not self.check_position(pos):
            return
        result = self.ask_tee(pos)
        if result is None:            # пользователь нажал «Отмена»
            return
        side, length = result
        self.items.append({"kind": "tee", "pos": pos, "side": side, "length": length})
        self.after_add(pos, "Тройник")

    def ask_tee(self, pos):
        """Спрашивает направление и длину отвода; возвращает (сторона, длина) или None."""
        def validate(values):
            try:
                L = float(values[0].strip().replace(",", "."))
            except ValueError:
                return False, None, "Введите число, например 2.5"
            if not (MIN_BRANCH <= L <= MAX_BRANCH):
                return False, None, (f"Длина отвода должна быть от {fmt(MIN_BRANCH)} "
                                     f"до {fmt(MAX_BRANCH)} м.")
            return True, round(L, 2), ""

        dlg = InputDialog(self.root, f"Тройник на {fmt(pos)} м",
                          f"Тройник на отметке {fmt(pos)} м. Задайте отвод:",
                          validate=validate, with_direction=True)
        self.root.wait_window(dlg)
        return dlg.result

    # -------------------- Крестовина --------------------
    def add_cross(self, pos):
        if not self.check_position(pos):
            return
        result = self.ask_cross(pos)
        if result is None:            # пользователь нажал «Отмена»
            return
        length_left, length_right = result
        self.items.append({"kind": "cross", "pos": pos,
                           "length_left": length_left, "length_right": length_right})
        self.after_add(pos, "Крестовина")

    def ask_cross(self, pos):
        """Спрашивает длины обоих отводов; возвращает (влево, вправо) или None."""
        def validate(values):
            try:
                ll = float(values[0].strip().replace(",", "."))
                lr = float(values[1].strip().replace(",", "."))
            except ValueError:
                return False, None, "Введите числа, например 2.5"
            for name, L in (("влево", ll), ("вправо", lr)):
                if not (MIN_BRANCH <= L <= MAX_BRANCH):
                    return False, None, (f"Длина отвода {name} должна быть от "
                                         f"{fmt(MIN_BRANCH)} до {fmt(MAX_BRANCH)} м.")
            return True, (round(ll, 2), round(lr, 2)), ""

        dlg = InputDialog(self.root, f"Крестовина на {fmt(pos)} м",
                          f"Крестовина на отметке {fmt(pos)} м. "
                          "Стояк проходит сквозь неё. Задайте длины отводов:",
                          validate=validate,
                          fields=("Длина влево, м:", "Длина вправо, м:"))
        self.root.wait_window(dlg)
        return dlg.result

    # -------------------- Заглушка --------------------
    def add_cap(self, pos):
        # Заглушка не может быть ниже конца стояка
        if pos > self.riser_length:
            messagebox.showwarning("Недопустимая позиция",
                                   f"Заглушка не может быть ниже конца стояка "
                                   f"({fmt(self.riser_length)} м).\n"
                                   "Сначала увеличьте длину стояка кнопкой «Длина стояка».")
            return
        # Заглушка должна быть ниже последнего элемента
        if self.items and pos <= self.items[-1]["pos"]:
            messagebox.showwarning("Недопустимая позиция",
                                   "Заглушка должна быть ниже последнего элемента "
                                   f"({fmt(self.items[-1]['pos'])} м).")
            return
        self.cap_pos = pos
        self.set_status(f"Заглушка установлена на {fmt(pos)} м.")
        self.redraw()

    # -------------------- Длина стояка --------------------
    def change_riser_length(self):
        """Меняет длину стояка; она должна остаться ниже последнего элемента."""
        last = self.items[-1]["pos"] if self.items else None

        def validate(values):
            try:
                L = float(values[0].strip().replace(",", "."))
            except ValueError:
                return False, None, "Введите число, например 12.5"
            if L < MIN_RISER:
                return False, None, (f"Минимальная длина стояка — {fmt(MIN_RISER)} м.")
            if last is not None and L <= last:
                return False, None, (f"Стояк должен оставаться ниже последнего элемента "
                                     f"({fmt(last)} м).")
            if self.cap_pos is not None and L < self.cap_pos:
                return False, None, (f"Стояк не может быть короче заглушки "
                                     f"({fmt(self.cap_pos)} м).")
            return True, round(L, 2), ""

        dlg = InputDialog(self.root, "Длина стояка",
                          "Новая длина стояка, м:", validate=validate)
        self.root.wait_window(dlg)
        if dlg.result is not None:
            self.riser_length = dlg.result
            self.set_status(f"Длина стояка изменена на {fmt(self.riser_length)} м.")
            self.redraw()

    # -------------------- Отмена --------------------
    def undo(self):
        """Снимает сначала заглушку, потом последний элемент (тройник/крестовину)."""
        if self.cap_pos is not None:
            self.cap_pos = None
            self.set_status("Заглушка удалена.")
        elif self.items:
            it = self.items.pop()
            name = "Тройник" if it["kind"] == "tee" else "Крестовина"
            self.set_status(f"{name} на {fmt(it['pos'])} м удалён.")
        else:
            self.set_status("Нечего отменять — схема пустая.")
        self.redraw()

    # -------------------- Файлы --------------------
    def save(self):
        """Сохраняет схему в JSON через окно выбора файла."""
        data = {
            "длина_стояка": self.riser_length,
            "заглушка": self.cap_pos,
            "тройники": [
                {"позиция": it["pos"], "сторона": it["side"], "длина": it["length"]}
                for it in self.items if it["kind"] == "tee"
            ],
            "крестовины": [
                {"позиция": it["pos"], "длина_влево": it["length_left"],
                 "длина_вправо": it["length_right"]}
                for it in self.items if it["kind"] == "cross"
            ],
        }
        path = filedialog.asksaveasfilename(
            parent=self.root, title="Сохранить схему",
            defaultextension=".json", initialfile="схема.json",
            filetypes=[("JSON-файлы", "*.json"), ("Все файлы", "*.*")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            self.set_status(f"Сохранено: {path}")
        except OSError as e:
            messagebox.showerror("Ошибка сохранения", f"Не удалось сохранить файл:\n{e}")

    def open(self):
        """Загружает схему из JSON-файла."""
        path = filedialog.askopenfilename(
            parent=self.root, title="Открыть схему",
            filetypes=[("JSON-файлы", "*.json"), ("Все файлы", "*.*")])
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            length = float(data["длина_стояка"])
            cap = data.get("заглушка")
            cap = None if cap is None else float(cap)
            items = []
            for item in data.get("тройники", []):
                side = str(item["сторона"])
                if side not in ("влево", "вправо"):
                    raise ValueError(f"неизвестная сторона отвода: {side!r}")
                items.append({"kind": "tee", "pos": float(item["позиция"]),
                              "side": side, "length": float(item["длина"])})
            for item in data.get("крестовины", []):
                items.append({"kind": "cross", "pos": float(item["позиция"]),
                              "length_left": float(item["длина_влево"]),
                              "length_right": float(item["длина_вправо"])})
        except (OSError, ValueError, KeyError, TypeError) as e:
            messagebox.showerror("Ошибка открытия",
                                 f"Файл не похож на схему или повреждён:\n{e}")
            return
        if length < MIN_RISER:
            messagebox.showerror("Ошибка открытия",
                                 f"В файле длина стояка меньше минимальной "
                                 f"({fmt(MIN_RISER)} м).")
            return
        if cap is not None and cap < 0:
            messagebox.showerror("Ошибка открытия", "В файле отрицательная позиция заглушки.")
            return
        for it in items:
            if it["pos"] < 0:
                messagebox.showerror("Ошибка открытия",
                                     "В файле отрицательная позиция элемента.")
                return
            lens = ([it["length"]] if it["kind"] == "tee"
                    else [it["length_left"], it["length_right"]])
            if any(L <= 0 for L in lens):
                messagebox.showerror("Ошибка открытия",
                                     "В файле нулевая или отрицательная длина отвода.")
                return
        items.sort(key=lambda t: t["pos"])   # на случай ручного редактирования JSON
        self.riser_length = round(length, 2)
        self.cap_pos = None if cap is None else round(cap, 2)
        self.items = items
        self.set_status(f"Открыто: {path}")
        self.redraw()

    def export_png(self):
        """Экспортирует всю схему в PNG (без сторонних библиотек)."""
        path = filedialog.asksaveasfilename(
            parent=self.root, title="Экспорт в PNG",
            defaultextension=".png", initialfile="схема.png",
            filetypes=[("PNG-файлы", "*.png"), ("Все файлы", "*.*")])
        if not path:
            return
        need = max([self.riser_length, self.cap_pos or 0] +
                   [it["pos"] for it in self.items])
        img = PngCanvas(CANVAS_W, self.y_of(need) + CANVAS_PAD_BOTTOM)
        for op in self.build_commands():
            self.draw_op_png(img, op)
        try:
            img.save(path)
            self.set_status(f"PNG сохранён: {path}")
        except OSError as e:
            messagebox.showerror("Ошибка экспорта", f"Не удалось сохранить PNG:\n{e}")

    # -------------------- Очистка --------------------
    def clear(self):
        """Сбрасывает схему к начальному состоянию."""
        if not messagebox.askyesno("Очистить схему",
                                   "Удалить все элементы и начать заново?"):
            return
        self.riser_length = DEFAULT_LENGTH
        self.cap_pos = None
        self.items = []
        self.select_tool(None)
        self.set_status("Схема очищена.")
        self.redraw()

    # -------------------- Сводка --------------------
    def set_status(self, text):
        self.status.config(text=text)

    def update_info(self):
        n_tee = sum(1 for it in self.items if it["kind"] == "tee")
        n_cross = len(self.items) - n_tee
        cap = f"{fmt(self.cap_pos)} м" if self.cap_pos is not None else "нет"
        tool_name = {"tee": "тройник", "cross": "крестовина",
                     "cap": "заглушка"}.get(self.tool, "не выбран")
        self.info.config(text=f"Стояк: {fmt(self.riser_length)} м\n"
                              f"Тройников: {n_tee}\n"
                              f"Крестовин: {n_cross}\n"
                              f"Заглушка: {cap}\n"
                              f"Инструмент: {tool_name}")


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
