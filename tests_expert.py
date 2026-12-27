import os
import sqlite3
import tempfile

import data
import db
import auth
import experts
import rules
import advisor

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


print("Математика экспертов")
check("средняя оценка", experts.average([4, 6, 8]), 6)
check("взвешенная сумма", round(experts.weighted([8, 6, 4, 2], [0.35, 0.25, 0.25, 0.15]), 4), 5.6)
check("веса не по единице приводятся", experts.weighted([10, 0], [1, 1]), 5)
check("разброс", experts.spread([3, 7, 5]), 4)
check("места по баллу", experts.places([6.3, 5.5, 5.05, 4.4, 3.75]), [1, 2, 3, 4, 5])
check("равные баллы делят место", experts.places([5, 5, 3]), [1, 1, 3])
check("средние ранги при равных", experts.average_ranks([5, 5, 1]), [1.5, 1.5, 3])
check("согласованность, ручной пример", round(experts.concordance([[9, 5, 1], [9, 1, 5], [5, 9, 1]]), 4), 0.4444)
check("согласованность с равными баллами", round(experts.concordance([[5, 5, 1], [5, 3, 1]]), 4), 0.9286)
check("эксперты совпали полностью", experts.concordance([[9, 5, 1], [8, 4, 2], [7, 3, 1]]), 1)
check("эксперты спорят", experts.concordance([[9, 5, 1], [1, 5, 9]]), 0)
check("один эксперт: согласованность не считается", experts.concordance([[9, 5, 1]]), None)
check("слово «высокая»", experts.concordance_word(0.8), "высокая")
check("слово «средняя»", experts.concordance_word(0.44), "средняя")
check("слово «низкая»", experts.concordance_word(0.2), "низкая")

check("балл ровно на пороге не теряет хвост", experts.weighted([2, 13 / 3, 29 / 3, 16 / 3], [0.35, 0.25, 0.25, 0.15]), 5)
check("балл ровно на пороге 6", experts.weighted([2, 19 / 3, 29 / 3, 26 / 3], [0.35, 0.25, 0.25, 0.15]), 6)

