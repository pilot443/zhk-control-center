import datetime
import math
import sqlite3

import auth
import db
import data
import sensors

SENSOR_MAX_AGE_HOURS = 24

METER_UNITS = {"Холодная вода": "м³", "Горячая вода": "м³", "Электричество": "кВт·ч", "Газ": "м³"}


def validate_home(home):
    kind = home.get("kind", "")
    address = home.get("address", "").strip()
    apartment = home.get("apartment", "").strip()
    complex_name = home.get("complex", "").strip()
    if kind not in ("Квартира", "Частный дом"):
        return None, "Выберите квартиру или частный дом."
    if len(address) < 5:
        return None, "Укажите город, улицу и номер дома."
    if kind == "Квартира" and not apartment:
        return None, "Укажите номер квартиры."
    if max(len(address), len(apartment), len(complex_name)) > 200:
        return None, "Поля жилья должны быть не длиннее 200 знаков."
    return {"kind": kind, "address": address, "complex": complex_name if kind == "Квартира" else "",
            "apartment": apartment if kind == "Квартира" else "", "object_id": None}, ""


def register(conn, login, name, email, password, password2, home):
    checked, error = validate_home(home)
    if error:
        return None, error
    try:
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            user, error = auth.register(conn, login, name, email, password, password2, auth.RESIDENT, False)
            if error:
                return None, error
            db.add_home(conn, user["id"], checked)
    except sqlite3.IntegrityError:
        return None, "Логин или почта уже заняты. Проверьте данные."
    return user, ""


def add_home(conn, user_id, home):
    checked, error = validate_home(home)
    if error:
        return 0, error
    with conn:
        home_id = db.add_home(conn, user_id, checked)
    return home_id, ""


def save_reading(conn, user_id, home_id, kind, value, day, meter_id=None):
    if db.home_of(conn, user_id, home_id) is None:
        return "Жильё не найдено в вашем аккаунте."
    if kind not in METER_UNITS or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        return "Показание должно быть конечным неотрицательным числом."
    try:
        date = datetime.date.fromisoformat(day)
        day = date.isoformat()
    except (TypeError, ValueError):
        return "Укажите корректную дату."
    if date > datetime.date.today():
        return "Показание не может относиться к будущей дате."
    try:
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            meter = db.meter_of(conn,user_id,home_id,kind,meter_id)
            if meter is None:
                return "Выберите действующий счётчик."
            previous = db.latest_reading(conn, meter["id"])
            if previous is not None and (day <= previous["reading_date"] or value < previous["value"]):
                return "Нужна дата позже предыдущей и показание не меньше предыдущего. При замене счётчика нужна новая история."
            db.add_reading(conn, meter["id"], value, day)
    except sqlite3.IntegrityError:
        return "За эту дату показание уже сохранено."
    return ""


def save_sensor(conn, user_id, home_id, kind, value):
    if db.home_of(conn, user_id, home_id) is None:
        return "Жильё не найдено в вашем аккаунте."
    if kind not in data.NORMS or not isinstance(value, (int, float)) or not math.isfinite(value):
        return "Укажите числовое показание известного датчика."
    if sensors.sensor_status(kind, value) == "неисправен":
        return "Показание выходит за физические границы датчика."
    with conn:
        db.set_home_sensor(conn, user_id, home_id, kind, value)
        if sensors.sensor_status(kind, value) == "авария":
            home = db.home_of(conn,user_id,home_id)
            conn.execute("INSERT OR IGNORE INTO resident_requests "
                         "(user_id,home_id,object_id,category,message,source,created,updated) VALUES (?,?,?,?,?,?,?,?)",
                         (user_id,home_id,home["object_id"],kind,
                          kind + ": аварийное показание " + str(value) + data.UNITS[kind],
                          "датчик",db.now(),db.now()))
    return ""


def report(conn, user_id, home_id):
    home = db.home_of(conn, user_id, home_id)
    if home is None:
        return None
    groups = {}
    readings = []
    for row in db.readings_of(conn, user_id, home_id):
        previous = groups.setdefault(row["meter_id"], [])
        consumption = round(row["value"] - previous[-1]["value"], 6) if previous else None
        days = (datetime.date.fromisoformat(row["reading_date"]) -
                datetime.date.fromisoformat(previous[-1]["date"])).days if previous else None
        item = {"meter_id": row["meter_id"], "name": row["name"], "active": row["active"],
                "kind": row["kind"], "date": row["reading_date"], "value": row["value"],
                "consumption": consumption, "days": days}
        readings.append(item)
        previous.append(item)
    warnings = []
    for rows in groups.values():
        if not rows[-1]["active"]:
            continue
        kind = rows[-1]["kind"]
        if len(rows) < 3:
            continue
        recent = rows[-1]["consumption"] / rows[-1]["days"]
        earlier = rows[-2]["consumption"] / rows[-2]["days"]
        if earlier == 0 and recent > 0:
            warnings.append(kind + ": после периода без расхода появился расход. Проверьте показание и использование ресурса.")
        elif earlier > 0 and recent > 2 * earlier:
            warnings.append(kind + ": среднесуточный расход вырос более чем вдвое. Проверьте ввод и возможную утечку или нагрузку.")
    states = []
    alarm = False
    for row in db.sensors_of_home(conn, user_id, home_id):
        status = sensors.sensor_status(row["kind"], row["value"])
        obj = {"sensors": {row["kind"]: row["value"]}}
        if not sensors.matches_status(obj, row["kind"], status):
            return None
        alarm = alarm or status == "авария"
        try:
            age = datetime.datetime.now() - datetime.datetime.fromisoformat(row["updated"])
            stale = age > datetime.timedelta(hours=SENSOR_MAX_AGE_HOURS) or age.total_seconds() < -300
        except (ValueError,TypeError):
            stale = True
        if stale:
            warnings.append(row["kind"] + ": показание устарело. Измерьте значение заново.")
        states.append({"kind": row["kind"], "value": row["value"], "status": status, "stale": stale, "updated": row["updated"],
                       "service": data.SERVICES[row["kind"]]})
    if alarm:
        status = "авария"
    elif warnings or any(row["status"] != "норма" for row in states):
        status = "внимание"
    elif states:
        status = "норма"
    else:
        status = "нет данных датчиков"
    return {"home": dict(home), "readings": readings, "sensors": states, "warnings": warnings, "status": status}


