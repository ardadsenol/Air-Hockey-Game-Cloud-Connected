from __future__ import annotations

import csv
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(r"C:\Users\nevaa\OneDrive\Desktop\Air-Hockey-Cloud-Connected-main")
CSV_DIR = ROOT / "csv"
OUT = ROOT / "reports" / "part2"
ASSETS = OUT / "assets"
DOCX_PATH = OUT / "CloudMorph_Project_Part2_Report.docx"
CLOUDWATCH_CPU_PATH = CSV_DIR / "CPUUtilization-2026_06_02_11_05_00-2026_06_02_11_24_00-UTC.csv"


DATASETS = [
    {
        "key": "local_seq",
        "label": "Local i7 Docker - sequential",
        "short": "Local seq",
        "environment": "Local Docker unconstrained",
        "mode": "Sequential",
        "workers": "1",
        "cpu": "Intel i7-11800H, 16 logical CPUs",
        "ram": "Host reported near 8 GB during tests",
        "file": CSV_DIR / "local_sequential_unconstrained_reconstructed.csv",
    },
    {
        "key": "local_par16",
        "label": "Local i7 Docker - parallel 16 workers",
        "short": "Local 16w",
        "environment": "Local Docker unconstrained",
        "mode": "Parallel",
        "workers": "16",
        "cpu": "Intel i7-11800H, 16 logical CPUs",
        "ram": "Host reported near 8 GB during tests",
        "file": CSV_DIR / "local_parallel_16w_reconstructed.csv",
    },
    {
        "key": "aws_t3_seq",
        "label": "AWS t3.medium - sequential",
        "short": "AWS t3 seq",
        "environment": "AWS EC2 t3.medium",
        "mode": "Sequential",
        "workers": "1",
        "cpu": "2 vCPU, burstable",
        "ram": "4 GB",
        "file": CSV_DIR / "aws_stress_sequential_2026-06-02T10-25-45.csv",
    },
    {
        "key": "aws_t3_par2",
        "label": "AWS t3.medium - parallel 2 workers",
        "short": "AWS t3 2w",
        "environment": "AWS EC2 t3.medium",
        "mode": "Parallel",
        "workers": "2",
        "cpu": "2 vCPU, burstable",
        "ram": "4 GB",
        "file": CSV_DIR / "aws_stress_parallel-2w_2026-06-02T10-28-43.csv",
    },
    {
        "key": "aws_c7i_seq",
        "label": "AWS c7i.4xlarge - sequential",
        "short": "AWS c7i seq",
        "environment": "AWS EC2 c7i.4xlarge",
        "mode": "Sequential",
        "workers": "1",
        "cpu": "16 vCPU, dedicated compute class",
        "ram": "32 GB",
        "file": CSV_DIR / "aws_stress_sequential_2026-06-02T11-13-09.csv",
    },
    {
        "key": "aws_c7i_par16",
        "label": "AWS c7i.4xlarge - parallel 16 workers",
        "short": "AWS c7i 16w",
        "environment": "AWS EC2 c7i.4xlarge",
        "mode": "Parallel",
        "workers": "16",
        "cpu": "16 vCPU, dedicated compute class",
        "ram": "32 GB",
        "file": CSV_DIR / "aws_stress_parallel-16w_2026-06-02T11-15-30.csv",
    },
]


COLORS = {
    "ink": "0B2545",
    "blue": "2E74B5",
    "dark_blue": "1F4D78",
    "muted": "5C6670",
    "border": "CAD3DF",
    "light": "F4F7FB",
    "lighter": "F8FAFD",
    "header": "E8EEF5",
    "accent": "4C78A8",
    "accent2": "59A14F",
    "accent3": "E15759",
    "accent4": "F28E2B",
    "accent5": "B07AA1",
    "grid": "D7DEE8",
}


