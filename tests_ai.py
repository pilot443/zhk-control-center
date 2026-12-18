import data
import ai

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


print("Прямая линия (метод наименьших квадратов)")
slope, intercept, r2 = ai.fit_line([1, 3, 5, 7])
check("точная прямая: наклон", slope, 2)
check("точная прямая: сдвиг", intercept, 1)
check("точная прямая: R²", round(r2, 4), 1)
slope, intercept, r2 = ai.fit_line([1, 2, 1, 2])
check("зубцы: наклон", round(slope, 2), 0.2)
check("зубцы: R² (ручной расчёт 1 / 5)", round(r2, 2), 0.2)
slope, intercept, r2 = ai.fit_line([2, 2, 2, 2])
check("одинаковые значения: наклон 0", slope, 0)
check("одинаковые значения: R² не определён", r2, None)
check("шагов до границы вперёд", ai.steps_to(10, 4, 4, 2), 3)
check("граница уже пройдена", ai.steps_to(10, 11, 11, 2), 0)
check("граница уже пройдена вниз", ai.steps_to(10, 3, 3, -1), 0)
check("шагов до границы вниз", ai.steps_to(2, 8, 8, -2), 3)
check("границы нет", ai.steps_to(None, 3, 3, 1), None)

print()
print("Набор 1: электричество растёт ровно (229 В, +1,3 В за показание)")
f = ai.forecast("электричество", ai.series(229, 1.3, 0))
check("наклон", round(f["slope"], 2), 1.3)
check("риск средний: граница нормы близко, аварии нет в пределах 12 показаний", f["risk"], "средний")
check("до границы нормы 253 В", round(f["to_warning"], 1), 7.5)
check("до границы аварии 260 В", round(f["to_alarm"], 1), 12.8)
check("доверие высокое", f["trust"], "высокое")
check("совет: наблюдать", f["advice"].startswith("Поставить датчик на наблюдение"), True)

print()
print("Набор 2: горячая вода падает (66 °C, -0,9 за показание), уже ниже нормы")
f = ai.forecast("горячая вода", ai.series(66, -0.9, 0))
check("последнее показание", f["current"], 56.1)
check("риск высокий", f["risk"], "высокий")
check("до границы нормы 0 (уже пройдена)", f["to_warning"], 0)
check("до границы аварии 50 °C", round(f["to_alarm"], 1), 6.8)
check("совет называет службу", "Сантехническая бригада" in f["advice"], True)
check("в объяснении есть граница аварии", "Граница аварии (50 °C)" in f["text"], True)

print()
print("Набор 3: показания колеблются около одного значения (21 °C)")
f = ai.forecast("отопление", ai.series(21, 0, 0.5))
check("риск низкий", f["risk"], "низкий")
check("тренд ненадёжный: R² меньше 0,4", f["r2"] < 0.4, True)
check("границы не считаются", (f["to_warning"], f["to_alarm"]), (None, None))
check("в объяснении сказано про ненадёжность", "ненадёжен" in f["text"], True)
f = ai.forecast("отопление", [20, 21, 20, 20, 21, 20])
check("переменный ряд с нулевым наклоном проверяется", ai.verify_forecast(f), True)
check("у ряда без тренда нет срока до аварии", f["to_alarm"], None)
f = ai.forecast("газ", [25] * 12)
check("стабильное аварийное показание сохраняет высокий риск", f["risk"], "высокий")
f["current"] = 2
check("проверка отклоняет подмену текущего показания", ai.verify_forecast(f), False)

print()
print("Набор 4: слишком мало показаний")
f = ai.forecast("отопление", [20, 21, 22, 23, 24])
check("прогноз не строится", f["ok"], False)
check("уровень «нет данных»", f["risk"], "нет данных")
check("причина в тексте", f["text"], "Мало показаний: нужно не меньше 6, сейчас 5.")
f = ai.forecast("отопление", [])
check("пустая история", f["text"], "Мало показаний: нужно не меньше 6, сейчас 0.")

print()
print("Набор 5: все показания одинаковые")
f = ai.forecast("газ", [1.0] * 12)
check("риск низкий", f["risk"], "низкий")
check("текст про возможное зависание", "завис" in f["text"], True)
f = ai.forecast("газ", [1.0] * 8)
check("при 8 одинаковых зависание не упоминается", "завис" in f["text"], False)

print()
print("Набор 6: датчик «да или нет»")
f = ai.forecast("дым", [0, 0, 0, 0, 0, 0, 0])
check("тренд не строится", f["ok"], False)
check("причина", f["text"], "Датчик показывает только «есть» или «нет», тренд по таким данным не строится.")

print()
print("Набор 7: газ снижается")
f = ai.forecast("газ", [9, 8, 7, 6, 5, 4, 3, 2])
check("риск низкий, снижение не опасно", f["risk"], "низкий")
check("нижней границы нет", f["warning_limit"], None)
check("в тексте сказано, что не опасно", "не опасно" in f["text"], True)

print()
print("Набор 8: тренд есть, но с большим шумом (R² около 0,57)")
f = ai.forecast("отопление", [20, 24, 21, 25, 22, 26, 23, 27, 24, 28, 25, 29])
check("R² между 0,5 и 0,7", 0.5 <= f["r2"] < 0.7, True)
check("доверие среднее", f["trust"], "среднее")
check("авария ближе 12 показаний, но уровень не выше среднего", (f["to_alarm"] < 12, f["risk"]), (True, "средний"))

print()
print("Набор 9: последнее показание ровно на границе нормы")
f = ai.forecast("отопление", [18, 19, 20, 21, 22, 23, 24])
check("статус на границе ещё норма", ai.sensors.sensor_status("отопление", f["current"]), "норма")
check("не пишем, что уже вышло за норму", "уже за границей" in f["text"], False)
check("пишем, что на самой границе", "на самой границе нормы (24 °C)" in f["text"], True)

print()
print("Объект целиком и учебные показания")
objects = data.start_objects()
check("без истории прогноза нет", ai.object_risk(objects[1]), (0, ""))
check("все прогнозы «нет данных»", [x["risk"] for x in ai.forecast_object(objects[1])], ["нет данных"] * 4)
check("датчики да/нет в прогноз не входят", len(ai.forecast_object(objects[1])), 4)
demo = ai.demo_object(objects[1])
check("учебная копия не трогает объект", objects[1]["history"], {})
check("в учебной копии 12 показаний у горячей воды", len(demo["history"]["горячая вода"]), 12)
check("Зелёный двор: высокий риск по горячей воде", ai.object_risk(demo), (3, "горячая вода"))
check("Солнечный: средний риск по электричеству", ai.object_risk(ai.demo_object(objects[2])), (2, "электричество"))
check("БЦ Восток: средний риск по газу", ai.object_risk(ai.demo_object(objects[3])), (2, "газ"))
check("Северный квартал: низкий риск", ai.object_risk(ai.demo_object(objects[0]))[0], 1)
check("Школа: колебания, риск низкий", ai.object_risk(ai.demo_object(objects[4]))[0], 1)
check("учебные показания одинаковы при повторе", ai.demo_object(objects[1])["history"], demo["history"])

print()
print("Итого: верно " + str(passed) + ", ошибок " + str(failed))

if failed:
    raise SystemExit(1)
