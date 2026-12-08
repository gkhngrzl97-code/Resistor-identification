import os
import sys
from collections import Counter
from kaggle.api.kaggle_api_extended import KaggleApi

BASE = os.path.dirname(os.path.abspath(__file__))

# Команд дээрх нэрийг авна: python kaggle_download.py owner/dataset
if len(sys.argv) < 2:
    print("Хэрэглээ: python kaggle_download.py owner/dataset")
    sys.exit(1)
REF = sys.argv[1]

dest = os.path.join(BASE, "data", "raw_kaggle", REF.replace("/", "__"))
os.makedirs(dest, exist_ok=True)

api = KaggleApi()
api.authenticate()
print("Татаж байна:", REF)
api.dataset_download_files(REF, path=dest, unzip=True)

# Бүтцийг шалгах: өргөтгөл бүрээр файл тоолно
ext_count = Counter()
folders = Counter()
for root, dirs, files in os.walk(dest):
    for f in files:
        ext_count[os.path.splitext(f)[1].lower()] += 1
    rel = os.path.relpath(root, dest)
    if files:
        folders[rel] = len(files)

print("\nФайлын төрөл:")
for ext, n in ext_count.most_common():
    print(f"  {ext or '(өргөтгөлгүй)'}: {n}")

print("\nХавтас бүрийн файлын тоо (эхний 25):")
for rel, n in list(folders.items())[:25]:
    print(f"  {rel}: {n}")

print("\nЗамууд:", dest)