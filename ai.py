import math
import data
import sensors

MIN_POINTS = 6
HORIZON = 12
R2_GOOD = 0.7
R2_WEAK = 0.4

RISKS = {0: "нет данных", 1: "низкий", 2: "средний", 3: "высокий"}

LIMITS_TEXT = ("Прогноз строится по прямой линии через последние показания. Он не знает причин изменений "
               "(ремонт, погода, включение приборов), плохо работает при резких скачках и коротком ряде показаний "
               "и не видит повторяющихся колебаний. Смотрит не дальше " + str(HORIZON) + " показаний вперёд. "
               "Это подсказка диспетчеру, решение принимает человек.")

NOISE = [0.0, 0.3, -0.2, 0.1, -0.3, 0.2, 0.0, -0.1, 0.3, -0.2, 0.1, 0.0]
DEMO_TRENDS = {
    2: {"горячая вода": (66.0, -0.9, 1.0)},
    3: {"электричество": (229.0, 1.3, 1.0)},
    4: {"газ": (3.0, 0.45, 0.2)},
    5: {"отопление": (19.0, 0.0, 1.5)},
}


def num(value, digits=1):
    return str(round(value, digits)).replace(".", ",")


def fit_line(values):
    n = len(values)
    mean_x = (n - 1) / 2
    mean_y = sum(values) / n
    sxx = 0
    sxy = 0
    syy = 0
    for i in range(n):
        dx = i - mean_x
        dy = values[i] - mean_y
        sxx += dx * dx
        sxy += dx * dy
        syy += dy * dy
    slope = sxy / sxx
    intercept = mean_y - slope * mean_x
    if syy == 0:
        return slope, intercept, None
    return slope, intercept, sxy * sxy / (sxx * syy)


def steps_to(limit, current, fitted, slope):
    if limit is None or slope == 0:
        return None
    if slope > 0 and current >= limit:
        return 0
    if slope < 0 and current <= limit:
        return 0
    steps = (limit - fitted) / slope
    if steps < 0:
        return 0
    return steps


def empty_result(kind, values, reason):
    return {"kind": kind, "n": len(values), "values": list(values), "ok": False, "level": 0, "risk": RISKS[0],
            "trust": "", "current": None, "slope": 0, "intercept": 0, "r2": None, "to_warning": None,
            "to_alarm": None, "warning_limit": None, "alarm_limit": None, "text": reason, "advice": ""}


def reach_text(steps):
    if steps > 200:
        return "не будет достигнута в обозримом будущем"
    return "будет достигнута примерно через " + str(math.ceil(steps)) + " показаний"


def forecast(kind, values):
    if sensors.is_binary(kind):
        return empty_result(kind, values, "Датчик показывает только «есть» или «нет», тренд по таким данным не строится.")
    n = len(values)
    if n < MIN_POINTS:
        return empty_result(kind, values, "Мало показаний: нужно не меньше " + str(MIN_POINTS) + ", сейчас " + str(n) + ".")
    slope, intercept, r2 = fit_line(values)
    a, b, c, d = data.NORMS[kind]
    unit = data.UNITS[kind]
    current = values[n - 1]
    fitted = intercept + slope * (n - 1)
    status = sensors.sensor_status(kind, current)
    result = empty_result(kind, values, "")
    result["ok"] = True
    result["current"] = current
    result["slope"] = slope
    result["intercept"] = intercept
    result["r2"] = r2
    if r2 is None:
        result["level"] = {"авария": 3, "внимание": 2}.get(status, 1)
        result["risk"] = RISKS[result["level"]]
        if status in ("авария", "внимание"):
            result["text"] = "Тренда нет: показания одинаковые и уже вне нормы (" + status + ")."
            result["advice"] = "Проверить датчик и связаться со службой «" + data.SERVICES[kind] + "»."
            return result
        result["trust"] = "высокое"
        result["text"] = "Все " + str(n) + " показаний одинаковые, тренда нет."
        if n >= data.STUCK_COUNT:
            result["text"] = result["text"] + " Если так и дальше, датчик, возможно, завис, это проверяет центр."
        result["advice"] = "Действий по прогнозу не нужно."
        return result
    if slope > 0:
        warning_limit = b
        alarm_limit = d
    else:
        warning_limit = a if a > 0 else None
        alarm_limit = c if c > 0 else None
    to_warning = steps_to(warning_limit, current, fitted, slope)
    to_alarm = steps_to(alarm_limit, current, fitted, slope)
    result["warning_limit"] = warning_limit
    result["alarm_limit"] = alarm_limit
    result["to_warning"] = to_warning
    result["to_alarm"] = to_alarm
    if r2 >= 0.8 and n >= 8:
        result["trust"] = "высокое"
    elif r2 >= 0.5:
        result["trust"] = "среднее"
    else:
        result["trust"] = "низкое"

    level = 1
    if status == "авария":
        level = 3
    elif r2 >= R2_WEAK:
        if to_alarm is not None and to_alarm <= HORIZON:
            level = 3
        elif to_warning is not None and to_warning <= HORIZON:
            level = 2
        elif status == "внимание":
            level = 2
        if level == 3 and r2 < R2_GOOD:
            level = 2
    elif status == "внимание":
        level = 2
    result["level"] = level
    result["risk"] = RISKS[level]

    if r2 < R2_WEAK:
        result["to_warning"] = None
        result["to_alarm"] = None
        text = ("За последние " + str(n) + " показаний значение колеблется без заметного тренда: линия тренда объясняет только " +
                str(round(r2 * 100)) + " % разброса (R² = " + num(r2, 2) + "). Прогноз по такому ряду ненадёжен, поэтому границы не считаются. ")
    else:
        if slope > 0:
            word = "растёт"
        else:
            word = "падает"
        text = ("За последние " + str(n) + " показаний значение " + word + " примерно на " + num(abs(slope), 2) + unit +
                " за одно показание. Линия тренда объясняет " + str(round(r2 * 100)) + " % разброса показаний (R² = " + num(r2, 2) + "). ")
        if status == "авария":
            text = text + "Датчик уже в аварии, это задача центра. "
        elif warning_limit is None:
            text = text + "Значение уходит от границ нормы, это не опасно. "
        elif to_warning == 0:
            where = "уже за границей"
            if status == "норма":
                where = "на самой границе"
            text = text + "Значение " + where + " нормы (" + num(warning_limit) + unit + "). "
            if alarm_limit is not None:
                text = text + "Граница аварии (" + num(alarm_limit) + unit + ") " + reach_text(to_alarm) + ". "
        else:
            text = text + "Если так пойдёт дальше, граница нормы (" + num(warning_limit) + unit + ") " + reach_text(to_warning)
            if alarm_limit is not None:
                text = text + ", граница аварии (" + num(alarm_limit) + unit + ") " + reach_text(to_alarm)
            text = text + ". "
    result["text"] = text.strip()

    if level == 3:
        result["advice"] = "Проверить датчик на месте и заранее предупредить службу «" + data.SERVICES[kind] + "». Ждать аварии не нужно."
    elif level == 2:
        result["advice"] = "Поставить датчик на наблюдение и посмотреть показания ещё раз через 5 показаний."
    elif r2 < R2_WEAK:
        result["advice"] = "Тренд ненадёжный, действий не нужно. Если показания продолжат меняться, прогноз уточнится."
    else:
        result["advice"] = "Действий не нужно."
    return result


