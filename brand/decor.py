"""Рисует чернильный декор Mini App (кляксы, потёки, мазки, лапы) и пишет webapp/decor.js.

Запуск: python brand/decor.py. Формы случайны, но seed закреплён, поэтому результат всегда один и тот же.
"""
import json
import math
import random
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "webapp" / "decor.js"


def smooth(points, closed=True):
    """Плавная кривая через точки (Catmull–Rom → кубические Безье)."""
    n = len(points)
    get = (lambda i: points[i % n]) if closed else (lambda i: points[min(max(i, 0), n - 1)])
    path = f"M{points[0][0]:.1f},{points[0][1]:.1f}"
    for i in range(n if closed else n - 1):
        p0, p1, p2, p3 = get(i - 1), get(i), get(i + 1), get(i + 2)
        path += (f"C{p1[0] + (p2[0] - p0[0]) / 6:.1f},{p1[1] + (p2[1] - p0[1]) / 6:.1f} "
                 f"{p2[0] - (p3[0] - p1[0]) / 6:.1f},{p2[1] - (p3[1] - p1[1]) / 6:.1f} {p2[0]:.1f},{p2[1]:.1f}")
    return path + ("Z" if closed else "")


def blob(cx, cy, r, rnd, rough=0.06, steps=14):
    turn = rnd.random() * 6
    return smooth([(cx + math.cos(a + turn) * r * (1 + rnd.uniform(-rough, rough)),
                    cy + math.sin(a + turn) * r * (1 + rnd.uniform(-rough, rough)))
                   for a in (i / steps * math.tau for i in range(steps))])


def splat(seed, size, core, arms, drops, reach=(0.18, 0.75), width=(0.07, 0.14)):
    """Клякса: неровное тело, отростки с каплей на конце и брызги вокруг."""
    rnd = random.Random(seed)
    c = size / 2
    peaks = []
    angle = rnd.random() * math.tau
    for _ in range(arms):
        angle += math.tau / arms * rnd.uniform(0.7, 1.3)
        peaks.append((angle, rnd.uniform(*reach), rnd.uniform(*width)))
    points = []
    for i in range(150):
        a = i / 150 * math.tau
        r = core * (1 + 0.05 * math.sin(3 * a + seed) + 0.04 * math.sin(5 * a + 2 * seed))
        for at, length, width in peaks:
            d = abs((a - at + math.pi) % math.tau - math.pi)
            r += core * length * math.exp(-((d / width) ** 2)) + core * 0.06 * math.exp(-((d / (width * 3)) ** 2))
        points.append((c + math.cos(a) * r, c + math.sin(a) * r))
    path = smooth(points[::2])
    for at, length, _ in peaks:  # капли, оторвавшиеся от отростков
        far = core * (1 + length + rnd.uniform(0.18, 0.5))
        path += blob(c + math.cos(at) * far, c + math.sin(at) * far, core * rnd.uniform(0.04, 0.11), rnd)
    for _ in range(drops):
        a, far = rnd.random() * math.tau, core * rnd.uniform(1.35, 2.1)
        path += blob(c + math.cos(a) * far, c + math.sin(a) * far, core * rnd.uniform(0.02, 0.06), rnd)
    return path


def drips(seed, width, drops):
    """Потёки по нижнему краю чёрной плашки. drops: (x, длина, полуширина)."""
    rnd = random.Random(seed)
    points, x = [(0, 0), (0, 5)], 0.0
    for at, length, half in drops:
        while x < at - half * 2.6:
            points.append((x, 5 + rnd.uniform(-1.4, 1.6)))
            x += rnd.uniform(9, 15)
        points += [(at - half * 2.1, 6.5), (at - half * 1.15, 10), (at - half * 0.95, length - half * 1.1),
                   (at - half * 0.62, length - half * 0.2), (at, length), (at + half * 0.66, length - half * 0.25),
                   (at + half * 0.95, length - half * 1.2), (at + half * 1.1, 10), (at + half * 2.2, 6)]
        x = at + half * 2.9
    while x < width - 4:
        points.append((x, 5 + rnd.uniform(-1.4, 1.6)))
        x += rnd.uniform(9, 15)
    points += [(width, 5), (width, 0)]
    # Верх прямой, поэтому сглаживаем только нижний край.
    return f"M0,0L0,5{smooth(points[1:-1], closed=False)[len('M0.0,5.0'):]}L{width},0Z"


