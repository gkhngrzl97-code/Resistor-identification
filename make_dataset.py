"""80 эсэргүүцлийн Excel үүсгэж/шинэчилж, Kaggle зургийг C баганад оруулна.
Өмнөх өдрүүдийн баганыг устгахгүй."""
import excel_log as x

path = x.workbook_path()
x.os.makedirs(x.DATA, exist_ok=True)
wb, ws = x.open_book(path)
n = x.add_images(ws)
wb.save(path)
print("Файл:", path)
print(f"Зураг орсон: {n} / 80")
if n == 0:
    print("Эхлээд: python kaggle_download.py barrettotte/resistors")
