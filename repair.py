import os
import tempfile

import auth
import db

STAGES = ("до", "после")
PHOTO = (".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp", ".heic")
VIDEO = (".mp4", ".mov", ".avi", ".mkv", ".webm")
MAX_FILE_MB = 50

REPORTS = "SELECT r.*, u.name AS worker, u.login AS login FROM repair_reports r JOIN users u ON u.id = r.worker_id "


def check_files(paths, stage):
    if len(paths) == 0:
        return "Добавьте фото или видео «" + stage + "»."
    for path in paths:
        name = os.path.basename(path)
        if not name.lower().endswith(PHOTO + VIDEO):
            return "Файл «" + name + "» не фото и не видео."
        if not os.path.isfile(path):
            return "Файл «" + name + "» не найден."
        if os.path.getsize(path) > MAX_FILE_MB * 1024 * 1024:
            return "Файл «" + name + "» больше " + str(MAX_FILE_MB) + " МБ."
    return ""


def send_report(conn, worker_id, ticket, comment, before, after):
    if not auth.allowed(conn, worker_id, "ремонт"):
        return "Отчёт отправляет только ремонтник."
    if ticket["status"] != "в работе":
        return "Отчёт принимается только по обращению «в работе»."
    comment = comment.strip()
    if len(comment) < 5 or len(comment) > 1000:
        return "Напишите, что сделано: от 5 до 1000 знаков."
    for paths, stage in ((before, "до"), (after, "после")):
        error = check_files(paths, stage)
        if error:
            return error
    files = []
    try:
        for paths, stage in ((before, "до"), (after, "после")):
            for path in paths:
                with open(path, "rb") as f:
                    files.append((stage, os.path.basename(path), f.read()))
    except OSError:
        return "Не удалось прочитать файл. Проверьте, что он не занят другой программой."
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        if pending_of(conn, ticket["id"]) is not None:
            return "Отчёт по этому обращению уже отправлен и ждёт проверки."
        report_id = conn.execute("INSERT INTO repair_reports (ticket_id, worker_id, comment, created) VALUES (?, ?, ?, ?)",
                                 (ticket["id"], worker_id, comment, db.now())).lastrowid
        for stage, name, content in files:
            conn.execute("INSERT INTO repair_files (report_id, stage, name, data) VALUES (?, ?, ?, ?)",
                         (report_id, stage, name, content))
    return ""


def pending_of(conn, ticket_id):
    return conn.execute(REPORTS + "WHERE r.ticket_id = ? AND r.status = 'отправлен'", (ticket_id,)).fetchone()


def latest_of(conn, ticket_id):
    return conn.execute(REPORTS + "WHERE r.ticket_id = ? ORDER BY r.id DESC LIMIT 1", (ticket_id,)).fetchone()


def pending_ticket_ids(conn):
    rows = conn.execute("SELECT ticket_id FROM repair_reports WHERE status = 'отправлен' ORDER BY id").fetchall()
    return [row["ticket_id"] for row in rows]


def files_of(conn, report_id, stage):
    return conn.execute("SELECT name, data FROM repair_files WHERE report_id = ? AND stage = ? ORDER BY id",
                        (report_id, stage)).fetchall()


def review(conn, actor_id, report_id, accept, reason):
    if not auth.allowed(conn, actor_id, "центр"):
        return "Отчёт принимает диспетчер или администратор."
    reason = reason.strip()
    if not accept and len(reason) < 5:
        return "Напишите мастеру, что доделать."
    status = "принят" if accept else "возвращён"
    with conn:
        changed = conn.execute("UPDATE repair_reports SET status = ?, review = ?, reviewed = ? "
                               "WHERE id = ? AND status = 'отправлен'", (status, reason, db.now(), report_id)).rowcount
    return "" if changed else "Этот отчёт уже проверен."


def drop_reports(conn, ticket_ids):
    with conn:
        for ticket_id in ticket_ids:
            conn.execute("DELETE FROM repair_reports WHERE ticket_id = ?", (ticket_id,))


def drop_all(conn):
    with conn:
        conn.execute("DELETE FROM repair_reports")


def save_to_temp(name, content):
    path = os.path.join(tempfile.mkdtemp(prefix="zhk_"), os.path.basename(name))
    with open(path, "wb") as f:
        f.write(content)
    return path
