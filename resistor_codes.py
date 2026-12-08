# IEC 60062 стандартын өнгөний кодыг нэг дор хадгалсан модуль.
# Бусад бүх файл эндээс импортлоно, ингэснээр алдаа нэг газар л гарна.

# Цифрийн өнгө (1, 2-р цагираг): өнгө -> тоо
DIGIT = {
    "Black": 0, "Brown": 1, "Red": 2, "Orange": 3, "Yellow": 4,
    "Green": 5, "Blue": 6, "Violet": 7, "Grey": 8, "White": 9,
}

# Үржүүлэгч (3-р цагираг): өнгө -> үржүүлэгчийн утга (Ohm)
MULTIPLIER = {
    "Black": 1, "Brown": 10, "Red": 100, "Orange": 1e3, "Yellow": 1e4,
    "Green": 1e5, "Blue": 1e6, "Violet": 1e7, "Grey": 1e8, "White": 1e9,
    "Gold": 0.1, "Silver": 0.01,
}

# Хүлцэл (4-р цагираг): өнгө -> хувь (%)
TOLERANCE = {
    "Brown": 1, "Red": 2, "Green": 0.5, "Blue": 0.25, "Violet": 0.1,
    "Grey": 0.05, "Gold": 5, "Silver": 10,   # 4-цагираг дээр "өнгөгүй" = 20%
}

# Урвуу хүснэгтүүд (утгаас өнгө олоход хэрэгтэй)
DIGIT_REV = {v: k for k, v in DIGIT.items()}
MULT_REV = {v: k for k, v in MULTIPLIER.items()}


def format_ohm(value):
    """Ohm-ийн тоог '220Ω', '4.7kΩ', '1MΩ' хэлбэртэй текст болгоно."""
    if value >= 1e6:
        return f"{value / 1e6:g}MΩ"
    if value >= 1e3:
        return f"{value / 1e3:g}kΩ"
    return f"{value:g}Ω"


def colors_to_value(bands):
    """
    4 өнгөний жагсаалтаас (жишээ: ['Red','Red','Brown','Gold'])
    (утга_Ohm, хүлцэл_%) буцаана. Хүчингүй дараалал бол None буцаана.
    """
    if len(bands) != 4:
        return None
    c1, c2, c3, c4 = bands
    # 1, 2-р цагираг заавал цифрийн өнгө, 3 нь үржүүлэгч, 4 нь хүлцэл байх ёстой
    if c1 not in DIGIT or c2 not in DIGIT:
        return None
    if c3 not in MULTIPLIER or c4 not in TOLERANCE:
        return None
    base = DIGIT[c1] * 10 + DIGIT[c2]          # хоёр оронтой үндсэн тоо
    value = base * MULTIPLIER[c3]              # үржүүлэгчээр үржүүлнэ
    return round(value, 4), TOLERANCE[c4]


def value_to_colors(value, tolerance_color="Gold"):
    """
    Ohm-ийн утгаас (жишээ: 220) 4 өнгийн дарааллыг гаргана.
    Хоёр оронтой үндсэн тоо (10..99) × 10^n хэлбэрээр илэрхийлнэ.
    """
    for exp in (-2, -1, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9):
        mult = 10 ** exp
        base = round(value / mult, 6)
        if 10 <= base <= 99 and abs(base - round(base)) < 1e-9:
            base = int(round(base))
            mult_color = MULT_REV[round(mult, 4)] if round(mult, 4) in MULT_REV else None
            if mult_color is None:
                continue
            d1, d2 = divmod(base, 10)
            return [DIGIT_REV[d1], DIGIT_REV[d2], mult_color, tolerance_color]
    raise ValueError(f"{value} Ω-ийг 4 цагирагаар илэрхийлэх боломжгүй")


if __name__ == "__main__":
    # Өөрийн шалгалт: README дахь жишээтэй таарах ёстой
    assert colors_to_value(["Red", "Red", "Brown", "Gold"]) == (220, 5)
    assert colors_to_value(["Brown", "Black", "Orange", "Gold"]) == (10000, 5)
    assert colors_to_value(["Brown", "Black", "Gold", "Gold"]) == (1.0, 5)
    assert value_to_colors(220) == ["Red", "Red", "Brown", "Gold"]
    assert value_to_colors(1.0) == ["Brown", "Black", "Gold", "Gold"]
    print("IEC 60062 шалгалт амжилттай ✔")