import math
import json

import data
import storage
import sensors
import people
import center
import db
import auth
import experts
import rules
import ai

MIN_EXPERTS = 3

CRITERIA = [
    ("Безопасность", "Угроза жизни и здоровью жителей: газ, дым, электричество. 10 это очень опасно.", 0.35),
    ("Масштаб", "Сколько людей и квартир затронуто. 10 это весь объект.", 0.25),
    ("Срочность", "Как долго можно ждать. 10 это ждать нельзя.", 0.25),
    ("Простота ремонта", "Насколько быстро и недорого чинится. 10 это очень просто.", 0.15),
]
SAFETY = "Безопасность"
URGENCY = "Срочность"
REPAIR = "Простота ремонта"

DEMO_BASE = {1: [4, 8, 3, 6], 2: [5, 6, 9, 7], 3: [3, 9, 2, 4], 4: [3, 4, 2, 8], 5: [6, 5, 5, 6]}
DEMO_OFFSETS = [[0, 1, 0, -1], [1, -1, 1, 0], [-1, 0, -1, 1]]
DEMO_EXTRA = {(2, 2, 2): -5, (1, 0, 0): -2, (1, 0, 2): 2}


def read_center():
    state = storage.load()
    if state is None:
        return data.start_objects(), data.start_tickets()
    return state["objects"], state["tickets"]


def open_database(path=None, objects=None, demo=False):
    conn = db.connect(path)
    if len(db.list_criteria(conn)) == 0:
        for name, hint, weight in CRITERIA:
            db.add_criterion(conn, name, hint, weight)
    if demo:
        auth.seed_users(conn)
    else:
        auth.require_demo_password_change(conn)
    if objects is None:
        objects, tickets = read_center()
    db.sync_alternatives(conn, objects)
    return conn


def refresh_alternatives(conn):
    objects, tickets = read_center()
    db.sync_alternatives(conn, objects)
    return len(objects)


def criterion_index(criteria, name):
    for i in range(len(criteria)):
        if criteria[i]["name"] == name:
            return i
    return 0


def center_facts(obj, tickets):
    if obj is None:
        return {"alarm": False, "index": None, "state": "", "tickets": 0}
    return {"alarm": sensors.object_status(obj) == "авария", "index": center.object_index(obj, tickets),
            "state": center.index_level(obj, tickets), "tickets": people.open_count(tickets, obj["id"])}


def progress(conn):
    need = len(db.list_alternatives(conn)) * len(db.list_criteria(conn))
    result = []
    for user in db.list_users(conn):
        if user["role"] != auth.EXPERT:
            continue
        done = db.count_scores(conn, user["id"])
        if need > 0 and done >= need:
            status = "готов"
        elif done > 0:
            status = "не закончил"
        else:
            status = "не начал"
        result.append({"name": user["name"], "done": done, "need": need, "status": status})
    return result


def save_expert_scores(conn, expert_id, values):
    if not auth.allowed(conn, expert_id, "оценивать"):
        return 0
    saved = 0
    for key in values:
        value = values[key]
        if value >= experts.SCALE_MIN and value <= experts.SCALE_MAX:
            db.save_score(conn, expert_id, key[0], key[1], value, 0)
            saved += 1
        else:
            db.delete_score(conn, expert_id, key[0], key[1])
    conn.commit()
    return saved


def demo_value(alt_id, alt_index, crit_index, expert_index):
    if alt_id in DEMO_BASE:
        base = DEMO_BASE[alt_id][crit_index]
    else:
        base = (alt_id * 3 + crit_index * 5) % 8 + 2
    value = base + DEMO_OFFSETS[expert_index][(alt_index + crit_index) % 4]
    value = value + DEMO_EXTRA.get((alt_id, crit_index, expert_index), 0)
    if value < experts.SCALE_MIN:
        value = experts.SCALE_MIN
    if value > experts.SCALE_MAX:
        value = experts.SCALE_MAX
    return value


def fill_demo(conn, actor_id):
    if not auth.allowed(conn,actor_id,"пользователи"):
        return 0, "Учебные оценки может записать только администратор."
    alts = db.list_alternatives(conn)
    criteria = db.list_criteria(conn)
    users = []
    for user in db.list_users(conn):
        if user["role"] == auth.EXPERT and len(users) < MIN_EXPERTS:
            users.append(user)
    if len(users) < MIN_EXPERTS:
        return 0, "Для демо нужно три пользователя с ролью «эксперт»."
    count = 0
    for ie in range(len(users)):
        for ia in range(len(alts)):
            for ic in range(len(criteria)):
                db.save_score(conn, users[ie]["id"], alts[ia]["id"], criteria[ic]["id"],
                              demo_value(alts[ia]["id"], ia, ic, ie), 1)
                count += 1
    conn.commit()
    return count, ""


