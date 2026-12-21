import os
import tempfile
import data
import sensors
import people
import center
import checks
import storage

passed = 0
failed = 0


def check(name, got, expected):
    global passed, failed
    if got == expected:
        passed += 1
        print("ОК      " + name + ": " + str(got))
    else:
        failed += 1
        print("ОШИБКА  " + name + ": получили " + str(got) + ", ждали " + str(expected))


check("отопление 21", sensors.sensor_status("отопление", 21), "норма")
check("отопление 16", sensors.sensor_status("отопление", 16), "внимание")
check("отопление 13", sensors.sensor_status("отопление", 13), "авария")
check("газ 5", sensors.sensor_status("газ", 5), "норма")
check("газ 15", sensors.sensor_status("газ", 15), "внимание")
check("газ 25", sensors.sensor_status("газ", 25), "авария")
check("протечка 0", sensors.sensor_status("протечка", 0), "норма")
check("протечка 1", sensors.sensor_status("протечка", 1), "авария")
check("напряжение 200", sensors.sensor_status("электричество", 200), "внимание")

objects = data.start_objects()
tickets = data.start_tickets()
green = people.find_by_id(objects, 2)
check("статус ЖК Зелёный двор", sensors.object_status(green), "внимание")
check("датчики D", round(sensors.sensor_score(green), 2), 91.67)
check("средняя оценка", people.average_rating(green), 3.2)
check("доля плохих", people.bad_share(green), 20.0)
check("настроение", people.mood_level(green), "ниже нормы")
check("индекс", center.object_index(green, tickets), 81.0)

gas = {"id": 10, "object": 4, "source": "датчик", "category": "газ", "text": "", "scale": 5, "days": 0, "status": "в центре",
       "danger": 5, "service": "Газовая служба"}
leak = {"id": 11, "object": 2, "source": "датчик", "category": "протечка", "text": "", "scale": 5, "days": 1, "status": "в центре",
        "danger": 4, "service": "Аварийная бригада"}
water = {"id": 12, "object": 2, "source": "житель", "category": "горячая вода", "text": "", "scale": 3, "days": 2, "status": "в центре",
         "danger": 2, "service": ""}
noise = {"id": 13, "object": 1, "source": "житель", "category": "шум", "text": "", "scale": 1, "days": 9, "status": "в центре",
         "danger": 1, "service": ""}
check("приоритет газ", center.priority(gas), 4.0)
check("приоритет протечка", center.priority(leak), 3.7)
check("приоритет горячая вода", center.priority(water), 2.3)
check("приоритет шум, 9 дней считаем как 5", center.priority(noise), 1.8)
order = []
for t in center.center_queue([water, noise, gas, leak]):
    order.append(t["category"])
check("очередь", order, ["газ", "протечка", "горячая вода", "шум"])

print(center.handle_event("датчик;2;протечка;1\n", objects, tickets))
check("тревога создана", people.has_open(tickets, 2, "протечка"), True)
check("ЖК Зелёный двор критично", center.index_level(green, tickets), "критично")
places = center.rating(objects, tickets)
check("объект с аварией в конце рейтинга", places[len(places) - 1]["name"], "ЖК Зелёный двор")
before = len(tickets)
print(center.handle_event("датчик;2;протечка;1\n", objects, tickets))
check("повторная тревога не создаётся", len(tickets), before)

print(center.handle_event("оценка;3;2;лифт;3;не работает лифт\n", objects, tickets))
complaint = tickets[len(tickets) - 1]
check("жалоба у поддержки", complaint["status"], "новое")
people.forward(complaint)
check("после пересылки в центре", complaint in center.center_queue(tickets), True)
before = len(tickets)
print(center.handle_event("оценка;3;1;лифт;3;опять лифт\n", objects, tickets))
check("повторная жалоба не создаётся", len(tickets), before)

alarm = None
for t in tickets:
    if t["category"] == "протечка":
        alarm = t
center.take(alarm)
center.solve(alarm, objects)
check("после ремонта протечка в норме", sensors.sensor_status("протечка", green["sensors"]["протечка"]), "норма")
check("статус обращения", alarm["status"], "решено")

print(center.handle_event("датчик;99;газ;5\n", objects, tickets))
print(center.handle_event("датчик;2;газ;abc\n", objects, tickets))
print(center.handle_event("оценка;2;7;шум;1;\n", objects, tickets))
print(center.handle_event("привет\n", objects, tickets))

