import sensors
import people
import checks
from data import DANGER, SERVICES, TECHNICIAN, STUCK_COUNT, SCALE_VALUES, PRIORITY_WEIGHTS, INDEX_WEIGHTS, NORMS, OPEN


def priority(ticket):
    w1, w2, w3 = PRIORITY_WEIGHTS
    days = ticket["days"]
    if days > 5:
        days = 5
    return round(w1 * ticket["danger"] + w2 * ticket["scale"] + w3 * days, 2)


def center_queue(tickets):
    active = people.tickets_with_status(tickets, {"в центре", "в работе", "на проверке"})
    return sorted(active, key=priority, reverse=True)


def index_parts(obj, tickets):
    d = sensors.sensor_score(obj)
    if len(obj["ratings"]) == 0:
        r = 100
    else:
        r = people.average_rating(obj) / 5 * 100
    t = 100 - 20 * people.open_count(tickets, obj["id"])
    if t < 0:
        t = 0
    return d, r, t


def object_index(obj, tickets):
    w1, w2, w3 = INDEX_WEIGHTS
    d, r, t = index_parts(obj, tickets)
    return round(w1 * d + w2 * r + w3 * t, 1)


def index_level(obj, tickets):
    if sensors.object_status(obj) == "авария":
        return "критично"
    value = object_index(obj, tickets)
    if value >= 80:
        return "в порядке"
    elif value >= 60:
        return "есть замечания"
    elif value >= 40:
        return "плохо"
    else:
        return "критично"


def verified_state(obj, tickets):
    order = {"норма": 0, "внимание": 1, "неисправен": 2, "авария": 3}
    statuses = {}
    for kind, value in obj["sensors"].items():
        if kind not in NORMS or not isinstance(value, (int, float)):
            return None
        status = sensors.status_of(obj, kind)
        if not sensors.matches_status(obj, kind, status):
            return None
        statuses[kind] = status
    status = sensors.object_status(obj)
    if status != max(statuses.values(), key=order.get, default="норма"):
        return None
    ratings = obj["ratings"]
    if not all(isinstance(rating, (int, float)) and 1 <= rating <= 5 for rating in ratings):
        return None
    parts = index_parts(obj, tickets)
    points = {"норма": 100, "внимание": 50, "неисправен": 0, "авария": 0}
    sensor_part = sum(points[item] for item in statuses.values()) / len(statuses) if statuses else 100
    resident_part = sum(ratings) / len(ratings) / 5 * 100 if ratings else 100
    open_tickets = sum(ticket["object"] == obj["id"] and ticket["status"] in OPEN for ticket in tickets)
    ticket_part = max(0, 100 - 20 * open_tickets)
    value = object_index(obj, tickets)
    level = index_level(obj, tickets)
    w1, w2, w3 = INDEX_WEIGHTS
    if parts != (sensor_part, resident_part, ticket_part):
        return None
    if value != round(w1 * sensor_part + w2 * resident_part + w3 * ticket_part, 1):
        return None
    ranges = {"в порядке": (80, 101), "есть замечания": (60, 80), "плохо": (40, 60), "критично": (0, 40)}
    if level not in ranges:
        return None
    low, high = ranges[level]
    if status == "авария":
        if level != "критично":
            return None
    elif not low <= value < high:
        return None
    return {"statuses": statuses, "status": status, "index": value, "level": level, "parts": parts, "open": open_tickets}


def rating_key(obj):
    if sensors.object_status(obj) == "авария":
        return (0, obj["index"])
    return (1, obj["index"])


def rating(objects, tickets):
    for obj in objects:
        obj["index"] = object_index(obj, tickets)
    return sorted(objects, key=rating_key, reverse=True)


def advice_facts(obj, ticket):
    scales = {1: "квартира", 3: "подъезд", 5: "весь дом"}
    facts = {"тип_объекта": obj["kind"] if obj else "неизвестно", "категория": ticket["category"], "источник": ticket["source"],
             "статус": ticket["status"], "опасность_от_1_до_5": ticket["danger"],
             "масштаб": scales.get(ticket["scale"], str(ticket["scale"])), "дней_ждёт": ticket["days"],
             "служба": ticket["service"] or "не назначена", "описание": ticket["text"]}
    kind = ticket["category"]
    if obj is not None and kind in obj["sensors"]:
        facts["показание_датчика"] = sensors.value_text(kind, obj["sensors"][kind])
        facts["норма"] = sensors.norm_text(kind)
        facts["состояние_датчика"] = sensors.status_of(obj, kind)
        facts["последние_показания"] = obj.get("history", {}).get(kind, [])[-STUCK_COUNT:]
    return facts


def check_sensor(obj, tickets, kind):
    status = sensors.status_of(obj, kind)
    if status != "авария" and status != "неисправен":
        return None
    value = obj["sensors"][kind]
    if status == "авария":
        text = "датчик: " + sensors.value_text(kind, value) + ", норма " + sensors.norm_text(kind)
        danger = DANGER[kind]
        service = SERVICES[kind]
    else:
        if sensors.is_stuck(obj, kind):
            text = "датчик завис: " + str(STUCK_COUNT) + " одинаковых показаний подряд"
        else:
            text = "датчик неисправен: показание " + sensors.value_text(kind, value) + " невозможно"
        danger = 1
        service = TECHNICIAN
    ticket = people.find_open(tickets, obj["id"], kind, "датчик")
    if ticket is not None:
        ticket["text"] = text
        ticket["danger"] = danger
        ticket["service"] = service
        return None
    return people.new_ticket(tickets, obj["id"], "датчик", kind, text, 5, "в центре", danger, service)