print()
print("Вход, регистрация, роли")
conn = db.connect(":memory:")
auth.seed_users(conn)
user, error = auth.register(conn, "Ivan_K", "Иван", "ivan@mail.ru", "abc12300", "abc12300")
check("регистрация проходит", error, "")
check("логин хранится маленькими буквами", user["login"], "ivan_k")
check("новый пользователь эксперт", user["role"], "эксперт")
check("пароль не лежит в базе открытым", user["hash"] != "abc12300" and len(user["hash"]) == 64, True)
user2, error = auth.register(conn, "ivan_k", "Другой", "other@mail.ru", "abc12300", "abc12300")
check("занятый логин", error, "Такой логин уже занят.")
user2, error = auth.register(conn, "petr", "Пётр", "IVAN@mail.ru", "abc12300", "abc12300")
check("занятая почта", error, "Эта почта уже зарегистрирована.")
user2, error = auth.register(conn, "petr", "Пётр", "petr-mail.ru", "abc12300", "abc12300")
check("почта без @", error, "Почта должна быть вида имя@сайт.ру.")
user2, error = auth.register(conn, "petr", "Пётр", "petr@mail.ru", "abcdefgh", "abcdefgh")
check("пароль без цифр", error, "В пароле нужны и буквы, и цифры.")
user2, error = auth.register(conn, "petr", "Пётр", "petr@mail.ru", "abc12", "abc12")
check("короткий пароль", error, "Пароль не короче 8 знаков.")
user2, error = auth.register(conn, "petr", "Пётр", "petr@mail.ru", "abc12300", "abc12400")
check("пароли не совпали", error, "Пароли не совпадают.")
user2, error = auth.register(conn, "пётр", "Пётр", "petr@mail.ru", "abc12300", "abc12300")
check("логин русскими буквами", error, "В логине только латинские буквы, цифры и знак подчёркивания.")
user2, error = auth.register(conn, "", "Пётр", "petr@mail.ru", "abc12300", "abc12300")
check("пустое поле", error, "Заполните все поля.")
row, error = auth.login_user(conn, "IVAN_K", "abc12300")
check("вход с верным паролем", error, "")
row, error = auth.login_user(conn, "ivan_k", "wrong123")
check("вход с неверным паролем", error, "Неверный логин или пароль.")
row, error = auth.login_user(conn, "nobody", "abc12300")
check("вход несуществующего", error, "Неверный логин или пароль.")
check("смена пароля: старый неверный", auth.change_password(conn, user["id"], "bad12300", "new12300", "new12300"), "Старый пароль неверный.")
check("смена пароля", auth.change_password(conn, user["id"], "abc12300", "new12300", "new12300"), "")
row, error = auth.login_user(conn, "ivan_k", "new12300")
check("вход с новым паролем", error, "")
check("профиль: имя слишком короткое", auth.save_profile(conn, user["id"], "И", "ivan@mail.ru"), "Имя не короче двух знаков.")
check("профиль сохранён", auth.save_profile(conn, user["id"], "Иван К.", "ivan2@mail.ru"), "")
check("имя после сохранения", db.get_user(conn, user["id"])["name"], "Иван К.")
admin = db.find_user(conn, "admin")
check("демо-аккаунты созданы", db.count_users(conn), 7)
check("эксперт не меняет роли", auth.change_role(conn, user, admin["id"], "эксперт"), "Менять роли может только администратор.")
check("последнего администратора не убрать", auth.change_role(conn, admin, admin["id"], "эксперт"), "Нельзя убрать последнего администратора.")
check("администратор назначает диспетчера", auth.change_role(conn, admin, user["id"], "диспетчер"), "")
check("роль изменилась", db.get_user(conn, user["id"])["role"], "диспетчер")
check("несуществующая роль", auth.change_role(conn, admin, user["id"], "король"), "Такой роли нет.")
check("права: эксперт оценивает", auth.can("эксперт", "оценивать"), True)
check("права: диспетчер не оценивает", auth.can("диспетчер", "оценивать"), False)
check("права: эксперт не считает", auth.can("эксперт", "считать"), False)
check("права: диспетчер считает", auth.can("диспетчер", "считать"), True)
check("права: только админ правит веса", auth.can("диспетчер", "веса"), False)
check("страниц у эксперта", len(auth.PAGES["эксперт"]), 5)
check("страниц у администратора", len(auth.PAGES["администратор"]), 7)
check("права: ремонт только у ремонтника", (auth.can("ремонтник", "ремонт"), auth.can("диспетчер", "ремонт")), (True, False))
seeded = db.count_users(conn)
auth.seed_users(conn)
check("повторная посадка аккаунтов ничего не дублирует", db.count_users(conn), seeded)
check("сравнение хеша: верный пароль", auth.password_matches("new12300", db.find_user(conn, "ivan_k")), True)
check("сравнение хеша: неверный пароль", auth.password_matches("wrong123", db.find_user(conn, "ivan_k")), False)
duplicate = False
try:
    db.add_user(conn, "dupmail", "Дубль", "IVAN2@MAIL.RU", "00", "00", "эксперт")
except sqlite3.IntegrityError:
    duplicate = True
check("почта уникальна в базе", duplicate, True)


def no_email(conn, email):
    return None


users_before = db.count_users(conn)
real_find_email = db.find_email
db.find_email = no_email
try:
    racer, error = auth.register(conn, "racer", "Гонщик", "ADMIN@zhk.local", "abc12300", "abc12300")
    profile_error = auth.save_profile(conn, user["id"], "Иван К.", "ADMIN@zhk.local")
finally:
    db.find_email = real_find_email
check("гонка при регистрации", (racer, error), (None, "Логин или почта уже заняты."))
check("гонка при регистрации: пользователей не прибавилось", db.count_users(conn), users_before)
check("профиль: гонка почты", profile_error, "Эта почта уже занята другим пользователем.")
check("профиль: почта не изменилась", db.get_user(conn, user["id"])["email"], "ivan2@mail.ru")
check("после гонки нет открытой транзакции", conn.in_transaction, False)