days_before = complaint["days"]
center.new_day(objects, tickets)
check("новый день: оценки обнулены", len(green["ratings"]), 0)
check("новый день: дни ожидания +1", complaint["days"], days_before + 1)

stats = center.calculate_statistics(objects, tickets)
check("в отчёте 5 объектов", stats["objects"], 5)
check("в отчёте 30 датчиков", stats["sensors"], 30)
check("пустой отчёт не падает", center.calculate_statistics([], [])["index_avg"], 0)

print()
print("Неисправный датчик (идея из варианта Влада)")
check("газ -10 невозможен", sensors.sensor_status("газ", -10), "неисправен")
check("отопление 160 невозможно", sensors.sensor_status("отопление", 160), "неисправен")
check("дым 5 невозможен", sensors.sensor_status("дым", 5), "неисправен")
check("протечка 0.5 невозможна", sensors.sensor_status("протечка", 0.5), "неисправен")
check("газ 100 ещё возможен", sensors.sensor_status("газ", 100), "авария")

objects = data.start_objects()
tickets = data.start_tickets()
first = people.find_by_id(objects, 1)
print(center.handle_event("датчик;1;газ;-10\n", objects, tickets))
fault = people.find_open(tickets, 1, "газ")
check("обращение по неисправному датчику", fault is not None, True)
check("зовём техника, а не газовую службу", fault["service"], "Техник КИПиА")
check("опасность неисправности 1", fault["danger"], 1)
check("статус объекта неисправен", sensors.object_status(first), "неисправен")
check("неисправный датчик не делает объект критичным", center.index_level(first, tickets), "в порядке")
before = len(tickets)
print(center.handle_event("датчик;1;газ;25\n", objects, tickets))
check("авария вместо неисправности не создаёт второе обращение", len(tickets), before)
check("служба сменилась на газовую", fault["service"], "Газовая служба")
check("опасность выросла до 5", fault["danger"], 5)
check("статус объекта авария", sensors.object_status(first), "авария")

print()
print("Жалоба жителя уже открыта, а потом авария того же датчика")
objects = data.start_objects()
tickets = data.start_tickets()
center.handle_event("оценка;4;1;газ;3;пахнет газом в подъезде\n", objects, tickets)
complaint = people.find_open(tickets, 4, "газ")
check("жалоба лежит у поддержки", complaint["status"], "новое")
center.handle_event("датчик;4;газ;25\n", objects, tickets)
alarm = people.find_open(tickets, 4, "газ", "датчик")
check("авария всё равно попала в очередь", alarm in center.center_queue(tickets), True)
check("служба по аварии назначена", alarm["service"], "Газовая служба")
check("жалоба жителя не пропала", (complaint["source"], complaint["text"]), ("житель", "пахнет газом в подъезде"))
facts = center.advice_facts(people.find_by_id(objects, 4), alarm)
check("в совет уходят показание и норма", (facts["показание_датчика"], facts["норма"], facts["служба"]), ("25.0 %", "0-10 %", "Газовая служба"))
check("названия объекта и адреса там нет", any(word in str(facts) for word in ("БЦ Восток", "Деловая")), False)
before = len(tickets)
center.handle_event("датчик;4;газ;25\n", objects, tickets)
check("вторая тревога не плодит обращения", len(tickets), before)

print()
print("Зависший датчик (идея из варианта Влада)")
objects = data.start_objects()
tickets = data.start_tickets()
third = people.find_by_id(objects, 3)
for i in range(11):
    center.handle_event("датчик;3;отопление;21.0\n", objects, tickets)
check("11 одинаковых показаний ещё норма", sensors.status_of(third, "отопление"), "норма")
print(center.handle_event("датчик;3;отопление;21.0\n", objects, tickets))
check("12 одинаковых показаний: неисправен", sensors.status_of(third, "отопление"), "неисправен")
stuck = people.find_open(tickets, 3, "отопление")
check("обращение о зависании", "завис" in stuck["text"], True)
check("зависание уходит технику", stuck["service"], "Техник КИПиА")
for i in range(12):
    center.handle_event("датчик;3;дым;0\n", objects, tickets)
