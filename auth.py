import os
import hashlib
import hmac
import secrets
import sqlite3
import datetime
import db

ROLES = ["администратор", "диспетчер", "эксперт", "житель", "ремонтник"]
ADMIN = "администратор"
DISPATCHER = "диспетчер"
EXPERT = "эксперт"
RESIDENT = "житель"
REPAIR = "ремонтник"

RIGHTS = {
    "оценивать": [EXPERT],
    "считать": [DISPATCHER, ADMIN],
    "история": [DISPATCHER, ADMIN],
    "веса": [ADMIN],
    "пользователи": [ADMIN],
    "центр": [ADMIN, DISPATCHER],
    "ремонт": [REPAIR],
}

PAGES = {
    RESIDENT: ["жильё", "кабинет"],
    ADMIN: ["кабинет", "оценки", "критерии", "результаты", "прогноз", "история", "пользователи"],
    DISPATCHER: ["кабинет", "оценки", "критерии", "результаты", "прогноз", "история"],
    EXPERT: ["кабинет", "оценки", "критерии", "результаты", "прогноз"],
    REPAIR: ["работы", "кабинет"],
}

ROLE_TEXT = {
    RESIDENT: "Ведёт свои квартиры и частные дома, сохраняет показания и получает разбор состояния жилья.",
    ADMIN: "Управляет пользователями и ролями, меняет веса критериев, запускает расчёт, видит историю.",
    DISPATCHER: "Принимает решение: запускает расчёт, смотрит рекомендации и историю. Оценки не ставит.",
    EXPERT: "Ставит оценки объектам по критериям и смотрит результаты. Расчёт не запускает.",
    REPAIR: "Видит обращения в работе, присылает фото или видео до и после ремонта.",
}

DEMO_ACCOUNTS = [
    ("admin", "Администратор", "admin@zhk.local", "admin123", ADMIN),
    ("dispatcher", "Диспетчер", "dispatcher@zhk.local", "disp123", DISPATCHER),
    ("expert1", "Эксперт 1", "expert1@zhk.local", "expert1", EXPERT),
    ("expert2", "Эксперт 2", "expert2@zhk.local", "expert2", EXPERT),
    ("expert3", "Эксперт 3", "expert3@zhk.local", "expert3", EXPERT),
    ("master", "Мастер", "master@zhk.local", "master123", REPAIR),
]

ITERATIONS = 120000
RESET_MINUTES = 15
RESET_ATTEMPTS = 5
RESET_PAUSE = 60


def can(role, action):
    return role in RIGHTS[action]


def allowed(conn, actor, action):
    actor_id = actor["id"] if hasattr(actor, "keys") else actor
    current = db.get_user(conn, actor_id)
    return current is not None and not current["must_change_password"] and can(current["role"], action)


def bootstrap_admin(conn, login, name, email, password, password2):
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        if db.count_users(conn):
            return None, "Владелец уже создан. Зарегистрируйтесь как житель."
        return register(conn, login, name, email, password, password2, ADMIN, False)


def new_salt():
    return os.urandom(16).hex()


def hash_password(password, salt):
    raw = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), ITERATIONS)
    return raw.hex()


def password_matches(password, row):
    return hmac.compare_digest(hash_password(password, row["salt"]), row["hash"])


def check_login_text(login):
    if len(login) < 3 or len(login) > 20:
        return "Логин от 3 до 20 знаков."
    if not login.isascii() or not login.replace("_", "").isalnum():
        return "В логине только латинские буквы, цифры и знак подчёркивания."
    return ""


def check_name_text(name):
    if len(name) < 2:
        return "Имя не короче двух знаков."
    for ch in name:
        if ch.isdigit():
            return "В имени не должно быть цифр."
    return ""


def check_email_text(email):
    if " " in email or email.count("@") != 1:
        return "Почта должна быть вида имя@сайт.ру."
    name, site = email.split("@")
    if name == "" or "." not in site or site.startswith(".") or site.endswith("."):
        return "Почта должна быть вида имя@сайт.ру."
    return ""


def check_password_text(password):
    if len(password) < 8:
        return "Пароль не короче 8 знаков."
    has_digit = False
    has_letter = False
    for ch in password:
        if ch.isdigit():
            has_digit = True
        if ch.isalpha():
            has_letter = True
    if not has_digit or not has_letter:
        return "В пароле нужны и буквы, и цифры."
    return ""


