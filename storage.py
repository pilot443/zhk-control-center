import json
import os
from contextlib import closing

import db

FOLDER = db.FOLDER
FILE = db.FILE


def save(objects, tickets, day):
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    with closing(db.connect(FILE)) as conn:
        db.save_center(conn, objects, tickets, day)


def load():
    legacy = os.path.join(FOLDER, "состояние.json")
    migrate = not db.DEMO and FILE == db.FILE and os.path.exists(legacy) and not os.path.exists(legacy + ".migrated")
    if not os.path.exists(FILE) and not migrate:
        return None
    with closing(db.connect(FILE)) as conn:
        conn.execute("BEGIN")
        state = db.load_center(conn)
        if state is None and migrate:
            with open(legacy, encoding="utf-8") as source:
                state = json.load(source)
            db.save_center(conn, state["objects"], state["tickets"], state["day"])
            os.replace(legacy, legacy + ".migrated")
        return state


def erase():
    if os.path.exists(FILE):
        with closing(db.connect(FILE)) as conn:
            db.erase_center(conn)