def read_rows(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def to_float(value):
    if value is None:
        return None
    text = str(value).strip()
    if text == "":
        return None
    try:
        return float(text)
    except ValueError:
        return None


def to_int(value):
    n = to_float(value)
    if n is None:
        return None
    return int(n)


def fmt_seconds(ms):
    if ms is None:
        return "-"
    return f"{ms / 1000:.2f} s"


def fmt_num(n):
    if n is None:
        return "-"
    return f"{int(n):,}"


def fmt_ratio(x):
    if x is None:
        return "-"
    return f"{x:.2f}x"


def load_data():
    by_key = {}
    for ds in DATASETS:
        rows = read_rows(ds["file"])
        parsed = []
        for row in rows:
            entry = dict(row)
            entry["botCount"] = to_int(row.get("botCount"))
            entry["matchCount"] = to_int(row.get("matchCount"))
            entry["totalMs"] = to_float(row.get("totalMs"))
            entry["avgMatchMs"] = to_float(row.get("avgMatchMs"))
            entry["maxMatchMs"] = to_float(row.get("maxMatchMs"))
            entry["minMatchMs"] = to_float(row.get("minMatchMs"))
            entry["cpuPercent"] = to_float(row.get("cpuPercent"))
            entry["heapMB"] = to_float(row.get("heapMB"))
            entry["rssMB"] = to_float(row.get("rssMB"))
            status = str(row.get("status", "")).strip()
            if not status:
                status = "OK" if entry["totalMs"] is not None and entry["totalMs"] <= 60000 else "TIMEOUT/EXCEPTION"
            entry["status"] = status
            parsed.append(entry)
        by_key[ds["key"]] = {**ds, "rows": parsed}
    return by_key


def load_cloudwatch_cpu_values():
    if not CLOUDWATCH_CPU_PATH.exists():
        return {}
    with CLOUDWATCH_CPU_PATH.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    if len(rows) < 6:
        return {}
    label_row = rows[4]
    cpu_indexes = [i for i, label in enumerate(label_row) if label == "CPUUtilization"]
    values = {}
    for row in rows[5:]:
        if not row:
            continue
        timestamp = row[0]
        for idx in cpu_indexes:
            if idx < len(row) and row[idx].strip():
                try:
                    values[timestamp] = float(row[idx])
                    break
                except ValueError:
                    pass
    return values


def cloudwatch_cpu_for_run(run_key):
    values = load_cloudwatch_cpu_values()
    # AWS c7i sequential started around 11:13 UTC; the 11:15 CloudWatch point
    # is the closest recorded CPUUtilization average for that run.
    # AWS c7i parallel-16w started around 11:15 UTC; the 11:20 point captures
    # the following recorded CloudWatch average during that stress-test window.
    mapping = {
        "aws_c7i_seq": "2026/06/02 11:15:00",
        "aws_c7i_par16": "2026/06/02 11:20:00",
    }
    ts = mapping.get(run_key)
    value = values.get(ts) if ts else None
    if value is None:
        return None
    return f"{value:.1f} CW avg"


def build_resource_rows(data):
    resource_rows = []
    for k in ["local_seq", "local_par16", "aws_t3_seq", "aws_t3_par2", "aws_c7i_seq", "aws_c7i_par16"]:
        ds = data[k]
        rows = ds["rows"]
        cpu_vals = [r["cpuPercent"] for r in rows if r["cpuPercent"] is not None]
        heap_vals = [r["heapMB"] for r in rows if r["heapMB"] is not None]
        rss_vals = [r["rssMB"] for r in rows if r["rssMB"] is not None]
        ok = max_ok_under(rows)
        cloudwatch_cpu = cloudwatch_cpu_for_run(k)
        resource_rows.append([
            ds["short"],
            f"{ds['mode']} / {ds['workers']}",
            str(ok["botCount"]) if ok else "-",
            f"{max(cpu_vals):.1f}" if cpu_vals else (cloudwatch_cpu or "not recorded"),
            f"{max(heap_vals):.1f}" if heap_vals else "not recorded",
            f"{max(rss_vals):.1f}" if rss_vals else "not recorded",
            "not instrumented",
        ])
    return resource_rows


def max_ok_under(rows, threshold_ms=60000):
    ok = [r for r in rows if r["totalMs"] is not None and r["totalMs"] <= threshold_ms and r["status"].upper() == "OK"]
    if not ok:
        ok = [r for r in rows if r["totalMs"] is not None and r["totalMs"] <= threshold_ms]
    return max(ok, key=lambda r: r["botCount"]) if ok else None


def first_failure(rows, threshold_ms=60000):
    failures = []
    for r in rows:
        status = r["status"].upper()
        if "TIMEOUT" in status or "EXCEPTION" in status or (r["totalMs"] is not None and r["totalMs"] > threshold_ms):
            failures.append(r)
    return min(failures, key=lambda r: r["botCount"]) if failures else None


def row_at(rows, n):
    for r in rows:
        if r["botCount"] == n:
            return r
    return None


def try_font(name="arial.ttf", size=24):
    candidates = [
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\calibri.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


def draw_rounded_box(draw, xy, fill, outline, radius=18, width=2):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def draw_center_text(draw, box, text, font, fill, max_width=None, line_gap=5):
    x1, y1, x2, y2 = box
    words = text.split()
    lines = []
    line = ""
    max_width = max_width or (x2 - x1 - 30)
    for w in words:
        test = (line + " " + w).strip()
        if draw.textbbox((0, 0), test, font=font)[2] <= max_width:
            line = test
        else:
            if line:
                lines.append(line)
            line = w
    if line:
        lines.append(line)
    heights = [draw.textbbox((0, 0), ln, font=font)[3] - draw.textbbox((0, 0), ln, font=font)[1] for ln in lines]
    total_h = sum(heights) + line_gap * max(0, len(lines) - 1)
    y = y1 + (y2 - y1 - total_h) / 2
    for ln, h in zip(lines, heights):
        w = draw.textbbox((0, 0), ln, font=font)[2]
        draw.text((x1 + (x2 - x1 - w) / 2, y), ln, font=font, fill=fill)
        y += h + line_gap


def arrow(draw, start, end, color="#4A5568", width=4):
    draw.line([start, end], fill=color, width=width)
    x1, y1 = start
    x2, y2 = end
    ang = math.atan2(y2 - y1, x2 - x1)
    length = 14
    pts = [
        (x2, y2),
        (x2 - length * math.cos(ang - 0.45), y2 - length * math.sin(ang - 0.45)),
        (x2 - length * math.cos(ang + 0.45), y2 - length * math.sin(ang + 0.45)),
    ]
    draw.polygon(pts, fill=color)


def save_architecture_diagram(path: Path):
    w, h = 1800, 900
    img = Image.new("RGB", (w, h), "white")
    draw = ImageDraw.Draw(img)
    title = try_font(size=44)
    body = try_font(size=29)
    small = try_font(size=24)
    draw.rectangle((0, 0, w, h), fill="#FFFFFF")
    draw.text((70, 48), "System Architecture", font=title, fill=f"#{COLORS['ink']}")
    draw.text((70, 105), "Browser game, containerized services, headless tournament engine, and measurement outputs", font=small, fill=f"#{COLORS['muted']}")

    boxes = [
        (80, 230, 340, 390, "Browser Client\nHTML5 Canvas UI"),
        (410, 230, 670, 390, "Nginx Frontend\nContainer :80 / :8081"),
        (740, 230, 1000, 390, "Express Backend\nNode.js API :3000"),
        (1070, 230, 1330, 390, "Tournament\nOrchestrator"),
        (1400, 230, 1660, 390, "Headless Physics\nSimulation"),
    ]
    for i, (x1, y1, x2, y2, txt) in enumerate(boxes):
        fill = "#EAF2FB" if i < 2 else "#F5F8FC"
        draw_rounded_box(draw, (x1, y1, x2, y2), fill, f"#{COLORS['border']}", radius=22, width=3)
        draw_center_text(draw, (x1 + 12, y1 + 10, x2 - 12, y2 - 10), txt, body, f"#{COLORS['ink']}")
        if i < len(boxes) - 1:
            arrow(draw, (x2 + 20, (y1 + y2) // 2), (boxes[i + 1][0] - 20, (y1 + y2) // 2), color=f"#{COLORS['blue']}", width=5)

    lower = [
        (740, 535, 1000, 690, "MetricsCollector\nCPU, latency,\ntiming"),
        (1070, 535, 1330, 690, "Worker Threads\nparallel mode"),
        (1400, 535, 1660, 690, "CSV / JSON\nresult files"),
    ]
    for x1, y1, x2, y2, txt in lower:
        draw_rounded_box(draw, (x1, y1, x2, y2), "#FFF9ED", "#E5C178", radius=22, width=3)
        draw_center_text(draw, (x1 + 12, y1 + 10, x2 - 12, y2 - 10), txt, small, f"#{COLORS['ink']}")
    arrow(draw, (870, 405), (870, 520), color="#A16800", width=5)
    arrow(draw, (1200, 405), (1200, 520), color="#A16800", width=5)
    arrow(draw, (1530, 405), (1530, 520), color="#A16800", width=5)
    arrow(draw, (1000, 610), (1070, 610), color="#A16800", width=4)
    arrow(draw, (1330, 610), (1400, 610), color="#A16800", width=4)

    img.save(path)


def save_pipeline_diagram(path: Path):
    w, h = 1800, 760
    img = Image.new("RGB", (w, h), "white")
    draw = ImageDraw.Draw(img)
    title = try_font(size=44)
    body = try_font(size=27)
    small = try_font(size=23)
    draw.text((70, 48), "Stress-Test and Evaluation Pipeline", font=title, fill=f"#{COLORS['ink']}")
    draw.text((70, 105), "The same tournament workload is replayed across local and cloud environments.", font=small, fill=f"#{COLORS['muted']}")

    steps = [
        "Choose environment\nlocal / AWS",
        "Deploy containers\nor EC2 service",
        "Set n, step,\nworkers, threshold",
        "Run tournament\n/API or CLI",
        "Record metrics\ntime, CPU, memory",
        "Stop at timeout\nor exception",
        "Compare capacity\nand speedup",
    ]
    x = 70
    y = 250
    bw, bh, gap = 205, 150, 40
    for i, txt in enumerate(steps):
        fill = "#EAF2FB" if i in (0, 1, 2) else "#F4F7FB"
        if i >= 5:
            fill = "#FFF9ED"
        box = (x, y, x + bw, y + bh)
        draw_rounded_box(draw, box, fill, f"#{COLORS['border']}", radius=22, width=3)
        draw_center_text(draw, (x + 10, y + 10, x + bw - 10, y + bh - 10), txt, body, f"#{COLORS['ink']}")
        if i < len(steps) - 1:
            arrow(draw, (x + bw + 6, y + bh // 2), (x + bw + gap - 12, y + bh // 2), color=f"#{COLORS['blue']}", width=5)
        x += bw + gap

    draw_rounded_box(draw, (200, 515, 1600, 640), "#FFFFFF", f"#{COLORS['grid']}", radius=18, width=2)
    draw_center_text(
        draw,
        (230, 525, 1570, 630),
        "Breaking rule used in the report: largest bot count completed under 60 seconds is treated as usable capacity; the next timeout or exception marks the tested limit.",
        small,
        f"#{COLORS['dark_blue']}",
        max_width=1280,
    )
    img.save(path)


def line_chart(path: Path, title: str, series: list[tuple[str, list[tuple[int, float]], str]], y_label="Time (seconds)", threshold=None):
    w, h = 1600, 900
    img = Image.new("RGB", (w, h), "white")
    draw = ImageDraw.Draw(img)
    title_font = try_font(size=42)
    axis_font = try_font(size=24)
    label_font = try_font(size=23)
    draw.text((80, 45), title, font=title_font, fill=f"#{COLORS['ink']}")
    left, top, right, bottom = 135, 160, 1460, 760
    draw.rectangle((left, top, right, bottom), outline=f"#{COLORS['grid']}", width=2)

    xs = sorted(set(x for _, pts, _ in series for x, _ in pts))
    ys = [y for _, pts, _ in series for _, y in pts if y is not None]
    if threshold:
        ys.append(threshold)
    max_y = max(ys) * 1.1 if ys else 1
    max_x = max(xs) if xs else 1
    min_x = min(xs) if xs else 0
    if min_x == max_x:
        max_x += 1

    for i in range(6):
        y = top + (bottom - top) * i / 5
        val = max_y * (1 - i / 5)
        draw.line((left, y, right, y), fill="#EDF1F6", width=2)
        draw.text((45, y - 13), f"{val:.0f}", font=axis_font, fill=f"#{COLORS['muted']}")
    for x in xs:
        px = left + (x - min_x) / (max_x - min_x) * (right - left)
        draw.line((px, bottom, px, bottom + 8), fill=f"#{COLORS['muted']}", width=2)
        draw.text((px - 24, bottom + 18), str(x), font=axis_font, fill=f"#{COLORS['muted']}")
    draw.text((left + 560, bottom + 65), "Bot count (n)", font=label_font, fill=f"#{COLORS['ink']}")
    draw.text((15, top + 230), y_label, font=label_font, fill=f"#{COLORS['ink']}")

    if threshold:
        py = bottom - threshold / max_y * (bottom - top)
        draw.line((left, py, right, py), fill="#C44E52", width=3)
        draw.text((right + 18, py - 14), f"{threshold:.0f}s threshold", font=axis_font, fill="#9B1C1C")

    for name, pts, color in series:
        coords = []
        for x, yv in pts:
            px = left + (x - min_x) / (max_x - min_x) * (right - left)
            py = bottom - yv / max_y * (bottom - top)
            coords.append((px, py))
        if len(coords) > 1:
            draw.line(coords, fill=color, width=5)
        for px, py in coords:
            draw.ellipse((px - 7, py - 7, px + 7, py + 7), fill=color, outline="white", width=2)

    leg_x, leg_y = 1040, 55
    for i, (name, _, color) in enumerate(series):
        y = leg_y + i * 34
        draw.line((leg_x, y + 14, leg_x + 45, y + 14), fill=color, width=5)
        draw.ellipse((leg_x + 17, y + 6, leg_x + 31, y + 20), fill=color)
        draw.text((leg_x + 60, y), name, font=axis_font, fill=f"#{COLORS['ink']}")
    img.save(path)


def bar_chart(path: Path, title: str, labels: list[str], values: list[float], unit: str, colors: list[str]):
    w, h = 1600, 900
    img = Image.new("RGB", (w, h), "white")
    draw = ImageDraw.Draw(img)
    title_font = try_font(size=42)
    axis_font = try_font(size=23)
    val_font = try_font(size=25)
    draw.text((80, 45), title, font=title_font, fill=f"#{COLORS['ink']}")
    left, top, right, bottom = 140, 160, 1460, 740
    max_v = max(values) * 1.18 if values else 1
    for i in range(6):
        y = top + (bottom - top) * i / 5
        val = max_v * (1 - i / 5)
        draw.line((left, y, right, y), fill="#EDF1F6", width=2)
        draw.text((55, y - 13), f"{val:.0f}", font=axis_font, fill=f"#{COLORS['muted']}")
    n = len(values)
    gap = 38
    bar_w = (right - left - gap * (n + 1)) / n
    for i, (lab, val, color) in enumerate(zip(labels, values, colors)):
        x1 = left + gap + i * (bar_w + gap)
        x2 = x1 + bar_w
        y1 = bottom - val / max_v * (bottom - top)
        draw.rounded_rectangle((x1, y1, x2, bottom), radius=12, fill=color)
        vtxt = f"{val:.2f}{unit}" if unit == "x" else f"{int(val):,}{unit}"
        tw = draw.textbbox((0, 0), vtxt, font=val_font)[2]
        draw.text((x1 + (bar_w - tw) / 2, y1 - 36), vtxt, font=val_font, fill=f"#{COLORS['ink']}")
        words = lab.split()
        line1 = " ".join(words[:2])
        line2 = " ".join(words[2:])
        for j, ln in enumerate([line1, line2]):
            if not ln:
                continue
            tw = draw.textbbox((0, 0), ln, font=axis_font)[2]
            draw.text((x1 + (bar_w - tw) / 2, bottom + 18 + j * 28), ln, font=axis_font, fill=f"#{COLORS['muted']}")
    img.save(path)


def save_memory_chart(path: Path, data):
    seq = data["local_seq"]["rows"]
    par = data["local_par16"]["rows"]
    series = []
    for key_name, rows, color1, color2 in [
        ("Seq heap", seq, "#4C78A8", "#A0CBE8"),
        ("16w heap", par, "#59A14F", "#8CD17D"),
    ]:
        pts = [(r["botCount"], r["heapMB"]) for r in rows if r["heapMB"] is not None and r["totalMs"] is not None]
        series.append((key_name, pts, color1))
    line_chart(path, "Local Memory Growth During Stress Tests", series, y_label="Heap used (MB)")


def make_images(data):
    ASSETS.mkdir(parents=True, exist_ok=True)
    arch = ASSETS / "architecture.png"
    pipeline = ASSETS / "pipeline.png"
    local_chart = ASSETS / "local_scaling.png"
    aws_chart = ASSETS / "aws_scaling.png"
    capacity = ASSETS / "capacity.png"
    speedup = ASSETS / "speedup_n300.png"
    memory = ASSETS / "memory_growth.png"

    save_architecture_diagram(arch)
    save_pipeline_diagram(pipeline)

    local_series = [
        ("Local sequential", [(r["botCount"], r["totalMs"] / 1000) for r in data["local_seq"]["rows"] if r["totalMs"] is not None], "#4C78A8"),
        ("Local parallel 16w", [(r["botCount"], r["totalMs"] / 1000) for r in data["local_par16"]["rows"] if r["totalMs"] is not None], "#59A14F"),
    ]
    line_chart(local_chart, "Local Docker Scaling: Sequential vs Parallel", local_series, threshold=60)

    aws_series = [
        ("t3 seq", [(r["botCount"], r["totalMs"] / 1000) for r in data["aws_t3_seq"]["rows"] if r["totalMs"] is not None], "#4C78A8"),
        ("t3 2w", [(r["botCount"], r["totalMs"] / 1000) for r in data["aws_t3_par2"]["rows"] if r["totalMs"] is not None], "#F28E2B"),
        ("c7i seq", [(r["botCount"], r["totalMs"] / 1000) for r in data["aws_c7i_seq"]["rows"] if r["totalMs"] is not None], "#B07AA1"),
        ("c7i 16w", [(r["botCount"], r["totalMs"] / 1000) for r in data["aws_c7i_par16"]["rows"] if r["totalMs"] is not None], "#59A14F"),
    ]
    line_chart(aws_chart, "AWS EC2 Scaling: Burstable vs Dedicated Compute", aws_series, threshold=60)

    cap_labels = [data[k]["short"] for k in ["local_seq", "local_par16", "aws_t3_seq", "aws_t3_par2", "aws_c7i_seq", "aws_c7i_par16"]]
    cap_values = []
    for k in ["local_seq", "local_par16", "aws_t3_seq", "aws_t3_par2", "aws_c7i_seq", "aws_c7i_par16"]:
        cap_values.append(max_ok_under(data[k]["rows"])["botCount"])
    bar_chart(capacity, "Maximum Bot Count Completed Under 60 Seconds", cap_labels, cap_values, " bots", ["#4C78A8", "#59A14F", "#F28E2B", "#E15759", "#B07AA1", "#76B7B2"])

    speed_labels = ["Local 16w", "AWS t3 2w", "AWS c7i 16w"]
    speed_values = []
    for seq_key, par_key in [("local_seq", "local_par16"), ("aws_t3_seq", "aws_t3_par2"), ("aws_c7i_seq", "aws_c7i_par16")]:
        seq300 = row_at(data[seq_key]["rows"], 300)
        par300 = row_at(data[par_key]["rows"], 300)
        speed_values.append(seq300["totalMs"] / par300["totalMs"])
    bar_chart(speedup, "Parallel Speedup at n = 300", speed_labels, speed_values, "x", ["#59A14F", "#E15759", "#76B7B2"])

    save_memory_chart(memory, data)
    return {
        "arch": arch,
        "pipeline": pipeline,
        "local_chart": local_chart,
        "aws_chart": aws_chart,
        "capacity": capacity,
        "speedup": speedup,
        "memory": memory,
    }


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_cell_text(cell, text, bold=False, color="000000", size=9, align=WD_ALIGN_PARAGRAPH.LEFT):
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = align
    run = p.add_run(str(text))
    run.font.bold = bold
    run.font.size = Pt(size)
    run.font.color.rgb = RGBColor.from_string(color)
    for paragraph in cell.paragraphs:
        paragraph.paragraph_format.space_after = Pt(0)
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER


def table_style(table, header=True):
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    for row_i, row in enumerate(table.rows):
        for cell in row.cells:
            tc_pr = cell._tc.get_or_add_tcPr()
            tc_mar = tc_pr.first_child_found_in("w:tcMar")
            if tc_mar is None:
                tc_mar = OxmlElement("w:tcMar")
                tc_pr.append(tc_mar)
            for m in ["top", "start", "bottom", "end"]:
                node = tc_mar.find(qn(f"w:{m}"))
                if node is None:
                    node = OxmlElement(f"w:{m}")
                    tc_mar.append(node)
                node.set(qn("w:w"), "90" if m in ("top", "bottom") else "120")
                node.set(qn("w:type"), "dxa")
            if header and row_i == 0:
                set_cell_shading(cell, COLORS["header"])
                for p in cell.paragraphs:
                    for run in p.runs:
                        run.font.bold = True


def set_col_widths(table, widths):
    for row in table.rows:
        for cell, width in zip(row.cells, widths):
            cell.width = Inches(width)


def add_table(doc, headers, rows, widths, font_size=8.5, numeric_cols=None):
    numeric_cols = numeric_cols or set()
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    hdr = table.rows[0].cells
    for i, h in enumerate(headers):
        set_cell_text(hdr[i], h, bold=True, color=COLORS["ink"], size=font_size, align=WD_ALIGN_PARAGRAPH.CENTER)
    for row in rows:
        cells = table.add_row().cells
        for i, val in enumerate(row):
            align = WD_ALIGN_PARAGRAPH.CENTER if i in numeric_cols else WD_ALIGN_PARAGRAPH.LEFT
            set_cell_text(cells[i], val, size=font_size, color="111827", align=align)
    set_col_widths(table, widths)
    table_style(table)
    doc.add_paragraph()
    return table


def add_caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(8)
    r = p.add_run(text)
    r.font.italic = True
    r.font.size = Pt(9)
    r.font.color.rgb = RGBColor.from_string(COLORS["muted"])


def add_image(doc, path, width=6.3, caption=None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    run.add_picture(str(path), width=Inches(width))
    if caption:
        add_caption(doc, caption)


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = paragraph.add_run()
    fld_char1 = OxmlElement("w:fldChar")
    fld_char1.set(qn("w:fldCharType"), "begin")
    instr_text = OxmlElement("w:instrText")
    instr_text.set(qn("xml:space"), "preserve")
    instr_text.text = "PAGE"
    fld_char2 = OxmlElement("w:fldChar")
    fld_char2.set(qn("w:fldCharType"), "end")
    run._r.append(fld_char1)
    run._r.append(instr_text)
    run._r.append(fld_char2)


def configure_doc(doc):
    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(0.85)
    section.bottom_margin = Inches(0.75)
    section.left_margin = Inches(0.85)
    section.right_margin = Inches(0.85)
    section.header_distance = Inches(0.35)
    section.footer_distance = Inches(0.35)

    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Calibri"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.1

    for style_name, size, color, before, after in [
        ("Heading 1", 16, COLORS["blue"], 14, 7),
        ("Heading 2", 13, COLORS["blue"], 10, 5),
        ("Heading 3", 11.5, COLORS["dark_blue"], 7, 3),
    ]:
        st = styles[style_name]
        st.font.name = "Calibri"
        st._element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
        st.font.size = Pt(size)
        st.font.color.rgb = RGBColor.from_string(color)
        st.font.bold = True
        st.paragraph_format.space_before = Pt(before)
        st.paragraph_format.space_after = Pt(after)
        st.paragraph_format.keep_with_next = True

    header = section.header.paragraphs[0]
    header.text = "CloudMorph Air Hockey - Project Part 2"
    header.runs[0].font.size = Pt(9)
    header.runs[0].font.color.rgb = RGBColor.from_string(COLORS["muted"])
    footer = section.footer.paragraphs[0]
    add_page_number(footer)


def add_cover(doc):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(20)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    r = p.add_run("CS 450 - Project Part 2")
    r.font.size = Pt(15)
    r.font.color.rgb = RGBColor.from_string(COLORS["blue"])
    r.font.bold = True

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(40)
    p.paragraph_format.space_after = Pt(8)
    r = p.add_run("CloudMorph Air Hockey")
    r.font.size = Pt(31)
    r.font.bold = True
    r.font.color.rgb = RGBColor.from_string(COLORS["ink"])

    p = doc.add_paragraph()
    r = p.add_run("Cloud scalability evaluation for a server-side tournament workload")
    r.font.size = Pt(15)
    r.font.color.rgb = RGBColor.from_string(COLORS["muted"])

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(30)
    r = p.add_run("Prepared for: CS 450, 2026 Spring")
    r.font.size = Pt(11)
    r.font.bold = True

    team = [
        "Arda Dildar Senol - S029478",
        "Arda Akdogan - S025326",
        "Huseyin Ziyadanoglu - S028294",
        "Gokalp Sagnak - S033950",
    ]
    for item in team:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.2)
        p.paragraph_format.space_after = Pt(2)
        p.add_run(item)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(24)
    r = p.add_run("Project path")
    r.font.bold = True
    doc.add_paragraph(str(ROOT))

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(18)
    r = p.add_run("Report focus")
    r.font.bold = True
    p = doc.add_paragraph(
        "This report documents the Part 2 implementation and evaluation stage: server-side headless simulation, "
        "round-robin stress testing, local Docker baselines, AWS EC2 measurements, and the interpretation of "
        "parallel scaling behavior under CPU-bound tournament workloads."
    )
    p.paragraph_format.line_spacing = 1.15
    doc.add_page_break()


def add_callout(doc, title, text):
    table = doc.add_table(rows=1, cols=1)
    table.style = "Table Grid"
    cell = table.cell(0, 0)
    set_cell_shading(cell, "F4F7FB")
    cell.text = ""
    p = cell.paragraphs[0]
    r = p.add_run(title)
    r.font.bold = True
    r.font.color.rgb = RGBColor.from_string(COLORS["dark_blue"])
    r.font.size = Pt(10.5)
    p = cell.add_paragraph(text)
    p.paragraph_format.space_after = Pt(0)
    p.runs[0].font.size = Pt(10)
    table_style(table, header=False)
    doc.add_paragraph()


def build_summary_tables(data):
    capacity_rows = []
    for k in ["local_seq", "local_par16", "aws_t3_seq", "aws_t3_par2", "aws_c7i_seq", "aws_c7i_par16"]:
        ds = data[k]
        ok = max_ok_under(ds["rows"])
        fail = first_failure(ds["rows"])
        capacity_rows.append([
            ds["environment"],
            ds["mode"],
            ds["workers"],
            str(ok["botCount"]) if ok else "-",
            fmt_num(ok["matchCount"]) if ok else "-",
            fmt_seconds(ok["totalMs"]) if ok else "-",
            f"{fail['botCount']} ({fail['status']})" if fail else "-",
        ])
    speed_rows = []
    for name, seq_key, par_key in [
        ("Local i7 Docker", "local_seq", "local_par16"),
        ("AWS t3.medium", "aws_t3_seq", "aws_t3_par2"),
        ("AWS c7i.4xlarge", "aws_c7i_seq", "aws_c7i_par16"),
    ]:
        seq = row_at(data[seq_key]["rows"], 300)
        par = row_at(data[par_key]["rows"], 300)
        speed = seq["totalMs"] / par["totalMs"] if seq and par else None
        speed_rows.append([name, fmt_seconds(seq["totalMs"]), fmt_seconds(par["totalMs"]), fmt_ratio(speed)])
    return capacity_rows, speed_rows


def add_sections(doc, data, imgs):
    doc.add_heading("Abstract", level=1)
    doc.add_paragraph(
        "This report presents the second stage of the CloudMorph Air Hockey project, where the original browser-based "
        "game was extended into a scalable tournament platform and evaluated as a cloud gaming workload. The central "
        "workload parameter is the number of bots in a round-robin tournament. Because the number of matches follows "
        "M = n(n - 1) / 2, small increases in bot count quickly create much larger CPU-bound workloads. The backend "
        "was extended with a headless physics simulation, tournament orchestration, metrics collection, sequential "
        "execution, and worker-thread parallel execution. The system was tested on local Docker and AWS EC2 instances "
        "using stress-test runs with a 60-second practical completion threshold."
    )
    doc.add_paragraph(
        "The measurements show that cloud deployment is not automatically faster than local execution. AWS t3.medium, "
        "a burstable 2-vCPU instance, did not provide useful parallel speedup under sustained CPU pressure. In contrast, "
        "AWS c7i.4xlarge, a 16-vCPU compute instance, reached the strongest parallel result and completed n = 1100 "
        "bots under the threshold. The main conclusion is that cloud benefit appears when the instance type matches "
        "the workload: CPU-bound, embarrassingly parallel simulations need sustained compute capacity rather than "
        "burstable budget resources."
    )

    doc.add_heading("1. Introduction", level=1)
    doc.add_paragraph(
        "Cloud gaming systems require more than a playable interface. They also need deployment structure, reliable "
        "backend services, and measurable behavior under increasing load. In Part 1, the project was framed as a "
        "transformation of an existing Air Hockey game into a cloud-scalable tournament system. Part 2 completes that "
        "direction by moving tournament execution to the server side and using the tournament itself as a repeatable "
        "performance workload."
    )
    doc.add_paragraph(
        "The reason round-robin tournaments are useful for this project is that their workload grows quadratically. "
        "With n bots, the system must simulate n(n - 1) / 2 matches. This gives the report a clear scaling axis: "
        "botCount. The project can therefore compare local Docker and AWS environments not by vague impressions of "
        "speed, but by measured tournament completion time, average match time, CPU pressure, memory usage, and the "
        "largest bot count that remains practical."
    )

    doc.add_heading("2. Project Implementation", level=1)
    doc.add_paragraph(
        "The project keeps the original frontend experience, but adds a server-side tournament engine for measurement. "
        "The frontend remains a browser-based HTML5 Canvas game served through Nginx. The backend is a Node.js and "
        "Express service that exposes endpoints for score storage, tournament execution, benchmarking, health checks, "
        "and metrics. The most important API endpoints for Part 2 are /api/tournament/run, /api/benchmark, "
        "/api/metrics, and /api/health."
    )

    implementation_rows = [
        ["backend/server.js", "Express API server; exposes tournament, benchmark, metrics, and health endpoints."],
        ["backend/tournament.js", "TournamentOrchestrator; creates pairings, runs sequential or parallel tournaments, calculates standings and champion."],
        ["backend/simulation.js", "Headless air hockey physics engine ported from the browser game for server-side execution."],
        ["backend/metrics.js", "MetricsCollector; records latency, tournament timing, CPU sampling, and system summaries."],
        ["backend/stress-test.js", "CLI stress-test runner; increases botCount until timeout, memory limit, or exception."],
        ["backend/match-worker.js", "Worker-thread match runner used by parallel tournament mode."],
    ]
    add_table(doc, ["File", "Role in Part 2"], implementation_rows, [1.8, 4.7], font_size=8.8)

    add_image(doc, imgs["arch"], width=6.5, caption="Figure 1. System architecture used for local and cloud tournament evaluation.")

    doc.add_heading("3. Tournament Model and Parameters", level=1)
    doc.add_paragraph(
        "Each tournament uses a round-robin model: every bot plays every other bot exactly once. The workload formula "
        "is M = n(n - 1) / 2, where n is the bot count and M is the total match count. This formula is the reason the "
        "same application becomes a useful stress-test target; n = 100 requires 4,950 matches, while n = 1100 requires "
        "604,450 matches."
    )
    parameter_rows = [
        ["Board width", "770 px", "Simulation rink width."],
        ["Board height", "520 px", "Simulation rink height."],
        ["Goal height", "190 px", "Goal opening used by the physics engine."],
        ["MAX_SCORE", "7", "A match ends when one bot reaches seven goals."],
        ["MAX_FRAMES", "30,000", "Safety cap that prevents infinite matches."],
        ["Bot speed", "3.0 to 6.5", "Linearly interpolated by bot difficulty."],
        ["Acceleration", "0.20 to 0.50", "Controls paddle movement response."],
        ["Reaction delay", "12 to 1 frames", "Lower values represent stronger bots."],
        ["Accuracy", "35 to 4", "Lower error range represents stronger bots."],
    ]
    add_table(doc, ["Parameter", "Value / Range", "Meaning"], parameter_rows, [1.55, 1.35, 3.6], font_size=8.5)

    metric_rows = [
        ["botCount", "Input workload size."],
        ["matchCount", "Derived workload size using M = n(n - 1) / 2."],
        ["totalMs", "Total tournament wall-clock time."],
        ["avgMatchMs, minMatchMs, maxMatchMs", "Per-match timing behavior."],
        ["cpuUserMs, cpuSystemMs, cpuPercent", "CPU pressure recorded in local runs."],
        ["heapMB, rssMB", "JavaScript heap and resident memory usage."],
        ["avg latency, p95 latency", "API-level response timing collected by middleware."],
    ]
    add_table(doc, ["Metric", "Use in the report"], metric_rows, [2.2, 4.3], font_size=8.8)

    doc.add_heading("4. Deployment and Evaluation Pipeline", level=1)
    doc.add_paragraph(
        "The local environment uses Docker Compose with two containers: a frontend Nginx container and a backend "
        "Node.js container. The frontend is exposed through port 8081 in local testing, while the backend API uses "
        "port 3000. The repository also contains AWS ECS/Fargate deployment assets, including ECR repository setup, "
        "an ECS task definition, CloudWatch log configuration, awsvpc networking, a security group, and a Fargate "
        "task definition with 512 CPU units and 1024 MB memory."
    )
    add_callout(
        doc,
        "Important deployment clarification",
        "The measured cloud stress-test results in this report come from AWS EC2 instances, not from ECS/Fargate. "
        "ECS/Fargate was prepared in the repository, but the actual Part 2 measurements were executed on EC2 because "
        "the AWS Academy environment restricted parts of the ECS/ECR workflow and larger instance choices."
    )
    add_image(doc, imgs["pipeline"], width=6.5, caption="Figure 2. Stress-test pipeline used for local Docker and AWS EC2 measurements.")

    doc.add_heading("5. Experimental Setup", level=1)
    setup_rows = []
    for k in ["local_seq", "local_par16", "aws_t3_seq", "aws_t3_par2", "aws_c7i_seq", "aws_c7i_par16"]:
        ds = data[k]
        setup_rows.append([ds["environment"], ds["mode"], ds["workers"], ds["cpu"], ds["ram"]])
    add_table(doc, ["Environment", "Mode", "Workers", "CPU", "RAM"], setup_rows, [1.45, 0.78, 0.65, 2.35, 1.27], font_size=7.5, numeric_cols={2})
    doc.add_paragraph(
        "The main threshold was 60 seconds. A run is considered practical if the tournament completes below this "
        "threshold. The first timeout or exception after a successful run is treated as the tested limit for that "
        "environment and mode. For local runs, memory and CPU fields were available in the reconstructed result files. "
        "For the uploaded AWS CSVs, the most reliable shared fields are bot count, match count, total time, average "
        "match time, min/max match time, champion, and status."
    )

    doc.add_heading("6. Results", level=1)
    capacity_rows, speed_rows = build_summary_tables(data)
    add_table(
        doc,
        ["Environment", "Mode", "Workers", "Max OK n", "Matches at max OK", "Time", "Next limit"],
        capacity_rows,
        [1.45, 0.78, 0.55, 0.75, 1.05, 0.75, 1.17],
        font_size=7.4,
        numeric_cols={2, 3, 4, 5},
    )
    add_image(doc, imgs["capacity"], width=6.5, caption="Figure 3. Maximum tested bot count completed under the 60-second threshold.")
    doc.add_paragraph(
        "The capacity table shows the clearest difference between instance classes. Local sequential execution reached "
        "n = 500 under the threshold, and local 16-worker parallel mode reached n = 900. AWS t3.medium reached only "
        "n = 300 in both sequential and 2-worker modes. AWS c7i.4xlarge reached n = 300 sequentially, but its 16-worker "
        "parallel run reached n = 1100, the strongest result in the uploaded measurements."
    )

    resource_rows = build_resource_rows(data)
    doc.add_heading("Resource usage summary", level=2)
    add_table(
        doc,
        ["Run", "Mode / wkrs", "Max OK n", "CPU usage %", "Peak heap MB", "Peak RSS MB", "Cache / buffer"],
        resource_rows,
        [0.9, 0.85, 0.65, 0.78, 0.85, 0.82, 1.65],
        font_size=7.0,
        numeric_cols={1, 2, 3, 4, 5, 6},
    )
    doc.add_paragraph(
        "CPU percentage is reported as an aggregate process value in the local reconstructed CSVs, so parallel runs can "
        "exceed 100 percent because multiple worker threads consume multiple cores. For AWS c7i rows, CPU usage comes "
        "from the attached CloudWatch CPUUtilization export and is marked as CW avg. Peak heap and RSS represent Node.js "
        "process memory. Cache or OS buffer usage was not directly instrumented by the project scripts, and the uploaded "
        "AWS stress-test CSVs contain timing fields but not memory fields."
    )

    add_table(doc, ["Environment", "Sequential time at n=300", "Parallel time at n=300", "Speedup"], speed_rows, [1.85, 1.55, 1.55, 1.0], font_size=8.5, numeric_cols={1, 2, 3})
    add_image(doc, imgs["speedup"], width=6.5, caption="Figure 4. Parallel speedup at n = 300 for local and AWS environments.")
    doc.add_paragraph(
        "The n = 300 comparison explains why instance type matters. Local Docker improved from 21.35 s sequentially "
        "to 5.00 s with 16 workers, a 4.27x speedup. AWS t3.medium did not improve; the 2-worker result was slightly "
        "slower than sequential execution. AWS c7i.4xlarge improved from 27.60 s sequentially to 3.44 s with 16 workers, "
        "an 8.02x speedup."
    )

    add_image(doc, imgs["local_chart"], width=6.5, caption="Figure 5. Local Docker scaling results across increasing tournament sizes.")
    add_image(doc, imgs["aws_chart"], width=6.5, caption="Figure 6. AWS EC2 scaling results across burstable and dedicated compute instances.")
    add_image(doc, imgs["memory"], width=6.5, caption="Figure 7. Local heap growth during sequential and 16-worker stress tests.")

    detailed_rows = []
    for k in ["local_seq", "local_par16", "aws_t3_seq", "aws_t3_par2", "aws_c7i_seq", "aws_c7i_par16"]:
        ds = data[k]
        for r in ds["rows"]:
            if r["botCount"] in (100, 300, 500, 900, 1100, 1300):
                detailed_rows.append([
                    ds["short"],
                    str(r["botCount"]),
                    fmt_num(r["matchCount"]),
                    fmt_seconds(r["totalMs"]),
                    f"{r['avgMatchMs']:.2f}" if r["avgMatchMs"] is not None else "-",
                    r["status"],
                ])
    add_table(
        doc,
        ["Run", "n", "Matches", "Total time", "Avg match ms", "Status"],
        detailed_rows,
        [1.25, 0.45, 1.1, 1.0, 1.0, 1.7],
        font_size=7.5,
        numeric_cols={1, 2, 3, 4},
    )

    doc.add_heading("7. Discussion", level=1)
    doc.add_paragraph(
        "The results support three main observations. First, cloud execution is not automatically faster. AWS t3.medium "
        "is a burstable instance, so sustained CPU-heavy work can lose the benefit of short-term CPU burst capacity. "
        "For this project, that meant parallel workers added overhead without meaningful throughput gain."
    )
    doc.add_paragraph(
        "Second, the tournament workload is strongly CPU-bound. Memory grew with n, especially in the larger local "
        "parallel run, but the practical limit appeared mostly through total tournament time and CPU saturation. The "
        "average match time stayed small, while total time grew rapidly because the number of matches grew quadratically."
    )
    doc.add_paragraph(
        "Third, cloud advantage appears when the workload can use real sustained parallel compute. The c7i.4xlarge "
        "parallel run completed n = 1100 under 60 seconds and completed n = 900 in 30.14 s. The local 16-worker run "
        "completed n = 900 in 42.78 s. This means c7i achieved about 1.42x the throughput at that workload and about "
        "30 percent lower wall-clock time."
    )

    doc.add_heading("8. Limitations", level=1)
    limitations = [
        "The AWS results are EC2 measurements, while ECS/Fargate remains a prepared deployment path in the repository.",
        "The AWS t3.medium instance is burstable, so its sustained CPU behavior is not equivalent to dedicated compute.",
        "The simulation includes randomness, so repeated tournaments may differ slightly in champion and match timing.",
        "The local and cloud machines have different CPU generations, memory sizes, and virtualization behavior.",
        "Autoscaling and multi-instance load balancing were not evaluated in these stress tests.",
        "The AWS CSVs do not include the same CPU and memory fields as the local reconstructed files.",
    ]
    for item in limitations:
        p = doc.add_paragraph(style=None)
        p.style = doc.styles["Normal"]
        p.paragraph_format.left_indent = Inches(0.25)
        p.paragraph_format.first_line_indent = Inches(-0.15)
        p.add_run("- ").bold = False
        p.add_run(item)

    doc.add_heading("9. Conclusion", level=1)
    doc.add_paragraph(
        "Part 2 transformed CloudMorph Air Hockey from a mostly browser-side game into a measurable cloud gaming "
        "workload. The backend can now run headless tournaments, expose benchmark and metrics APIs, execute sequential "
        "or parallel simulations, and produce CSV/JSON stress-test results. The main evaluation result is nuanced: "
        "AWS budget compute did not outperform the local machine, but AWS dedicated compute showed strong parallel "
        "scaling. For future work, the next natural step is to deploy the same measurement path behind ECS/Fargate or "
        "an autoscaled service, then compare not only single-task speed but also multi-user service capacity."
    )

    doc.add_heading("Appendix A. Data Sources", level=1)
    source_rows = []
    for ds in DATASETS:
        source_rows.append([ds["short"], ds["mode"], str(ds["file"])])
    add_table(doc, ["Label", "Mode", "CSV path"], source_rows, [1.15, 0.85, 4.5], font_size=7)
    doc.add_paragraph("Repository path: " + str(ROOT))


def build_docx(data, imgs):
    doc = Document()
    configure_doc(doc)
    add_cover(doc)
    add_sections(doc, data, imgs)
    doc.save(DOCX_PATH)
    return DOCX_PATH


def main():
    data = load_data()
    imgs = make_images(data)
    path = build_docx(data, imgs)
    print(path)


if __name__ == "__main__":
    main()
