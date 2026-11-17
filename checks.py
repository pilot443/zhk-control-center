import math


def is_int(text):
    text = text.strip()
    if text.startswith("-"):
        text = text[1:]
    return text.isdecimal()


def is_number(text):
    text = text.strip().replace(",", ".")
    if text.startswith("-"):
        text = text[1:]
    if text.count(".") > 1 or not text.replace(".", "").isdecimal():
        return False
    return math.isfinite(float(text))


def to_number(text):
    return float(text.strip().replace(",", "."))


def safe_cell(text):
    text = str(text)
    if text.startswith("=") or text.startswith("+") or text.startswith("-") or text.startswith("@"):
        return "'" + text
    return text