check("дым 12 раз по 0 это норма, не зависание", sensors.status_of(third, "дым"), "норма")
center.handle_event("датчик;3;отопление;21.3\n", objects, tickets)
check("новое другое показание снимает зависание", sensors.status_of(third, "отопление"), "норма")
for i in range(12):
    center.handle_event("датчик;3;отопление;21.3\n", objects, tickets)
center.solve(stuck, objects)
check("ремонт сбрасывает историю", third["history"]["отопление"], [])
check("после ремонта датчик в норме", sensors.status_of(third, "отопление"), "норма")

print()
print("Проверка сообщений жителей")
before = len(tickets)
print(center.handle_event("оценка;2;1;шум;1;\n", objects, tickets))
check("оценка 1 без комментария отклонена", len(tickets), before)
print(center.handle_event("оценка;2;2;шум;4;шумят\n", objects, tickets))
check("масштаб 4 отклонён", len(tickets), before)

print()
print("Службы для аварий")
objects = data.start_objects()
tickets = data.start_tickets()
for kind in ["газ", "дым", "протечка", "электричество"]:
    value = sensors.alarm_value(kind)
    center.handle_event("датчик;4;" + kind + ";" + str(value) + "\n", objects, tickets)
    check("служба: " + kind, people.find_open(tickets, 4, kind)["service"], data.SERVICES[kind])
check("опасность газа 5", people.find_open(tickets, 4, "газ")["danger"], 5)
check("опасность протечки 4", people.find_open(tickets, 4, "протечка")["danger"], 4)

print()
print("Сохранение в файл (идея из варианта Влада)")
storage.FILE = os.path.join(tempfile.mkdtemp(prefix="core_"), "тест.db")
storage.save(objects, tickets, 7)
state = storage.load()
check("день сохранён", state["day"], 7)
check("объекты сохранены", len(state["objects"]), len(objects))
check("обращения сохранены", len(state["tickets"]), len(tickets))
check("служба обращения сохранена", state["tickets"][len(state["tickets"]) - 1]["service"], "Электротехническая бригада")
check("история датчика сохранена", state["objects"][3]["history"]["газ"], objects[3]["history"]["газ"])
storage.erase()
check("состояние удалено, читать нечего", storage.load(), None)

print()
print("Сверка с тестами варианта Влада: те же формулы дают те же числа")
sample = {"id": 77, "name": "сверка", "kind": "ЖК", "address": "-", "rooms": 96, "history": {},
          "sensors": {"отопление": 21, "горячая вода": 55, "газ": 3, "дым": 0, "протечка": 1, "электричество": 228},
          "ratings": [3, 3, 3, 3, 3, 2, 2]}
open_two = []
for number in range(2):
    people.new_ticket(open_two, 77, "житель", "лифт", "", 3, "в центре", 2, "")
check("индекс Зелёного двора 65.8", center.object_index(sample, open_two), 65.8)
check("уровень при аварии критично", center.index_level(sample, open_two), "критично")
many = []
for number in range(20):
    people.new_ticket(many, 77, "житель", "лифт", "", 3, "в центре", 2, "")
check("T не бывает отрицательным", center.index_parts(sample, many)[2], 0)
check("приоритет при 500 днях ожидания считаем как 5 дней",
      center.priority({"danger": 5, "scale": 5, "days": 500}), 5.0)
check("приоритет 2 + подъезд", center.priority({"danger": 2, "scale": 3, "days": 0}), 1.9)

print()
print("Защита CSV от формул (идея из варианта Влада)")
check("обычный текст без изменений", checks.safe_cell("ЖК Северный квартал (94.0)"), "ЖК Северный квартал (94.0)")
check("= в начале экранируется", checks.safe_cell("=1+1"), "'=1+1")
check("@ в начале экранируется", checks.safe_cell("@SUM(A1)"), "'@SUM(A1)")
check("число превращается в текст", checks.safe_cell(81.2), "81.2")

print()
print("Данные для эмулятора")
lines = center.sync_lines(objects, 3)
check("первая строка сброс", lines[0], "сброс")
check("последняя строка день", lines[len(lines) - 1], "день;3")
check("строк: сброс, объекты, значения, день", len(lines), 2 + len(objects) * 7)
check("строка объекта", center.object_line(objects[0]), "объект;1;ЖК Северный квартал;ЖК")

print()
print("Итого: верно " + str(passed) + ", ошибок " + str(failed))

if failed:
    raise SystemExit(1)
