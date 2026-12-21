import os
import sqlite3
import datetime

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "данные")
DEMO = os.environ.get("ZHK_DEMO") == "1"
FILE = os.path.join(FOLDER, "демо.db" if DEMO else "кабинет.db")
SCHEMA_VERSION = 4

METER_READINGS_TABLE = "CREATE TABLE IF NOT EXISTS meter_readings (\n    id INTEGER PRIMARY KEY AUTOINCREMENT,\n    meter_id INTEGER NOT NULL REFERENCES meters(id) ON DELETE CASCADE,\n    value REAL NOT NULL CHECK(value >= 0),\n    reading_date TEXT NOT NULL,\n    UNIQUE(meter_id, reading_date)\n);"

TABLES = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    login TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    salt TEXT NOT NULL,
    hash TEXT NOT NULL,
    role TEXT NOT NULL,
    created TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS criteria (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    hint TEXT NOT NULL,
    weight REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS alternatives (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,
    address TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS scores (
    expert_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    alt_id INTEGER NOT NULL REFERENCES alternatives(id) ON DELETE CASCADE,
    crit_id INTEGER NOT NULL REFERENCES criteria(id) ON DELETE CASCADE,
    value INTEGER NOT NULL,
    demo INTEGER NOT NULL DEFAULT 0,
    updated TEXT NOT NULL,
    PRIMARY KEY (expert_id, alt_id, crit_id)
);
CREATE TABLE IF NOT EXISTS calculations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created TEXT NOT NULL,
    author_id INTEGER NOT NULL,
    experts INTEGER NOT NULL,
    concordance REAL,
    note TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS results (
    calc_id INTEGER NOT NULL REFERENCES calculations(id) ON DELETE CASCADE,
    alt_id INTEGER NOT NULL,
    alt_name TEXT NOT NULL,
    score REAL NOT NULL,
    rank INTEGER NOT NULL,
    place INTEGER NOT NULL,
    level INTEGER NOT NULL,
    recommendation TEXT NOT NULL,
    PRIMARY KEY (calc_id, alt_id)
);
CREATE TABLE IF NOT EXISTS result_parts (
    calc_id INTEGER NOT NULL REFERENCES calculations(id) ON DELETE CASCADE,
    alt_id INTEGER NOT NULL,
    crit_name TEXT NOT NULL,
    average REAL NOT NULL,
    weight REAL NOT NULL,
    spread INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS fired_rules (
    calc_id INTEGER NOT NULL REFERENCES calculations(id) ON DELETE CASCADE,
    alt_id INTEGER NOT NULL,
    code TEXT NOT NULL,
    if_text TEXT NOT NULL,
    then_text TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS homes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK(kind IN ('Квартира', 'Частный дом')),
    complex TEXT NOT NULL,
    address TEXT NOT NULL,
    apartment TEXT NOT NULL,
    created TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS homes_owner ON homes(user_id);
CREATE TABLE IF NOT EXISTS home_sensors (
    home_id INTEGER NOT NULL REFERENCES homes(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    value REAL NOT NULL,
    updated TEXT NOT NULL,
    PRIMARY KEY(home_id, kind)
);

CREATE TABLE IF NOT EXISTS center_state (
    id INTEGER PRIMARY KEY CHECK(id = 1),
    day INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS center_objects (
    id INTEGER PRIMARY KEY,
    position INTEGER NOT NULL,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,
    address TEXT NOT NULL,
    rooms INTEGER NOT NULL,
    state_index REAL
);
CREATE TABLE IF NOT EXISTS center_sensors (
    object_id INTEGER NOT NULL REFERENCES center_objects(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    value REAL NOT NULL,
    PRIMARY KEY(object_id, kind)
);
CREATE TABLE IF NOT EXISTS center_series (
    object_id INTEGER NOT NULL REFERENCES center_objects(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    PRIMARY KEY(object_id, kind)
);
CREATE TABLE IF NOT EXISTS center_history (
    object_id INTEGER NOT NULL,
    kind TEXT NOT NULL,
    position INTEGER NOT NULL,
    value REAL NOT NULL,
    PRIMARY KEY(object_id, kind, position),
    FOREIGN KEY(object_id, kind) REFERENCES center_series(object_id, kind) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS center_ratings (
    object_id INTEGER NOT NULL REFERENCES center_objects(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    value INTEGER NOT NULL,
    PRIMARY KEY(object_id, position)
);
CREATE TABLE IF NOT EXISTS center_tickets (
    id INTEGER PRIMARY KEY,
    position INTEGER NOT NULL,
    object INTEGER NOT NULL REFERENCES center_objects(id) ON DELETE CASCADE,
    source TEXT NOT NULL,
    category TEXT NOT NULL,
    text TEXT NOT NULL,
    scale INTEGER NOT NULL,
    days INTEGER NOT NULL,
    status TEXT NOT NULL,
    danger INTEGER NOT NULL,
    service TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS meters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    home_id INTEGER NOT NULL REFERENCES homes(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    serial TEXT NOT NULL DEFAULT '',
    active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
    installed TEXT NOT NULL,
    removed TEXT
);
CREATE INDEX IF NOT EXISTS meters_home ON meters(home_id);
CREATE TABLE IF NOT EXISTS home_sensor_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    home_id INTEGER NOT NULL REFERENCES homes(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    value REAL NOT NULL,
    updated TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'ручной ввод'
);
CREATE INDEX IF NOT EXISTS sensor_history_home ON home_sensor_history(home_id, updated);
CREATE TABLE IF NOT EXISTS resident_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    home_id INTEGER NOT NULL REFERENCES homes(id) ON DELETE CASCADE,
    object_id INTEGER REFERENCES center_objects(id) ON DELETE SET NULL,
    category TEXT NOT NULL,
    message TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'житель',
    status TEXT NOT NULL DEFAULT 'новое' CHECK(status IN ('новое','в работе','решено')),
    response TEXT NOT NULL DEFAULT '',
    created TEXT NOT NULL,
    updated TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS resident_requests_user ON resident_requests(user_id);
CREATE UNIQUE INDEX IF NOT EXISTS sensor_request_active ON resident_requests(home_id, category)
    WHERE source='датчик' AND status IN ('новое','в работе');
CREATE TABLE IF NOT EXISTS calculation_inputs (
    calc_id INTEGER PRIMARY KEY REFERENCES calculations(id) ON DELETE CASCADE,
    rule_version TEXT NOT NULL,
    snapshot TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS repair_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id INTEGER NOT NULL,
    worker_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    comment TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'отправлен' CHECK(status IN ('отправлен','принят','возвращён')),
    review TEXT NOT NULL DEFAULT '',
    created TEXT NOT NULL,
    reviewed TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS password_resets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    salt TEXT NOT NULL,
    code_hash TEXT NOT NULL,
    expires TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    used INTEGER NOT NULL DEFAULT 0,
    created TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS repair_files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_id INTEGER NOT NULL REFERENCES repair_reports(id) ON DELETE CASCADE,
    stage TEXT NOT NULL CHECK(stage IN ('до','после')),
    name TEXT NOT NULL,
    data BLOB NOT NULL
);

"""


def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def connect(path=None):
    if path is None:
        path = FILE
        if not os.path.exists(FOLDER):
            os.mkdir(FOLDER)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        if conn.execute("PRAGMA user_version").fetchone()[0] < SCHEMA_VERSION:
            conn.executescript("BEGIN IMMEDIATE;\n" + TABLES + METER_READINGS_TABLE)
            migrate(conn)
        return conn
    except BaseException:
        conn.close()
        raise


def add_user(conn, login, name, email, salt, pw_hash, role, commit=True):
    cur = conn.execute("INSERT INTO users (login, name, email, salt, hash, role, created) VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (login, name, email, salt, pw_hash, role, now()))
    if commit:
        conn.commit()
    return cur.lastrowid


def find_user(conn, login):
    return conn.execute("SELECT * FROM users WHERE login = ?", (login,)).fetchone()


def find_email(conn, email):
    return conn.execute("SELECT * FROM users WHERE lower(email) = lower(?)", (email,)).fetchone()


def get_user(conn, user_id):
    return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def list_users(conn):
    return conn.execute("SELECT * FROM users ORDER BY id").fetchall()


def count_users(conn):
    return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]


def count_role(conn, role):
    return conn.execute("SELECT COUNT(*) FROM users WHERE role = ?", (role,)).fetchone()[0]


def set_role(conn, user_id, role):
    conn.execute("UPDATE users SET role = ? WHERE id = ?", (role, user_id))
    conn.commit()


def update_profile(conn, user_id, name, email):
    conn.execute("UPDATE users SET name = ?, email = ? WHERE id = ?", (name, email, user_id))
    conn.commit()


def update_password(conn, user_id, salt, pw_hash):
    conn.execute("UPDATE users SET salt = ?, hash = ?, must_change_password=0 WHERE id = ?", (salt, pw_hash, user_id))
    conn.commit()


def add_reset(conn, user_id, salt, code_hash, expires):
    with conn:
        conn.execute("UPDATE password_resets SET used = 1 WHERE user_id = ? AND used = 0", (user_id,))
        conn.execute("INSERT INTO password_resets (user_id, salt, code_hash, expires, created) VALUES (?, ?, ?, ?, ?)",
                     (user_id, salt, code_hash, expires, now()))


def active_reset(conn, user_id):
    return conn.execute("SELECT * FROM password_resets WHERE user_id = ? AND used = 0 ORDER BY id DESC LIMIT 1",
                        (user_id,)).fetchone()


def last_reset(conn, user_id):
    return conn.execute("SELECT * FROM password_resets WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user_id,)).fetchone()


def count_reset_attempt(conn, reset_id):
    with conn:
        conn.execute("UPDATE password_resets SET attempts = attempts + 1 WHERE id = ?", (reset_id,))


def close_reset(conn, reset_id):
    with conn:
        conn.execute("UPDATE password_resets SET used = 1 WHERE id = ?", (reset_id,))


def list_criteria(conn):
    return conn.execute("SELECT * FROM criteria ORDER BY id").fetchall()


def add_criterion(conn, name, hint, weight):
    conn.execute("INSERT INTO criteria (name, hint, weight) VALUES (?, ?, ?)", (name, hint, weight))
    conn.commit()


def set_weight(conn, crit_id, weight):
    conn.execute("UPDATE criteria SET weight = ? WHERE id = ?", (weight, crit_id))
    conn.commit()


def sync_alternatives(conn, objects):
    ids = []
    for obj in objects:
        ids.append(obj["id"])
        conn.execute("INSERT INTO alternatives (id, name, kind, address) VALUES (?, ?, ?, ?) "
                     "ON CONFLICT(id) DO UPDATE SET name = excluded.name, kind = excluded.kind, address = excluded.address",
                     (obj["id"], obj["name"], obj["kind"], obj["address"]))
    for row in conn.execute("SELECT id FROM alternatives").fetchall():
        if row["id"] not in ids:
            conn.execute("DELETE FROM alternatives WHERE id = ?", (row["id"],))
    conn.commit()


def list_alternatives(conn):
    return conn.execute("SELECT * FROM alternatives ORDER BY id").fetchall()


def drop_alternative(conn, alt_id):
    conn.execute("DELETE FROM alternatives WHERE id = ?", (alt_id,))
    conn.commit()


def save_score(conn, expert_id, alt_id, crit_id, value, demo=0):
    conn.execute("INSERT OR REPLACE INTO scores (expert_id, alt_id, crit_id, value, demo, updated) VALUES (?, ?, ?, ?, ?, ?)",
                 (expert_id, alt_id, crit_id, value, demo, now()))


def delete_score(conn, expert_id, alt_id, crit_id):
    conn.execute("DELETE FROM scores WHERE expert_id = ? AND alt_id = ? AND crit_id = ?", (expert_id, alt_id, crit_id))


def scores_of_expert(conn, expert_id):
    result = {}
    for row in conn.execute("SELECT alt_id, crit_id, value FROM scores WHERE expert_id = ?", (expert_id,)).fetchall():
        result[(row["alt_id"], row["crit_id"])] = row["value"]
    return result


def count_scores(conn, expert_id):
    return conn.execute("SELECT COUNT(*) FROM scores WHERE expert_id = ?", (expert_id,)).fetchone()[0]


def count_demo(conn, expert_id):
    return conn.execute("SELECT COUNT(*) FROM scores WHERE demo = 1 AND expert_id = ?", (expert_id,)).fetchone()[0]


def clear_scores(conn):
    conn.execute("DELETE FROM scores")
    conn.commit()


def add_calculation(conn, author_id, experts, concordance, note):
    cur = conn.execute("INSERT INTO calculations (created, author_id, experts, concordance, note) VALUES (?, ?, ?, ?, ?)",
                       (now(), author_id, experts, concordance, note))
    return cur.lastrowid


def add_result(conn, calc_id, alt_id, alt_name, score, rank, place, level, recommendation):
    conn.execute("INSERT INTO results (calc_id, alt_id, alt_name, score, rank, place, level, recommendation) "
                 "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (calc_id, alt_id, alt_name, score, rank, place, level, recommendation))


def add_part(conn, calc_id, alt_id, crit_name, average, weight, spread):
    conn.execute("INSERT INTO result_parts (calc_id, alt_id, crit_name, average, weight, spread) VALUES (?, ?, ?, ?, ?, ?)",
                 (calc_id, alt_id, crit_name, average, weight, spread))


def add_fired(conn, calc_id, alt_id, code, if_text, then_text):
    conn.execute("INSERT INTO fired_rules (calc_id, alt_id, code, if_text, then_text) VALUES (?, ?, ?, ?, ?)",
                 (calc_id, alt_id, code, if_text, then_text))


def list_calculations(conn):
    return conn.execute("SELECT c.*, COALESCE(u.name, '') AS author FROM calculations c "
                        "LEFT JOIN users u ON u.id = c.author_id ORDER BY c.id DESC").fetchall()


def get_calculation(conn, calc_id):
    return conn.execute("SELECT c.*, COALESCE(u.name, '') AS author FROM calculations c "
                        "LEFT JOIN users u ON u.id = c.author_id WHERE c.id = ?", (calc_id,)).fetchone()


def last_calculation_id(conn):
    row = conn.execute("SELECT MAX(id) FROM calculations").fetchone()
    if row[0] is None:
        return 0
    return row[0]


def results_of(conn, calc_id):
    return conn.execute("SELECT * FROM results WHERE calc_id = ? ORDER BY place", (calc_id,)).fetchall()


def parts_of(conn, calc_id, alt_id):
    return conn.execute("SELECT * FROM result_parts WHERE calc_id = ? AND alt_id = ?", (calc_id, alt_id)).fetchall()


def fired_of(conn, calc_id, alt_id):
    return conn.execute("SELECT * FROM fired_rules WHERE calc_id = ? AND alt_id = ? ORDER BY rowid", (calc_id, alt_id)).fetchall()


def homes_of(conn, user_id):
    return conn.execute("SELECT * FROM homes WHERE user_id = ? ORDER BY id", (user_id,)).fetchall()


def home_of(conn, user_id, home_id):
    return conn.execute("SELECT * FROM homes WHERE user_id = ? AND id = ?", (user_id, home_id)).fetchone()


def add_home(conn, user_id, home):
    home_id = conn.execute("INSERT INTO homes (user_id, kind, complex, address, apartment, created, object_id) "
                           "VALUES (?, ?, ?, ?, ?, ?, ?)", (user_id, home["kind"], home["complex"], home["address"],
                                                           home["apartment"], now(), home.get("object_id"))).lastrowid
    for kind in ("Холодная вода", "Горячая вода", "Электричество", "Газ"):
        conn.execute("INSERT INTO meters (home_id, kind, name, installed) VALUES (?, ?, ?, ?)",
                     (home_id, kind, kind, now()[:10]))
    return home_id


def meters_of(conn, user_id, home_id):
    return conn.execute("SELECT m.* FROM meters m JOIN homes h ON h.id=m.home_id "
                        "WHERE h.user_id=? AND h.id=? ORDER BY m.active DESC,m.id", (user_id,home_id)).fetchall()


def meter_of(conn, user_id, home_id, kind, meter_id=None):
    return conn.execute("SELECT m.* FROM meters m JOIN homes h ON h.id=m.home_id "
                        "WHERE h.user_id=? AND h.id=? AND m.kind=? AND m.active=1 "
                        "AND (? IS NULL OR m.id=?) ORDER BY m.id DESC LIMIT 1",
                        (user_id,home_id,kind,meter_id,meter_id)).fetchone()


def readings_of(conn, user_id, home_id):
    return conn.execute("SELECT r.*,m.kind,m.name,m.active,m.home_id FROM meter_readings r "
                        "JOIN meters m ON m.id=r.meter_id JOIN homes h ON h.id=m.home_id "
                        "WHERE h.user_id=? AND h.id=? ORDER BY r.reading_date,r.id", (user_id,home_id)).fetchall()


def sensors_of_home(conn, user_id, home_id):
    return conn.execute("SELECT s.* FROM home_sensors s JOIN homes h ON h.id=s.home_id "
                        "WHERE h.user_id=? AND h.id=? ORDER BY s.kind", (user_id,home_id)).fetchall()


def sensor_history(conn, user_id, home_id):
    return conn.execute("SELECT s.* FROM home_sensor_history s JOIN homes h ON h.id=s.home_id "
                        "WHERE h.user_id=? AND h.id=? ORDER BY s.id DESC LIMIT 200", (user_id,home_id)).fetchall()


def add_reading(conn, meter_id, value, reading_date):
    conn.execute("INSERT INTO meter_readings (meter_id,value,reading_date) VALUES (?,?,?)",
                 (meter_id,value,reading_date))


def set_home_sensor(conn, user_id, home_id, kind, value):
    stamp = now()
    conn.execute("INSERT INTO home_sensors (home_id,kind,value,updated) "
                 "SELECT id,?,?,? FROM homes WHERE user_id=? AND id=? "
                 "ON CONFLICT(home_id,kind) DO UPDATE SET value=excluded.value,updated=excluded.updated",
                 (kind,value,stamp,user_id,home_id))
    conn.execute("INSERT INTO home_sensor_history (home_id,kind,value,updated) "
                 "SELECT id,?,?,? FROM homes WHERE user_id=? AND id=?", (kind,value,stamp,user_id,home_id))


def latest_reading(conn, meter_id):
    return conn.execute("SELECT * FROM meter_readings WHERE meter_id=? ORDER BY reading_date DESC LIMIT 1",
                        (meter_id,)).fetchone()


def save_center(conn, objects, tickets, day):
    with conn:
        ids = {obj["id"] for obj in objects}
        for row in conn.execute("SELECT id FROM center_objects").fetchall():
            if row["id"] not in ids:
                conn.execute("DELETE FROM center_objects WHERE id=?", (row["id"],))
        for table in ("center_sensors","center_series","center_history","center_ratings","center_tickets"):
            conn.execute("DELETE FROM " + table)
        conn.executemany("INSERT INTO center_objects VALUES (?, ?, ?, ?, ?, ?, ?) "
                         "ON CONFLICT(id) DO UPDATE SET position=excluded.position,name=excluded.name,"
                         "kind=excluded.kind,address=excluded.address,rooms=excluded.rooms,state_index=excluded.state_index",
                         [(obj["id"], position, obj["name"], obj["kind"], obj["address"], obj["rooms"], obj.get("index"))
                          for position, obj in enumerate(objects)])
        conn.executemany("INSERT INTO center_sensors VALUES (?, ?, ?)",
                         [(obj["id"], kind, value) for obj in objects for kind, value in obj["sensors"].items()])
        conn.executemany("INSERT INTO center_series VALUES (?, ?)",
                         [(obj["id"], kind) for obj in objects for kind in obj.get("history", {})])
        conn.executemany("INSERT INTO center_history VALUES (?, ?, ?, ?)",
                         [(obj["id"], kind, position, value) for obj in objects
                          for kind, values in obj.get("history", {}).items() for position, value in enumerate(values)])
        conn.executemany("INSERT INTO center_ratings VALUES (?, ?, ?)",
                         [(obj["id"], position, value) for obj in objects for position, value in enumerate(obj["ratings"])])
        conn.executemany("INSERT INTO center_tickets VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                         [(t["id"], position, t["object"], t["source"], t["category"], t["text"], t["scale"],
                           t["days"], t["status"], t["danger"], t["service"]) for position, t in enumerate(tickets)])
        conn.execute("INSERT INTO center_state VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET day = excluded.day", (day,))


def load_center(conn):
    state = conn.execute("SELECT day FROM center_state WHERE id = 1").fetchone()
    if state is None:
        return None
    objects = {}
    for row in conn.execute("SELECT * FROM center_objects ORDER BY position"):
        obj = {"id": row["id"], "name": row["name"], "kind": row["kind"], "address": row["address"],
               "rooms": row["rooms"], "sensors": {}, "history": {}, "ratings": []}
        if row["state_index"] is not None:
            obj["index"] = row["state_index"]
        objects[obj["id"]] = obj
    for row in conn.execute("SELECT * FROM center_sensors ORDER BY rowid"):
        objects[row["object_id"]]["sensors"][row["kind"]] = row["value"]
    for row in conn.execute("SELECT * FROM center_series"):
        objects[row["object_id"]]["history"][row["kind"]] = []
    for row in conn.execute("SELECT * FROM center_history ORDER BY object_id, kind, position"):
        objects[row["object_id"]]["history"][row["kind"]].append(row["value"])
    for row in conn.execute("SELECT * FROM center_ratings ORDER BY object_id, position"):
        objects[row["object_id"]]["ratings"].append(row["value"])
    tickets = []
    for row in conn.execute("SELECT * FROM center_tickets ORDER BY position"):
        ticket = dict(row)
        del ticket["position"]
        tickets.append(ticket)
    return {"day": state["day"], "objects": list(objects.values()), "tickets": tickets}


def erase_center(conn):
    with conn:
        conn.execute("DELETE FROM center_objects")
        conn.execute("DELETE FROM center_tickets")
        conn.execute("DELETE FROM center_state")


def migrate(conn):
    with conn:
        user_columns = {row["name"] for row in conn.execute("PRAGMA table_info(users)")}
        if "must_change_password" not in user_columns:
            conn.execute("ALTER TABLE users ADD COLUMN must_change_password INTEGER NOT NULL DEFAULT 0")
        calc_columns = {row["name"] for row in conn.execute("PRAGMA table_info(calculations)")}
        if "verification_version" not in calc_columns:
            conn.execute("ALTER TABLE calculations ADD COLUMN verification_version TEXT NOT NULL DEFAULT ''")
        home_columns = {row["name"] for row in conn.execute("PRAGMA table_info(homes)")}
        if "object_id" not in home_columns:
            conn.execute("ALTER TABLE homes ADD COLUMN object_id INTEGER REFERENCES center_objects(id) ON DELETE SET NULL")
        for home in conn.execute("SELECT id FROM homes").fetchall():
            for kind in ("Холодная вода", "Горячая вода", "Электричество", "Газ"):
                conn.execute("INSERT INTO meters (home_id, kind, name, installed) "
                             "SELECT ?, ?, ?, ? WHERE NOT EXISTS "
                             "(SELECT 1 FROM meters WHERE home_id=? AND kind=?)",
                             (home["id"], kind, kind, now()[:10], home["id"], kind))
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(meter_readings)")}
        if "meter_id" not in columns:
            conn.execute("ALTER TABLE meter_readings RENAME TO meter_readings_legacy")
            conn.execute(METER_READINGS_TABLE)
            conn.execute("INSERT INTO meter_readings (id,meter_id,value,reading_date) "
                         "SELECT r.id,(SELECT MIN(m.id) FROM meters m WHERE m.home_id=r.home_id AND m.kind=r.kind),"
                         "r.value,r.reading_date FROM meter_readings_legacy r")
            conn.execute("DROP TABLE meter_readings_legacy")
        conn.execute("INSERT INTO home_sensor_history (home_id,kind,value,updated) "
                     "SELECT s.home_id,s.kind,s.value,s.updated FROM home_sensors s "
                     "WHERE NOT EXISTS (SELECT 1 FROM home_sensor_history h WHERE h.home_id=s.home_id AND h.kind=s.kind)")
        duplicates = conn.execute("SELECT lower(email) FROM users GROUP BY lower(email) HAVING count(*) > 1").fetchone()
        if duplicates is None:
            conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_email_unique ON users(lower(email))")
        conn.execute("PRAGMA user_version = " + str(SCHEMA_VERSION))
