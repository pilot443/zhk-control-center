VERSION = "1"

import ai

LEVELS = {4: "Срочно", 3: "На этой неделе", 2: "В плане месяца", 1: "По плану"}

SCORE_PLAN = 5
SCORE_WEEK = 6
URGENCY_HIGH = 7
SCORE_LOW = 4
SPREAD_MAX = 3
TICKETS_MANY = 2
REPAIR_EASY = 8
INDEX_BAD = 60


def rule_alarm(f):
    if f["alarm"]:
        return "срочно вызвать службу по аварийному датчику, оценка экспертов здесь не главная"
    return ""


def rule_week(f):
    if f["score"] >= SCORE_WEEK and f["urgency"] >= URGENCY_HIGH:
        return "включить объект в план работ этой недели"
    return ""


def rule_month(f):
    if f["score"] >= SCORE_PLAN:
        return "включить объект в план работ на месяц"
    return ""


def rule_low(f):
    if f["score"] < SCORE_LOW and f["tickets"] == 0 and not f["alarm"]:
        return "срочных работ нет, обслуживать как обычно"
    return ""


def rule_tickets(f):
    if f["tickets"] >= TICKETS_MANY:
        return "диспетчеру проверить объект на месте, открытых обращений: " + str(f["tickets"])
    return ""


def rule_easy(f):
    if f["repair"] >= REPAIR_EASY and f["score"] >= SCORE_PLAN:
        return "ремонт простой, сделать за несколько дней"
    return ""


def rule_spread(f):
    if f["spread"] > SPREAD_MAX:
        return "собрать экспертов и обсудить оценки до решения, самый большой разброс " + str(f["spread"]) + " баллов"
    return ""


def rule_index(f):
    if f["index"] is not None and f["index"] < INDEX_BAD and f["score"] < SCORE_PLAN:
        return "датчики и жители оценивают объект хуже экспертов (индекс центра " + str(f["index"]) + "), перепроверить оценки"
    return ""


def rule_close(f):
    if len(f["close"]) > 0:
        names = ""
        for item in f["close"]:
            names = names + "«" + item[0] + "» "
        return "баллы почти равны у объекта " + names.strip() + ", перед выбором сравните у них оценку безопасности"
    return ""


def rule_forecast(f):
    if f["forecast_level"] >= 3:
        return ("по прогнозу ИИ датчик «" + f["forecast_kind"] + "» выйдет за границу аварии в ближайшие " +
                str(ai.HORIZON) + " показаний, проверить его и предупредить службу заранее")
    return ""


RULES = [
    {"code": "R1", "level": 4, "if": "на объекте есть авария датчика", "func": rule_alarm},
    {"code": "R2", "level": 3, "if": "балл экспертов не ниже " + str(SCORE_WEEK) + " И срочность не ниже " + str(URGENCY_HIGH), "func": rule_week},
    {"code": "R3", "level": 2, "if": "балл экспертов не ниже " + str(SCORE_PLAN), "func": rule_month},
    {"code": "R4", "level": 1, "if": "балл экспертов ниже " + str(SCORE_LOW) + " И открытых обращений нет", "func": rule_low},
    {"code": "R5", "level": 2, "if": "открытых обращений не меньше " + str(TICKETS_MANY), "func": rule_tickets},
    {"code": "R6", "level": 2, "if": "простота ремонта не ниже " + str(REPAIR_EASY) + " И балл экспертов не ниже " + str(SCORE_PLAN), "func": rule_easy},
    {"code": "R7", "level": 0, "if": "эксперты расходятся больше чем на " + str(SPREAD_MAX) + " балла по любому критерию", "func": rule_spread},
    {"code": "R8", "level": 0, "if": "индекс центра ниже " + str(INDEX_BAD) + " И балл экспертов ниже " + str(SCORE_PLAN), "func": rule_index},
    {"code": "R9", "level": 0, "if": "баллы двух объектов отличаются меньше чем на 0,3", "func": rule_close},
    {"code": "R10", "level": 3, "if": "прогноз ИИ: датчик выйдет за границу аварии в ближайшие " + str(ai.HORIZON) + " показаний", "func": rule_forecast},
]

FALLBACK = {"code": "R0", "level": 1, "if": "ни одно правило не назначило действие", "then": "серьёзных причин для срочных работ нет, наблюдать"}


def apply_rules(f):
    fired = []
    level = 0
    action = ""
    for rule in RULES:
        then = rule["func"](f)
        if then == "":
            continue
        fired.append({"code": rule["code"], "if": rule["if"], "then": then, "level": rule["level"]})
        if rule["level"] > level:
            level = rule["level"]
            action = then
    if level == 0:
        level = FALLBACK["level"]
        action = FALLBACK["then"]
        fired.append({"code": FALLBACK["code"], "if": FALLBACK["if"], "then": action, "level": level})
    return {"level": level, "text": LEVELS[level] + ": " + action, "fired": fired}
