import math
import random
from data import NORMS, UNITS, PHYSICAL, STUCK_COUNT


def sensor_status(kind, value):
    low, high = PHYSICAL[kind]
    if value < low or value > high:
        return "неисправен"
    a, b, c, d = NORMS[kind]
    if is_binary(kind):
        if value == 0:
            return "норма"
        if value == 1:
            return "авария"
        return "неисправен"
    if value <= c or value >= d:
        return "авария"
    elif value < a or value > b:
        return "внимание"
    else:
        return "норма"


def is_stuck(obj, kind):
    if is_binary(kind) or "history" not in obj or kind not in obj["history"]:
        return False
    values = obj["history"][kind]
    if len(values) < STUCK_COUNT:
        return False
    for v in values:
        if v != values[0]:
            return False
    return True


def status_of(obj, kind):
    status = sensor_status(kind, obj["sensors"][kind])
    if status == "норма" and is_stuck(obj, kind):
        return "неисправен"
    return status


def matches_status(obj, kind, status):
    value = obj["sensors"][kind]
    if not isinstance(value, (int, float)) or not math.isfinite(value):
        return False
    low, high = PHYSICAL[kind]
    if not low <= value <= high:
        return status == "неисправен"
    a, b, c, d = NORMS[kind]
    if a == b:
        return status == {0: "норма", 1: "авария"}.get(value, "неисправен")
    if a <= value <= b:
        history = obj.get("history", {}).get(kind, [])
        stuck = len(history) >= STUCK_COUNT and history.count(history[0]) == len(history)
        return status == ("неисправен" if stuck else "норма")
    if c < value < d:
        return status == "внимание"
    return status == "авария"


def remember(obj, kind, value):
    if sensor_status(kind, value) == "неисправен":
        return
    if kind not in obj["history"]:
        obj["history"][kind] = []
    obj["history"][kind].append(value)
    while len(obj["history"][kind]) > STUCK_COUNT:
        del obj["history"][kind][0]


def object_status(obj):
    result = "норма"
    for kind in obj["sensors"]:
        status = status_of(obj, kind)
        if status == "авария":
            return "авария"
        if status == "неисправен":
            result = "неисправен"
        if status == "внимание" and result == "норма":
            result = "внимание"
    return result


def count_statuses(obj):
    normal = 0
    warning = 0
    alarm = 0
    fault = 0
    for kind in obj["sensors"]:
        status = status_of(obj, kind)
        if status == "норма":
            normal += 1
        elif status == "внимание":
            warning += 1
        elif status == "авария":
            alarm += 1
        else:
            fault += 1
    return normal, warning, alarm, fault


def sensor_score(obj):
    normal, warning, alarm, fault = count_statuses(obj)
    total = normal + warning + alarm + fault
    if total == 0:
        return 100
    return (normal * 100 + warning * 50) / total


def is_binary(kind):
    a, b, c, d = NORMS[kind]
    return a == b


def normal_value(kind):
    a, b, c, d = NORMS[kind]
    return (a + b) / 2


def warning_value(kind):
    a, b, c, d = NORMS[kind]
    if is_binary(kind):
        return 0
    if c > 0:
        return (a + c) / 2
    return (b + d) / 2


def alarm_value(kind):
    a, b, c, d = NORMS[kind]
    if is_binary(kind):
        return 1
    if c > 0:
        return c - 2
    return d + 5


def fault_value(kind):
    low, high = PHYSICAL[kind]
    return high + 10


def drift(kind, value):
    if is_binary(kind):
        return value
    a, b, c, d = NORMS[kind]
    step = (b - a) / 20
    return round(value + random.uniform(-step, step), 1)


def random_failure(kind):
    r = random.randint(1, 100)
    if r <= 50:
        return warning_value(kind)
    elif r <= 90:
        return alarm_value(kind)
    return fault_value(kind)


def norm_text(kind):
    a, b, c, d = NORMS[kind]
    if is_binary(kind):
        return "нет"
    return str(a) + "-" + str(b) + UNITS[kind]


def norm_range(kind):
    a, b, c, d = NORMS[kind]
    if is_binary(kind):
        return "нет"
    return str(a) + "-" + str(b)


def value_text(kind, value):
    if is_binary(kind):
        if value == 1:
            return "есть"
        if value == 0:
            return "нет"
        return "сбой"
    return str(round(value, 1)) + UNITS[kind]