def calculate(conn, author_id, objects=None, tickets=None):
    if not auth.allowed(conn, author_id, "считать"):
        return 0, "Расчёт доступен диспетчеру и администратору."
    if objects is None:
        objects, tickets = read_center()
    criteria = db.list_criteria(conn)
    alts = db.list_alternatives(conn)
    if len(alts) < 3:
        return 0, "Для сравнения нужно не меньше трёх объектов."
    if len(criteria) < 4:
        return 0, "Для оценки нужно не меньше четырёх критериев."
    need = len(alts) * len(criteria)
    ready = []
    not_finished = []
    for user in db.list_users(conn):
        if user["role"] != auth.EXPERT:
            continue
        scores = db.scores_of_expert(conn, user["id"])
        if len(scores) >= need:
            ready.append((user, scores))
        elif len(scores) > 0:
            not_finished.append(user["name"])
    if len(ready) < MIN_EXPERTS:
        text = "Нужно не меньше " + str(MIN_EXPERTS) + " экспертов с полностью заполненными оценками, сейчас: " + str(len(ready)) + "."
        if len(not_finished) > 0:
            text = text + " Не закончили: " + ", ".join(not_finished) + "."
        return 0, text

    weights = [crit["weight"] for crit in criteria]
    if not valid_weights(weights):
        return 0, "Веса критериев повреждены. Администратору нужно сохранить их заново."
    averages = []
    spreads = []
    totals = []
    for alt in alts:
        avg_row = []
        spread_row = []
        for crit in criteria:
            cell = []
            for user, scores in ready:
                cell.append(scores[(alt["id"], crit["id"])])
            avg_row.append(experts.average(cell))
            spread_row.append(experts.spread(cell))
        averages.append(avg_row)
        spreads.append(spread_row)
        totals.append(experts.weighted(avg_row, weights))
    matrix = []
    for user, scores in ready:
        row = []
        for alt in alts:
            own = []
            for crit in criteria:
                own.append(scores[(alt["id"], crit["id"])])
            row.append(experts.weighted(own, weights))
        matrix.append(row)
    w = experts.concordance(matrix)
    ranks = experts.places(totals)

    i_safety = criterion_index(criteria, SAFETY)
    i_urgency = criterion_index(criteria, URGENCY)
    i_repair = criterion_index(criteria, REPAIR)
    decisions = []
    snapshots = {}
    order = []
    for ia in range(len(alts)):
        facts = center_facts(people.find_by_id(objects, alts[ia]["id"]), tickets)
        facts["name"] = alts[ia]["name"]
        facts["score"] = totals[ia]
        facts["rank"] = ranks[ia]
        facts["spread"] = max(spreads[ia])
        facts["safety"] = averages[ia][i_safety]
        facts["urgency"] = averages[ia][i_urgency]
        facts["repair"] = averages[ia][i_repair]
        facts["close"] = []
        facts["forecast_level"] = 0
        facts["forecast_kind"] = ""
        found = people.find_by_id(objects, alts[ia]["id"])
        if found is not None:
            facts["forecast_level"], facts["forecast_kind"] = ai.object_risk(found)
        for ib in range(len(alts)):
            if ib != ia and abs(round(totals[ia], 6) - round(totals[ib], 6)) < 0.3:
                facts["close"].append((alts[ib]["name"], averages[ib][i_safety]))
        snapshots[str(alts[ia]["id"])] = facts
        decision = rules.apply_rules(facts)
        decisions.append(decision)
        order.append((-decision["level"], -totals[ia], ia))
    order.sort()
    places = {}
    for position in range(len(order)):
        places[order[position][2]] = position + 1

    note = ""
    demo_cells = 0
    for user, scores in ready:
        demo_cells += db.count_demo(conn, user["id"])
    if demo_cells > 0:
        note = "в расчёте есть учебные (демо) оценки: " + str(demo_cells) + " из " + str(len(ready) * need)
    if len(not_finished) > 0:
        if note != "":
            note = note + "; "
        note = note + "не закончили оценки и не учтены: " + ", ".join(not_finished)

    calc_id = db.add_calculation(conn, author_id, len(ready), w, note)
    conn.execute("UPDATE calculations SET verification_version=? WHERE id=?", (rules.VERSION,calc_id))
    conn.execute("INSERT INTO calculation_inputs VALUES (?,?,?)",
                 (calc_id, rules.VERSION, json.dumps(snapshots, ensure_ascii=False)))
    for ia in range(len(alts)):
        alt = alts[ia]
        db.add_result(conn, calc_id, alt["id"], alt["name"], totals[ia], ranks[ia], places[ia],
                      decisions[ia]["level"], decisions[ia]["text"])
        for ic in range(len(criteria)):
            db.add_part(conn, calc_id, alt["id"], criteria[ic]["name"], averages[ia][ic], weights[ic], spreads[ia][ic])
        for item in decisions[ia]["fired"]:
            db.add_fired(conn, calc_id, alt["id"], item["code"], item["if"], item["then"])
    error = verify_result(result_view(conn, calc_id))
    if error:
        conn.rollback()
        return 0, "Расчёт не прошёл проверку. " + error
    conn.commit()
    return calc_id, ""


