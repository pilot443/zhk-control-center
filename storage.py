import os
import json

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "данные")
FILE = os.path.join(FOLDER, "состояние.json")


def save(objects, tickets, day):
    if not os.path.exists(FOLDER):
        os.mkdir(FOLDER)
    temp = FILE + ".tmp"
    f = open(temp, "w", encoding="utf-8")
    json.dump({"day": day, "objects": objects, "tickets": tickets}, f, ensure_ascii=False, indent=1)
    f.close()
    os.replace(temp, FILE)


def load():
    if not os.path.exists(FILE):
        return None
    f = open(FILE, "r", encoding="utf-8")
    state = json.load(f)
    f.close()
    return state


def erase():
    if os.path.exists(FILE):
        os.remove(FILE)
