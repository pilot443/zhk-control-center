import os
import sqlite3
import datetime

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "данные")
FILE = os.path.join(FOLDER, "кабинет.db")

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
    conn.executescript(TABLES)
    conn.commit()
    return conn


def add_user(conn, login, name, email, salt, pw_hash, role):
    cur = conn.execute("INSERT INTO users (login, name, email, salt, hash, role, created) VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (login, name, email, salt, pw_hash, role, now()))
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
    conn.execute("UPDATE users SET salt = ?, hash = ? WHERE id = ?", (salt, pw_hash, user_id))
    conn.commit()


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
