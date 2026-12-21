import datetime
import os

import db

FILE = os.path.join(db.FOLDER, "журнал-демо.txt" if db.DEMO else "журнал.txt")
SEPARATOR = " | "


def clean(text):
    return " ".join(str(text).replace("|", "/").split())


def person(user):
    return user["name"] + " (" + user["login"] + ")"


def write(who, source, text):
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    now = datetime.datetime.now()
    parts = [now.strftime("%d.%m.%Y"), now.strftime("%H:%M:%S"), clean(who), clean(source), clean(text)]
    try:
        with open(FILE, "a", encoding="utf-8") as f:
            f.write(SEPARATOR.join(parts) + "\n")
    except OSError:
        print("Журнал не записан: файл занят или недоступен.")


def read_last(limit, sources=None):
    if not os.path.exists(FILE):
        return []
    with open(FILE, encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()
    result = []
    for line in reversed(lines):
        parts = line.split(SEPARATOR, 4)
        if len(parts) != 5 or (sources is not None and parts[3] not in sources):
            continue
        result.append({"date": parts[0], "time": parts[1], "who": parts[2], "source": parts[3], "text": parts[4]})
        if len(result) == limit:
            break
    return result
