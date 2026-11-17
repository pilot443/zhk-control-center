import json
import os
import sqlite3
import tempfile
from pathlib import Path

import auth
import data
import db
import storage

passed = 0


def check(name, condition):
    global passed
    assert condition, name
    passed += 1
    print("ОК " + name)


with tempfile.TemporaryDirectory(prefix="sqlite-storage-") as folder:
    storage.FOLDER = folder
    storage.FILE = str(Path(folder) / "кабинет.db")
    db.FILE = storage.FILE
    objects = data.start_objects()
    tickets = data.start_tickets()
    objects[0]["history"] = {"газ": [1, 2, 3], "отопление": []}
    original = {"objects": objects, "tickets": tickets, "day": 7}
    legacy = Path(folder) / "состояние.json"
    legacy.write_text(json.dumps(original, ensure_ascii=False), encoding="utf-8")
    check("старый JSON перенесён без потерь", storage.load() == original)
    check("новый файл является SQLite", Path(storage.FILE).read_bytes().startswith(b"SQLite format 3"))
    check("старый файл сохранён как копия", not legacy.exists() and Path(str(legacy) + ".migrated").exists())
    check("повторное чтение возвращает то же состояние", storage.load() == original)
    conn = db.connect(storage.FILE)
    auth.seed_users(conn)
    accounts = db.count_users(conn)
    check("состояние доступно SQL-запросом", conn.execute("SELECT COUNT(*) FROM center_objects").fetchone()[0] == 5)
    check("история доступна SQL-запросом", conn.execute("SELECT COUNT(*) FROM center_history").fetchone()[0] == 3)
    check("внешние ключи корректны", conn.execute("PRAGMA foreign_key_check").fetchone() is None)
    conn.close()
    storage.save(list(reversed(objects)), tickets, 8)
    check("порядок объектов сохранён", storage.load()["objects"] == list(reversed(objects)))
    try:
        storage.save(objects + [objects[0]], tickets, 9)
    except sqlite3.IntegrityError:
        pass
    else:
        raise AssertionError("Нарушение первичного ключа должно откатить запись")
    check("неполная запись откатилась", storage.load()["day"] == 8 and len(storage.load()["objects"]) == 5)
    storage.erase()
    check("сброс центра удалил состояние", storage.load() is None)
    conn = db.connect(storage.FILE)
    check("сброс центра сохранил пользователей", db.count_users(conn) == accounts)
    check("после сброса нет осиротевших строк", conn.execute("PRAGMA foreign_key_check").fetchone() is None)
    conn.close()
    legacy.write_text(json.dumps(original), encoding="utf-8")
    check("старый JSON повторно не импортируется после сброса", storage.load() is None)
    storage.save([], [], 1)
    check("пустое состояние отличается от отсутствующего", storage.load() == {"objects": [], "tickets": [], "day": 1})
    conn = db.connect(storage.FILE)
    check("целостность SQLite подтверждена", conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok")
    conn.close()
print("Итого: верно " + str(passed) + ", ошибок 0")