def ai_facts(view):
    latest = {}
    periods = []
    numbers = {}
    for row in view["readings"]:
        if not row["active"]:
            continue
        numbers.setdefault(row["meter_id"],len(numbers)+1)
        clean = {key:row[key] for key in ("kind","date","value","consumption","days")}
        clean["прибор"] = numbers[row["meter_id"]]
        periods.append(clean)
        latest[row["meter_id"]] = clean
    return {"тип_жилья":view["home"]["kind"],"состояние":view["status"],
            "счётчики":list(latest.values()),"последние_периоды":periods[-12:],
            "датчики":view["sensors"],"замечания":view["warnings"]}


def add_meter(conn,user_id,home_id,kind,name,serial="",replace_id=None):
    if db.home_of(conn,user_id,home_id) is None:
        return 0, "Жильё не найдено в вашем аккаунте."
    if kind not in METER_UNITS or not 1 <= len(name.strip()) <= 100 or len(serial.strip()) > 100:
        return 0, "Выберите ресурс и укажите название до 100 знаков."
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        if replace_id is not None:
            previous = db.meter_of(conn,user_id,home_id,kind,replace_id)
            if previous is None:
                return 0, "Заменяемый счётчик не найден."
            conn.execute("UPDATE meters SET active=0,removed=? WHERE id=?", (db.now()[:10],replace_id))
        cur = conn.execute("INSERT INTO meters (home_id,kind,name,serial,installed) VALUES (?,?,?,?,?)",
                           (home_id,kind,name.strip(),serial.strip(),db.now()[:10]))
        return cur.lastrowid, ""


def local_advice(view):
    lines = list(view["warnings"])
    for item in view["sensors"]:
        if item["status"] == "авария":
            lines.append(item["kind"] + ": аварийное показание. Обратитесь в службу «" + item["service"] + "».")
        elif item["status"] == "внимание":
            lines.append(item["kind"] + ": показание вышло за норму. Проверьте датчик, при повторе обратитесь в службу «" + item["service"] + "».")
        elif item["status"] == "неисправен":
            lines.append(item["kind"] + ": показание невозможно для этого датчика. Проверьте датчик и введите значение заново.")
    if view["status"] == "авария":
        lines.append("Заявка диспетчеру не заменяет обращение в аварийную службу.")
    if not view["sensors"]:
        lines.append("Показаний датчиков нет. Состояние сетей пока неизвестно.")
    if not lines:
        lines.append("В последних введённых показаниях отклонений нет.")
    return lines


def create_request(conn,user_id,home_id,category,message):
    home = db.home_of(conn,user_id,home_id)
    if home is None:
        return "Жильё не найдено в вашем аккаунте."
    message = message.strip()
    if not 5 <= len(message) <= 2000 or category not in data.NORMS:
        return "Выберите категорию и опишите проблему: от 5 до 2000 знаков."
    with conn:
        conn.execute("INSERT INTO resident_requests "
                     "(user_id,home_id,object_id,category,message,created,updated) VALUES (?,?,?,?,?,?,?)",
                     (user_id,home_id,home["object_id"],category,message,db.now(),db.now()))
    return ""


def requests_of(conn,user_id,home_id):
    return conn.execute("SELECT * FROM resident_requests WHERE user_id=? AND home_id=? ORDER BY id DESC",
                        (user_id,home_id)).fetchall()


def staff_requests(conn,actor_id):
    if not auth.allowed(conn,actor_id,"центр"):
        return []
    return conn.execute("SELECT r.*,h.address,h.apartment,h.kind,u.name AS resident,"
                        "COALESCE(o.name,'Не привязано') AS object_name FROM resident_requests r "
                        "JOIN homes h ON h.id=r.home_id JOIN users u ON u.id=r.user_id "
                        "LEFT JOIN center_objects o ON o.id=r.object_id "
                        "ORDER BY CASE r.status WHEN 'новое' THEN 0 WHEN 'в работе' THEN 1 ELSE 2 END,r.id DESC").fetchall()


def respond_request(conn,actor_id,request_id,status,response):
    if not auth.allowed(conn,actor_id,"центр"):
        return "Работа с заявками доступна диспетчеру и администратору."
    if status not in ("новое","в работе","решено") or len(response.strip()) > 2000:
        return "Проверьте статус и длину ответа."
    if status == "решено" and len(response.strip()) < 5:
        return "Опишите результат перед закрытием заявки."
    with conn:
        cur = conn.execute("UPDATE resident_requests SET status=?,response=?,updated=? WHERE id=?",
                           (status,response.strip(),db.now(),request_id))
    return "" if cur.rowcount else "Заявка не найдена."


def link_home(conn,actor_id,home_id,object_id):
    if not auth.allowed(conn,actor_id,"центр"):
        return "Недостаточно прав."
    if object_id is not None and not conn.execute("SELECT 1 FROM center_objects WHERE id=?", (object_id,)).fetchone():
        return "Объект центра не найден."
    with conn:
        conn.execute("UPDATE homes SET object_id=? WHERE id=?", (object_id,home_id))
        conn.execute("UPDATE resident_requests SET object_id=? WHERE home_id=?", (object_id,home_id))
    return ""