def verify_forecast(item):
    if not item["ok"]:
        return True
    values = item["values"]
    if len(values) < MIN_POINTS or item["current"] != values[-1]:
        return False
    slope, intercept = item["slope"], item["intercept"]
    fitted = intercept + slope * (len(values) - 1)
    residuals = [value - (intercept + slope * i) for i, value in enumerate(values)]
    if not math.isclose(sum(residuals), 0, abs_tol=1e-8):
        return False
    if not math.isclose(sum(i * error for i, error in enumerate(residuals)), 0, abs_tol=1e-8):
        return False
    mean = sum(values) / len(values)
    variance = sum((value - mean) ** 2 for value in values)
    if variance == 0:
        return item["r2"] is None and item["to_warning"] is None and item["to_alarm"] is None
    r2 = 1 - sum(error ** 2 for error in residuals) / variance
    if item["r2"] is None or not math.isclose(r2, item["r2"], abs_tol=1e-8):
        return False
    a, b, c, d = data.NORMS[item["kind"]]
    limits = (b, d) if slope > 0 else (a if a > 0 else None, c if c > 0 else None)
    if (item["warning_limit"], item["alarm_limit"]) != limits:
        return False
    for limit, steps in zip(limits, (item["to_warning"], item["to_alarm"])):
        if limit is None or item["r2"] < R2_WEAK or slope == 0:
            if steps is not None:
                return False
            continue
        if steps is None or not math.isfinite(steps) or steps < 0:
            return False
        if steps > 0 and not math.isclose(fitted + slope * steps, limit, abs_tol=1e-8):
            return False
        if steps == 0 and all((value - limit) * slope < 0 for value in (item["current"], fitted)):
            return False
    return True


def forecast_object(obj):
    results = []
    history = obj.get("history", {})
    for kind in obj["sensors"]:
        if sensors.is_binary(kind):
            continue
        values = history.get(kind, [])
        if not all(isinstance(value, (int, float)) and math.isfinite(value) for value in values):
            results.append(empty_result(kind, [], "Показания не прошли проверку: нужны конечные числа."))
            continue
        current = obj["sensors"][kind]
        status = sensors.sensor_status(kind, current)
        if status == "неисправен" or sensors.is_stuck(obj, kind):
            results.append(empty_result(kind, values, "Текущий датчик неисправен или завис. Сначала проверьте его."))
            continue
        if values and values[-1] != current:
            results.append(empty_result(kind, values, "Последнее показание не совпадает с историей. Прогноз приостановлен."))
            continue
        item = forecast(kind, values)
        if not verify_forecast(item):
            item = empty_result(kind, values, "Результат прогноза не прошёл проверку по показаниям.")
        results.append(item)
    return results


def object_risk(obj):
    best = 0
    best_kind = ""
    for item in forecast_object(obj):
        if item["ok"] and item["level"] > best:
            best = item["level"]
            best_kind = item["kind"]
    return best, best_kind


def series(start, step, scale):
    values = []
    for i in range(data.STUCK_COUNT):
        values.append(round(start + step * i + NOISE[i] * scale, 1))
    return values


def demo_object(obj):
    copy = dict(obj)
    copy["sensors"] = dict(obj["sensors"])
    copy["history"] = {}
    trends = DEMO_TRENDS.get(obj["id"], {})
    for kind in obj["sensors"]:
        if sensors.is_binary(kind):
            continue
        if kind in trends:
            start, step, scale = trends[kind]
        else:
            start, step, scale = obj["sensors"][kind], 0, 0.5
        copy["history"][kind] = series(start, step, scale)
        copy["sensors"][kind] = copy["history"][kind][data.STUCK_COUNT - 1]
    return copy