def handle_sensor(parts, objects, tickets):
    if len(parts) != 4 or not checks.is_int(parts[1]) or not checks.is_number(parts[3]):
        return "ошибка: неправильное сообщение датчика"
    obj = people.find_by_id(objects, int(parts[1]))
    kind = parts[2]
    if obj is None or kind not in NORMS:
        return "ошибка: нет такого объекта или датчика"
    value = checks.to_number(parts[3])
    obj["sensors"][kind] = value
    sensors.remember(obj, kind, value)
    status = sensors.status_of(obj, kind)
    if not sensors.matches_status(obj, kind, status):
        return "ошибка: состояние датчика не прошло проверку"
    line = obj["name"] + ", " + kind + ": " + sensors.value_text(kind, value) + " (" + status + ")"
    ticket = check_sensor(obj, tickets, kind)
    if ticket is not None:
        line = line + ", создано обращение №" + str(ticket["id"]) + ", служба: " + ticket["service"]
    return line


def handle_rating(parts, objects, tickets):
    if len(parts) != 6 or not checks.is_int(parts[1]) or not checks.is_int(parts[2]) or not checks.is_int(parts[4]):
        return "ошибка: неправильное сообщение жителя"
    obj = people.find_by_id(objects, int(parts[1]))
    value = int(parts[2])
    category = parts[3]
    if obj is None or value < 1 or value > 5 or category not in DANGER:
        return "ошибка: нет такого объекта, оценки или категории"
    if int(parts[4]) not in SCALE_VALUES:
        return "ошибка: масштаб должен быть 1, 3 или 5"
    if value <= 2 and parts[5].strip() == "":
        return "ошибка: при оценке 1 или 2 нужен комментарий"
    ticket = people.add_rating(obj, tickets, value, category, int(parts[4]), parts[5].strip())
    line = obj["name"] + ": житель поставил " + str(value)
    if ticket is not None:
        line = line + ", обращение №" + str(ticket["id"]) + " ушло в поддержку"
    elif value <= 2:
        line = line + ", такая проблема уже открыта, новое обращение не нужно"
    return line


def handle_event(text, objects, tickets):
    parts = text.strip().split(";")
    if parts[0] == "датчик":
        return handle_sensor(parts, objects, tickets)
    elif parts[0] == "оценка":
        return handle_rating(parts, objects, tickets)
    else:
        return "ошибка: непонятное сообщение"


def object_line(obj):
    return "объект;" + str(obj["id"]) + ";" + obj["name"] + ";" + obj["kind"]


def sync_lines(objects, day):
    lines = ["сброс"]
    for obj in objects:
        lines.append(object_line(obj))
        for kind in obj["sensors"]:
            lines.append("значение;" + str(obj["id"]) + ";" + kind + ";" + str(obj["sensors"][kind]))
    lines.append("день;" + str(day))
    return lines


def take(ticket):
    ticket["status"] = "в работе"


def wait_review(ticket):
    ticket["status"] = "на проверке"


def send_back(ticket):
    ticket["status"] = "в работе"


def solve(ticket, objects):
    ticket["status"] = "решено"
    if ticket["source"] == "датчик":
        obj = people.find_by_id(objects, ticket["object"])
        if obj is not None:
            kind = ticket["category"]
            obj["sensors"][kind] = sensors.normal_value(kind)
            obj["history"][kind] = []


def new_day(objects, tickets):
    for obj in objects:
        obj["ratings"] = []
    for t in tickets:
        if t["status"] in OPEN:
            t["days"] += 1


def calculate_statistics(objects, tickets):
    stats = {"objects": len(objects), "sensors": 0, "normal": 0, "warning": 0, "alarm": 0, "fault": 0,
             "index_sum": 0, "best": None, "worst": None, "ratings": 0, "rating_sum": 0,
             "mood_bad": 0, "new": 0, "center": 0, "work": 0, "solved": 0, "closed": 0,
             "priority_sum": 0}
    for obj in objects:
        n, w, a, f = sensors.count_statuses(obj)
        stats["sensors"] += n + w + a + f
        stats["normal"] += n
        stats["warning"] += w
        stats["alarm"] += a
        stats["fault"] += f
        obj["index"] = object_index(obj, tickets)
        stats["index_sum"] += obj["index"]
        if stats["best"] is None or obj["index"] > stats["best"]["index"]:
            stats["best"] = obj
        if stats["worst"] is None or obj["index"] < stats["worst"]["index"]:
            stats["worst"] = obj
        stats["ratings"] += len(obj["ratings"])
        stats["rating_sum"] += sum(obj["ratings"])
        if people.mood_level(obj) in {"ниже нормы", "плохо"}:
            stats["mood_bad"] += 1
    for t in tickets:
        if t["status"] == "новое":
            stats["new"] += 1
        elif t["status"] == "в центре":
            stats["center"] += 1
        elif t["status"] in {"в работе", "на проверке"}:
            stats["work"] += 1
        elif t["status"] == "решено":
            stats["solved"] += 1
        else:
            stats["closed"] += 1
        if t["status"] in {"в центре", "в работе", "на проверке"}:
            stats["priority_sum"] += priority(t)
    if len(objects) > 0:
        stats["index_avg"] = stats["index_sum"] / len(objects)
    else:
        stats["index_avg"] = 0
    if stats["ratings"] > 0:
        stats["rating_avg"] = stats["rating_sum"] / stats["ratings"]
    else:
        stats["rating_avg"] = 0
    queue_size = stats["center"] + stats["work"]
    if queue_size > 0:
        stats["priority_avg"] = stats["priority_sum"] / queue_size
    else:
        stats["priority_avg"] = 0
    return stats