def stroke(seed, width, thick):
    """Мазок кистью: утолщается, дрожит и сходит на нет сухим хвостом."""
    rnd = random.Random(seed)
    top, bottom, n = [], [], 22
    for i in range(n + 1):
        t = i / n
        y = 9 + 2.6 * math.sin(t * 4.2) - 2 * t
        w = thick * (0.35 + 0.65 * math.sin(math.pi * min(1, t * 1.25 + 0.08)) ** 0.5 if t < 0.74 else 0.95 * (1 - t) / 0.26 + 0.05)
        top.append((t * width, y - w / 2 + rnd.uniform(-0.5, 0.5)))
        bottom.append((t * width, y + w / 2 + rnd.uniform(-0.7, 0.7)))
    path = smooth(top + bottom[::-1])
    for i in range(3):  # сухой след
        x = width * (0.9 + i * 0.035)
        path += blob(x, 6.5 + i * 0.6, 0.9 - i * 0.2, rnd)
    return path


def paw(seed):
    rnd = random.Random(seed)
    pad = smooth([(20, 21), (26, 23), (31, 30), (30.5, 35.5), (26, 36.5), (20, 34.5), (14, 36.5), (9.5, 35.5), (9, 30), (14, 23)])
    toes = "".join(
        smooth([(x + math.cos(a) * rx * rnd.uniform(0.94, 1.06), y + math.sin(a) * ry * rnd.uniform(0.94, 1.06))
                for a in (i / 10 * math.tau for i in range(10))])
        for x, y, rx, ry in ((6.5, 18.5, 3.4, 4.6), (14.4, 9.5, 3.7, 5.2), (25.4, 9.5, 3.7, 5.2), (33.4, 18.5, 3.4, 4.6)))
    return pad + toes


def crown(seed):
    rnd = random.Random(seed)
    j = lambda p: (p[0] + rnd.uniform(-0.7, 0.7), p[1] + rnd.uniform(-0.7, 0.7))  # noqa: E731
    pts = [j(p) for p in ((5, 27), (3, 10), (12, 17), (20, 4), (28, 17), (37, 10), (35, 27))]
    body = "M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + "Z"
    return body + "".join(blob(x, y, 2.1, rnd) for x, y in ((3, 8), (20, 2.6), (37, 8)))


def svg(view, path, extra=""):
    return f'<svg viewBox="{view}" fill="currentColor" aria-hidden="true"{extra}><path d="{path}"/></svg>'


decor = {
    "splat": svg("0 0 240 240", splat(5, 240, 62, 9, 11)),
    "splat2": svg("0 0 200 200", splat(23, 200, 46, 7, 9)),
    "blot": svg("0 0 100 100", splat(11, 100, 40, 6, 0, (0.03, 0.17), (0.16, 0.3)).split("Z")[0] + "Z"),
    "drips": svg("0 0 360 46", drips(3, 360, [(38, 27, 4.2), (58, 16, 3), (188, 20, 3.4), (296, 42, 5.2), (322, 22, 3.6)]),
                 ' preserveAspectRatio="none"'),
    "stroke": svg("0 0 200 18", stroke(4, 200, 10), ' preserveAspectRatio="none"'),
    "paw": svg("0 0 40 40", paw(2)),
    "crown": svg("0 0 40 30", crown(6)),
}
OUT.write_text("// Чернильный декор Кляксы. Файл создаёт brand/decor.py — правьте его.\nwindow.DECOR = "
               + json.dumps(decor) + ";\n", encoding="utf-8")
print({k: len(v) for k, v in decor.items()})
