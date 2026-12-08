"""Excel: A = нэр, B = өнгөний код, C = dataset зураг, D... = танисан өдөр бүрийн тоо ширхэг."""
import datetime
import glob
import os
import re

from openpyxl import Workbook, load_workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Font

from resistor_codes import format_ohm, value_to_colors

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
RAW = os.path.join(DATA, "raw_kaggle", "barrettotte__resistors")
E12 = [10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82]
HEADER = ["Resistance Name", "Color Code", "Dataset"]


def workbook_path():
    """.xlsm байвал түүнийг, үгүй бол .xlsx-ийг ашиглана."""
    xlsm = os.path.join(DATA, "resistor_dataset.xlsm")
    return xlsm if os.path.exists(xlsm) else os.path.join(DATA, "resistor_dataset.xlsx")


def standard_values():
    return [round(b * d, 4) for d in (.1, 1, 10, 100, 1e3, 1e4, 1e5) for b in E12][:80]


def open_book(path):
    if os.path.exists(path):
        wb = load_workbook(path, keep_vba=path.endswith(".xlsm"))
        if "Resistors" in wb.sheetnames:
            ws = wb["Resistors"]
            if [ws.cell(1, i).value for i in (1, 2, 3)] == HEADER:
                return wb, ws
            wb.remove(ws)                      # хуучин бүтэцтэй хуудсыг шинэчилнэ
        ws = wb.create_sheet("Resistors", 0)
    else:
        wb = Workbook()
        ws = wb.active
        ws.title = "Resistors"
    ws.append(HEADER)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for v in standard_values():
        ws.append([format_ohm(v), " - ".join(value_to_colors(v)), ""])
    for col, width in zip("ABC", (18, 34, 24)):
        ws.column_dimensions[col].width = width
    ws.freeze_panes = "D2"
    return wb, ws


def sample_image(value):
    """Kaggle-ээс татсан хавтаснаас (жишээ: 4B-1K2-T5) нэг зураг олно."""
    for folder in glob.glob(os.path.join(RAW, "**", "4B-*"), recursive=True):
        m = re.fullmatch(r"4B-(\d+)([RKM])(\d*)-T\d+", os.path.basename(folder))
        if not m:
            continue
        v = float(f"{m[1]}.{m[3] or 0}") * {"R": 1, "K": 1e3, "M": 1e6}[m[2]]
        if abs(v - value) < 1e-6:
            files = sorted(f for f in glob.glob(os.path.join(folder, "*"))
                           if f.lower().endswith((".jpg", ".jpeg", ".png")))
            if files:
                return files[0]
    return None


def add_images(ws):
    """C баганад зураг оруулна. Олдохгүй бол тэгж бичнэ."""
    from PIL import Image
    thumbs = os.path.join(DATA, "thumbs")
    os.makedirs(thumbs, exist_ok=True)
    ws._images = []
    count = 0
    values = {format_ohm(v): v for v in standard_values()}
    for row in range(2, ws.max_row + 1):
        value = values.get(ws.cell(row, 1).value)
        if value is None:
            continue
        src = sample_image(value)
        if not src:
            ws.cell(row, 3).value = "зураг олдоогүй"
            continue
        thumb = os.path.join(thumbs, f"{row}.png")
        im = Image.open(src).convert("RGB")
        im.thumbnail((150, 60))
        im.save(thumb)
        ws.cell(row, 3).value = None
        ws.add_image(XLImage(thumb), f"C{row}")
        ws.row_dimensions[row].height = 48
        count += 1
    return count


def log_counts(counter, unknown_n, path=None, day=None):
    """Тухайн өдрийн баганад тоог нэмнэ. Шинэ өдөр бол шинэ багана үүснэ."""
    path = path or workbook_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    wb, ws = open_book(path)
    day = day or datetime.date.today().isoformat()
    col = next((c.column for c in ws[1] if str(c.value) == day), None)
    if col is None:
        col = ws.max_column + 1
        ws.cell(1, col, day).font = Font(bold=True)
        ws.column_dimensions[ws.cell(1, col).column_letter].width = 13
    rows = {ws.cell(r, 1).value: r for r in range(2, ws.max_row + 1)}
    items = [(format_ohm(v), n) for v, n in sorted(counter.items())]
    if unknown_n:
        items.append(("Unknown", unknown_n))
    for name, n in items:
        if name not in rows:
            rows[name] = ws.max_row + 1
            ws.cell(rows[name], 1, name)
        cell = ws.cell(rows[name], col)
        cell.value = (cell.value or 0) + n
        cell.alignment = Alignment(horizontal="center")
    # openpyxl дахин хадгалахад зураг алдагдаж болзошгүй тул дахин оруулна
    if os.path.isdir(RAW):
        add_images(ws)
    wb.save(path)
    return path