def register(conn, login, name, email, password, password2, role=EXPERT, commit=True):
    login = login.strip().lower()
    name = name.strip()
    email = email.strip()
    if login == "" or name == "" or email == "" or password == "":
        return None, "Заполните все поля."
    problem = check_login_text(login)
    if problem != "":
        return None, problem
    problem = check_name_text(name)
    if problem != "":
        return None, problem
    problem = check_email_text(email)
    if problem != "":
        return None, problem
    problem = check_password_text(password)
    if problem != "":
        return None, problem
    if password != password2:
        return None, "Пароли не совпадают."
    if db.find_user(conn, login) is not None:
        return None, "Такой логин уже занят."
    if db.find_email(conn, email) is not None:
        return None, "Эта почта уже зарегистрирована."
    salt = new_salt()
    try:
        user_id = db.add_user(conn, login, name, email, salt, hash_password(password, salt), role, commit)
    except sqlite3.IntegrityError:
        if commit:
            conn.rollback()
        return None, "Логин или почта уже заняты."
    return db.get_user(conn, user_id), ""


def login_user(conn, login, password):
    login = login.strip().lower()
    if login == "" or password == "":
        return None, "Введите логин и пароль."
    row = db.find_user(conn, login)
    if row is None:
        return None, "Неверный логин или пароль."
    if not password_matches(password, row):
        return None, "Неверный логин или пароль."
    return row, ""


def change_password(conn, user_id, old, new, new2):
    row = db.get_user(conn, user_id)
    if not password_matches(old, row):
        return "Старый пароль неверный."
    problem = check_password_text(new)
    if problem != "":
        return problem
    if new != new2:
        return "Новые пароли не совпадают."
    salt = new_salt()
    db.update_password(conn, user_id, salt, hash_password(new, salt))
    return ""


def start_reset(conn, email):
    email = email.strip()
    if email == "":
        return None, "", "Введите почту."
    problem = check_email_text(email)
    if problem != "":
        return None, "", problem
    row = db.find_email(conn, email)
    if row is None:
        return None, "", ""
    last = db.last_reset(conn, row["id"])
    if last is not None and RESET_PAUSE > 0:
        asked = datetime.datetime.strptime(last["created"], "%Y-%m-%d %H:%M:%S")
        if (datetime.datetime.now() - asked).total_seconds() < RESET_PAUSE:
            return None, "", ""
    code = "%06d" % secrets.randbelow(1000000)
    salt = new_salt()
    expires = (datetime.datetime.now() + datetime.timedelta(minutes=RESET_MINUTES)).strftime("%Y-%m-%d %H:%M:%S")
    db.add_reset(conn, row["id"], salt, hash_password(code, salt), expires)
    return row, code, ""


def finish_reset(conn, email, code, new, new2):
    wrong = "Код неверный или устарел. Запросите новый."
    code = code.strip()
    if code == "":
        return "Введите код из письма."
    row = db.find_email(conn, email.strip())
    if row is None:
        return wrong
    reset = db.active_reset(conn, row["id"])
    if reset is None or reset["expires"] < db.now():
        return wrong
    if reset["attempts"] >= RESET_ATTEMPTS:
        db.close_reset(conn, reset["id"])
        return "Слишком много неверных попыток. Запросите новый код."
    if not hmac.compare_digest(hash_password(code, reset["salt"]), reset["code_hash"]):
        db.count_reset_attempt(conn, reset["id"])
        return wrong
    problem = check_password_text(new)
    if problem != "":
        return problem
    if new != new2:
        return "Новые пароли не совпадают."
    salt = new_salt()
    db.update_password(conn, row["id"], salt, hash_password(new, salt))
    db.close_reset(conn, reset["id"])
    return ""


def save_profile(conn, user_id, name, email):
    name = name.strip()
    email = email.strip()
    if name != db.get_user(conn, user_id)["name"]:
        problem = check_name_text(name)
        if problem != "":
            return problem
    problem = check_email_text(email)
    if problem != "":
        return problem
    other = db.find_email(conn, email)
    if other is not None and other["id"] != user_id:
        return "Эта почта уже занята другим пользователем."
    try:
        db.update_profile(conn, user_id, name, email)
    except sqlite3.IntegrityError:
        conn.rollback()
        return "Эта почта уже занята другим пользователем."
    return ""


def change_role(conn, admin, user_id, role):
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        if not allowed(conn, admin, "пользователи"):
            return "Менять роли может только администратор."
        if role not in ROLES:
            return "Такой роли нет."
        target = db.get_user(conn,user_id)
        if target is None:
            return "Пользователь не найден."
        if target["role"] == ADMIN and role != ADMIN and db.count_role(conn,ADMIN) <= 1:
            return "Нельзя убрать последнего администратора."
        conn.execute("UPDATE users SET role=? WHERE id=?", (role,user_id))
    return ""


def seed_users(conn):
    for login, name, email, password, role in DEMO_ACCOUNTS:
        if db.find_user(conn, login) is not None or db.find_email(conn, email) is not None:
            continue
        salt = new_salt()
        db.add_user(conn, login, name, email, salt, hash_password(password, salt), role)


def require_demo_password_change(conn):
    with conn:
        for login, name, email, password, role in DEMO_ACCOUNTS:
            user = db.find_user(conn,login)
            if user is not None and password_matches(password, user):
                conn.execute("UPDATE users SET must_change_password=1 WHERE id=?", (user["id"],))
