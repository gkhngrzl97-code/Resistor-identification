"""python live_camera.py [камерын дугаар]
Эсэргүүцлийг УТСААР нь барьж, биеийг нь шар хүрээний дотор бараг дүүргэж хэвтээ тааруулна.
q = гарах, space = Excel-д бүртгэх, s = зургийг unknown хавтсанд хадгалах"""
import os
import sys
import time
from collections import Counter, deque

import cv2

from excel_log import log_counts
from pipeline import OUT, write_png
from resistor_vision import aim_box, recognise_aimed, short


def open_camera(index):
    backends = [cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY] if os.name == "nt" else [cv2.CAP_ANY]
    for backend in backends:
        cap = cv2.VideoCapture(index, backend)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        for _ in range(20):
            ok, frame = cap.read()
            if ok and frame is not None and frame.mean() > 3:
                return cap
            time.sleep(0.05)
        cap.release()
    sys.exit("Камер нээгдсэнгүй. Windows Settings > Privacy > Camera-г асааж, Zoom/Teams-ийг хаагаад "
             "дахин оролдоно уу. Эсвэл: python live_camera.py 1")


def main():
    cap = open_camera(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
    unknown = os.path.join(OUT, "unknown")
    os.makedirs(unknown, exist_ok=True)
    votes, last, frame_i, label, stable = deque(maxlen=12), None, 0, "...", None
    while True:
        ok, frame = cap.read()
        if not ok:
            print("Камераас кадр ирсэнгүй.")
            break
        frame_i += 1
        x0, y0, x1, y1 = aim_box(frame.shape[1], frame.shape[0])
        if frame_i % 3 == 0:
            last = recognise_aimed(frame)
            votes.append(last["value"])
            answers = Counter(v for v in votes if v is not None).most_common(2)
            # дор хаяж 4 кадр ижил, дараагийнхаас 3 дахин олон байж гэмээнэ харуулна
            stable = None
            if answers and answers[0][1] >= 4 and (len(answers) == 1 or answers[0][1] >= 3 * answers[1][1]):
                stable = answers[0][0]
            label = short(stable) if stable is not None else "? align the resistor, hold still"
        view = frame.copy()
        cv2.rectangle(view, (x0 - 2, y0 - 2), (x1 + 2, y1 + 2), (0, 255, 255), 2)
        cv2.putText(view, label, (20, 45), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 255, 255), 2)
        cv2.putText(view, "space log | s save | q quit", (20, frame.shape[0] - 25),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
        cv2.imshow("Resistor", view)
        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        if key == ord("s") and last is not None:
            path = os.path.join(unknown, f"live_{int(time.time())}.png")
            write_png(path, last["crop"])
            print("Хадгалсан:", path)
        if key == ord(" ") and stable is not None:
            try:
                log_counts(Counter([stable]), 0)
                print("Excel-д бүртгэв:", short(stable))
            except PermissionError:
                print("Excel файл нээлттэй байна. Хаагаад дахин дарна уу.")
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