index_query = "SELECT name FROM sqlite_master WHERE type='index' AND name='users_email_unique'"
folder = tempfile.mkdtemp()
path = os.path.join(folder, "старая.db")
db.connect(path).close()
raw = sqlite3.connect(path)
raw.execute("DROP INDEX users_email_unique")
raw.execute("PRAGMA user_version = 1")
raw.commit()
raw.close()
old = db.connect(path)
check("миграция: старая база получает индекс", old.execute(index_query).fetchone() is not None, True)
check("миграция: версия схемы обновлена", old.execute("PRAGMA user_version").fetchone()[0], db.SCHEMA_VERSION)
old.close()
os.remove(path)

db.connect(path).close()
raw = sqlite3.connect(path)
raw.execute("DROP INDEX users_email_unique")
for login, email in (("dup1", "a@b.kz"), ("dup2", "A@B.KZ")):
    raw.execute("INSERT INTO users (login, name, email, salt, hash, role, created) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (login, "Дубль", email, "00", "00", "житель", "2026-01-01 00:00:00"))
raw.execute("PRAGMA user_version = 1")
raw.commit()
raw.close()
dup_conn = None
try:
    dup_conn = db.connect(path)
except sqlite3.Error:
    pass
check("миграция: дубли почты не ломают открытие", dup_conn is not None, True)
if dup_conn is not None:
    check("миграция: при дублях индекс не создаётся", dup_conn.execute(index_query).fetchone(), None)
    dup_conn.close()
os.remove(path)
os.rmdir(folder)

print()
print("Правила «ЕСЛИ-ТО»")
base = {"name": "Дом", "score": 5.5, "rank": 2, "spread": 1, "safety": 5, "urgency": 5, "repair": 5,
        "alarm": False, "index": 80, "state": "в порядке", "tickets": 0, "close": [], "forecast_level": 0, "forecast_kind": ""}


def facts(**changes):
    result = dict(base)
    for key in changes:
        result[key] = changes[key]
    return result


def codes(decision):
    names = []
    for item in decision["fired"]:
        names.append(item["code"])
    return names


check("в базе правил не меньше пяти", len(rules.RULES) >= 5, True)
d = rules.apply_rules(facts(alarm=True, score=2))
check("R1 авария: срочно, хоть балл низкий", d["level"], 4)
check("R1 текст начинается со слова", d["text"].startswith("Срочно: "), True)
d = rules.apply_rules(facts(score=6.5, urgency=8))
check("R2 срочный и важный: на этой неделе", d["level"], 3)
check("R2 вместе с R3", codes(d), ["R2", "R3"])
d = rules.apply_rules(facts(score=6.5, urgency=6))
check("R2 не срабатывает без срочности", codes(d), ["R3"])
d = rules.apply_rules(facts(score=3.5))
check("R4 низкий балл без обращений: по плану", codes(d), ["R4"])
d = rules.apply_rules(facts(score=3.5, tickets=1))
check("при обращении R4 не срабатывает, работает запасное R0", codes(d), ["R0"])
d = rules.apply_rules(facts(score=4.5))
check("запасное правило R0", d["level"], 1)
d = rules.apply_rules(facts(tickets=3))
check("R5 много обращений", "R5" in codes(d), True)
d = rules.apply_rules(facts(repair=9))
check("R6 простой ремонт", "R6" in codes(d), True)
d = rules.apply_rules(facts(spread=4))
check("R7 эксперты расходятся", "R7" in codes(d), True)
d = rules.apply_rules(facts(spread=3))
check("R7 разброс 3 ещё нормальный", "R7" in codes(d), False)
d = rules.apply_rules(facts(index=45, score=4.5))
check("R8 центр и эксперты не совпали", "R8" in codes(d), True)
d = rules.apply_rules(facts(close=[("Другой дом", 6)]))
check("R9 почти равные баллы", "R9" in codes(d), True)
check("R9 не обещает порядок, которого нет в очереди", [r["then"] for r in d["fired"] if r["code"] == "R9"],
      ["баллы почти равны у объекта «Другой дом», перед выбором сравните у них оценку безопасности"])
d = rules.apply_rules(facts(forecast_level=3, forecast_kind="газ"))
check("R10 прогноз ИИ: высокий риск", "R10" in codes(d), True)
check("R10 даёт уровень «На этой неделе»", d["level"], 3)
check("R10 называет датчик", "«газ»" in d["text"], True)
d = rules.apply_rules(facts(forecast_level=2, forecast_kind="газ"))
check("R10 при среднем риске не срабатывает", "R10" in codes(d), False)
d = rules.apply_rules(facts(spread=4, score=4.5))
check("замечание не меняет уровень", d["level"], 1)

print()
print("Расчёт от оценок до рекомендации")
objects = data.start_objects()
tickets = data.start_tickets()
conn = advisor.open_database(":memory:", objects, demo=True)
check("критериев", len(db.list_criteria(conn)), 4)
check("объектов для сравнения", len(db.list_alternatives(conn)), 5)
check("сумма весов", round(sum(c["weight"] for c in db.list_criteria(conn)), 4), 1)
experts_rows = []
for u in db.list_users(conn):
    if u["role"] == "эксперт":
        experts_rows.append(u)
check("экспертов в базе", len(experts_rows), 3)
dispatcher = db.find_user(conn, "dispatcher")
calc_id, error = advisor.calculate(conn, dispatcher["id"], objects, tickets)
check("без оценок расчёта нет", calc_id, 0)
check("сообщение без оценок", error.startswith("Нужно не меньше 3 экспертов"), True)
count, error = advisor.fill_demo(conn,db.find_user(conn,"admin")["id"])
check("демо-оценок записано 3 эксперта × 5 объектов × 4 критерия", count, 60)
progress = advisor.progress(conn)
check("все эксперты готовы", progress[0]["status"] + progress[1]["status"] + progress[2]["status"], "готовготовготов")
check("у эксперта 20 оценок из 20", (progress[0]["done"], progress[0]["need"]), (20, 20))

db.delete_score(conn, experts_rows[2]["id"], 1, 1)
conn.commit()
calc_id, error = advisor.calculate(conn, dispatcher["id"], objects, tickets)
check("двое полных экспертов не хватает", calc_id, 0)
check("в сообщении назван тот, кто не закончил", "Эксперт 3" in error, True)
advisor.save_expert_scores(conn, experts_rows[2]["id"], {(1, 1): 4})
check("оценка эксперта записана", db.scores_of_expert(conn, experts_rows[2]["id"])[(1, 1)], 4)
check("оценка 0 стирает ячейку", advisor.save_expert_scores(conn, experts_rows[2]["id"], {(1, 1): 0}), 0)
db.save_score(conn, experts_rows[2]["id"], 1, 1, 5, 1)
conn.commit()

calc_id, error = advisor.calculate(conn, dispatcher["id"], objects, tickets)
check("расчёт выполнен", error, "")
view = advisor.result_view(conn, calc_id)
items = view["items"]
check("объектов в результате", len(items), 5)
by_name = {}
for item in items:
    by_name[item["result"]["alt_name"]] = item
check("балл ЖК Зелёный двор", round(by_name["ЖК Зелёный двор"]["result"]["score"], 2), 6.13)
check("балл Школы № 12", round(by_name["Школа № 12"]["result"]["score"], 2), 5.5)
check("балл ЖК Северный квартал", round(by_name["ЖК Северный квартал"]["result"]["score"], 2), 5.05)
check("балл ЖК Солнечный", round(by_name["ЖК Солнечный"]["result"]["score"], 2), 4.4)
check("балл БЦ Восток", round(by_name["БЦ Восток"]["result"]["score"], 2), 3.75)
check("лучший по баллу", by_name["ЖК Зелёный двор"]["result"]["rank"], 1)
check("последний по баллу", by_name["БЦ Восток"]["result"]["rank"], 5)
check("Зелёный двор: на этой неделе", by_name["ЖК Зелёный двор"]["result"]["level"], 3)
check("Зелёный двор: сработали R2, R3, R7", [r["code"] for r in by_name["ЖК Зелёный двор"]["fired"]], ["R2", "R3", "R7"])
check("Школа: в плане месяца", by_name["Школа № 12"]["result"]["level"], 2)
check("Солнечный: запасное правило", [r["code"] for r in by_name["ЖК Солнечный"]["fired"]], ["R0"])
check("БЦ Восток: R4", [r["code"] for r in by_name["БЦ Восток"]["fired"]], ["R4"])
check("очередь работ: первый Зелёный двор", items[0]["result"]["alt_name"], "ЖК Зелёный двор")
check("очередь работ: второй Школа", items[1]["result"]["alt_name"], "Школа № 12")
check("очередь работ: последний БЦ Восток", items[4]["result"]["alt_name"], "БЦ Восток")
check("по критерию «Срочность» Зелёного двора среднее", round(by_name["ЖК Зелёный двор"]["parts"][2]["average"], 2), 7.33)
check("разброс по «Срочности» Зелёного двора", by_name["ЖК Зелёный двор"]["parts"][2]["spread"], 4)
check("согласованность посчитана", view["calc"]["concordance"] is not None and 0 <= view["calc"]["concordance"] <= 1, True)
check("согласованность демо-экспертов", round(view["calc"]["concordance"], 2), 0.87)
check("экспертов в расчёте", view["calc"]["experts"], 3)
check("заметка про демо-оценки", view["calc"]["note"], "в расчёте есть учебные (демо) оценки: 60 из 60")
check("автор расчёта", view["calc"]["author"], "Диспетчер")
check("история расчётов", len(db.list_calculations(conn)), 1)

print()
print("Авария меняет очередь")
alarm_objects = data.start_objects()
alarm_objects[3]["sensors"]["газ"] = 25.0
calc_id, error = advisor.calculate(conn, dispatcher["id"], alarm_objects, tickets)
view = advisor.result_view(conn, calc_id)
first = view["items"][0]["result"]
check("при аварии газа первым стоит БЦ Восток", first["alt_name"], "БЦ Восток")
check("его уровень «Срочно»", first["level"], 4)
check("но по баллу экспертов он по-прежнему последний", first["rank"], 5)
check("история расчётов теперь 2", len(db.list_calculations(conn)), 2)
check("последний расчёт в истории первый", db.list_calculations(conn)[0]["id"], calc_id)

many = data.start_tickets()
for i in range(3):
    many.append({"id": 10 + i, "object": 3, "source": "житель", "category": "шум", "text": "", "scale": 1,
                 "days": 0, "status": "новое", "danger": 1, "service": ""})
calc_id, error = advisor.calculate(conn, dispatcher["id"], data.start_objects(), many)
view = advisor.result_view(conn, calc_id)
sunny = None
for item in view["items"]:
    if item["result"]["alt_name"] == "ЖК Солнечный":
        sunny = item
check("много обращений: сработало R5", "R5" in [r["code"] for r in sunny["fired"]], True)

print()
print("Прогноз ИИ влияет на очередь")
trend_objects = data.start_objects()
trend_objects[3]["history"]["газ"] = [2, 4, 6, 8, 10, 12, 14, 16]
trend_objects[3]["sensors"]["газ"] = 16
calc_id, error = advisor.calculate(conn, dispatcher["id"], trend_objects, tickets)
view = advisor.result_view(conn, calc_id)
vostok = view["items"][1]
check("БЦ Восток поднялся на второе место очереди", vostok["result"]["alt_name"], "БЦ Восток")
check("его уровень «На этой неделе»", vostok["result"]["level"], 3)
check("сработали R4 и R10", [r["code"] for r in vostok["fired"]], ["R4", "R10"])
check("по баллу экспертов он по-прежнему последний", vostok["result"]["rank"], 5)
check("в тексте названа причина", "прогнозу ИИ" in vostok["result"]["recommendation"], True)
check("без истории R10 не срабатывает", "R10" in [r["code"] for r in advisor.result_view(conn, advisor.calculate(conn, dispatcher["id"], data.start_objects(), tickets)[0])["items"][1]["fired"]], False)

print()
print("Объекты центра и очистка")
fewer = data.start_objects()[:3]
db.sync_alternatives(conn, fewer)
check("удалённый объект ушёл из сравнения", len(db.list_alternatives(conn)), 3)
check("и его оценки тоже", db.count_scores(conn, experts_rows[0]["id"]), 12)
db.clear_scores(conn)
check("оценки очищены", db.count_scores(conn, experts_rows[0]["id"]), 0)

print()
print("Итого: верно " + str(passed) + ", ошибок " + str(failed))

if failed:
    raise SystemExit(1)