def result_view(conn, calc_id):
    calc = db.get_calculation(conn, calc_id)
    if calc is None:
        return None
    items = []
    for row in db.results_of(conn, calc_id):
        items.append({"result": row, "parts": db.parts_of(conn, calc_id, row["alt_id"]),
                      "fired": db.fired_of(conn, calc_id, row["alt_id"])})
    source = conn.execute("SELECT * FROM calculation_inputs WHERE calc_id=?", (calc_id,)).fetchone()
    return {"calc": calc, "items": items, "source": dict(source) if source else None}


def verify_result(view):
    if view is None or len(view["items"]) < 3:
        return "В сохранённом расчёте недостаточно объектов."
    source = view.get("source")
    snapshots = None
    if view["calc"]["verification_version"] and not source:
        return "Утрачены исходные данные для проверки рекомендаций."
    if source:
        if source["rule_version"] != rules.VERSION:
            return "Версия правил расчёта не поддерживается."
        try:
            snapshots = json.loads(source["snapshot"])
        except (ValueError, TypeError):
            return "Исходные данные расчёта повреждены."
        if not isinstance(snapshots,dict) or len(snapshots) != len(view["items"]):
            return "Исходные данные расчёта повреждены."
    scores = []
    order = []
    for i, item in enumerate(view["items"]):
        result = item["result"]
        averages = [part["average"] for part in item["parts"]]
        weights = [part["weight"] for part in item["parts"]]
        if (len(averages) < 4 or not all(experts.SCALE_MIN <= avg <= experts.SCALE_MAX for avg in averages)
                or not all(math.isfinite(weight) and weight > 0 for weight in weights) or not math.isfinite(sum(weights))):
            return "Некорректные оценки или веса для объекта «" + result["alt_name"] + "»."
        score = experts.weighted(averages, weights)
        if not math.isclose(result["score"], score, rel_tol=0, abs_tol=1e-8):
            return "Балл объекта «" + result["alt_name"] + "» не совпадает с расчётом по критериям."
        if result["level"] not in rules.LEVELS or not item["fired"]:
            return "У объекта «" + result["alt_name"] + "» нет обоснования срочности."
        if snapshots is not None:
            facts = snapshots.get(str(result["alt_id"]))
            if not isinstance(facts, dict):
                return "Нет исходных данных объекта."
            try:
                decision = rules.apply_rules(facts)
                score_matches = math.isclose(facts["score"],score,rel_tol=0,abs_tol=1e-8)
            except (KeyError, TypeError, ValueError):
                return "Исходные данные объекта повреждены."
            expected = [(r["code"], r["if"], r["then"]) for r in decision["fired"]]
            actual = [(r["code"], r["if_text"], r["then_text"]) for r in item["fired"]]
            if (result["level"] != decision["level"] or result["recommendation"] != decision["text"]
                    or expected != actual or not score_matches):
                return "Рекомендация или её обоснование не совпадают с повторным расчётом."
        scores.append(result["score"])
        order.append((-result["level"], -result["score"], result["alt_id"], i))
    ranks = experts.places(scores)
    for place, entry in enumerate(sorted(order), 1):
        i = entry[3]
        result = view["items"][i]["result"]
        if result["rank"] != ranks[i] or result["place"] != place:
            return "Место или очередь объекта «" + result["alt_name"] + "» не совпадает с расчётом."
    return ""


def valid_weights(values):
    return bool(values) and all(math.isfinite(v) and v > 0 for v in values) and math.isfinite(sum(values))


def save_weights(conn, actor_id, values):
    if not auth.allowed(conn, actor_id, "веса"):
        return "Менять веса может только администратор."
    criteria = db.list_criteria(conn)
    if len(values) != len(criteria) or not valid_weights(values):
        return "Введите положительные числа. Общая сумма должна быть конечной."
    total = sum(values)
    normalized = [v / total for v in values]
    if not valid_weights(normalized):
        return "Слишком большая разница весов. Используйте сопоставимые числа."
    with conn:
        conn.executemany("UPDATE criteria SET weight=? WHERE id=?",
                         [(v,c["id"]) for v,c in zip(normalized,criteria)])
    return ""
