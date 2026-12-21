import os
import tempfile

import auth
import center
import data
import db
import journal
import people
import repair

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


def make_file(name, content=b"x"):
    path = os.path.join(folder, name)
    with open(path, "wb") as f:
        f.write(content)
    return path


folder = tempfile.mkdtemp(prefix="rep_")
journal.FILE = os.path.join(folder, "журнал.txt")
conn = db.connect(":memory:")
auth.seed_users(conn)
master = db.find_user(conn, "master")["id"]
dispatcher = db.find_user(conn, "dispatcher")["id"]
expert = db.find_user(conn, "expert1")["id"]

objects, tickets = data.start_objects(), data.start_tickets()
center.handle_event("датчик;4;газ;25", objects, tickets)
ticket = people.find_open(tickets, 4, "газ")
before = make_file("до.jpg", b"before")
after = make_file("после.mp4", b"after")

print("Отправка отчёта")
check("обращение ещё не в работе", repair.send_report(conn, master, ticket, "перекрыли кран", [before], [after]),
      "Отчёт принимается только по обращению «в работе».")
center.take(ticket)
check("диспетчер не может отправить отчёт", repair.send_report(conn, dispatcher, ticket, "перекрыли кран", [before], [after]),
      "Отчёт отправляет только ремонтник.")
check("без комментария нельзя", repair.send_report(conn, master, ticket, "ок", [before], [after]),
      "Напишите, что сделано: от 5 до 1000 знаков.")
check("без файла «до» нельзя", repair.send_report(conn, master, ticket, "перекрыли кран", [], [after]),
      "Добавьте фото или видео «до».")
check("без файла «после» нельзя", repair.send_report(conn, master, ticket, "перекрыли кран", [before], []),
      "Добавьте фото или видео «после».")
check("документ вместо фото", repair.send_report(conn, master, ticket, "перекрыли кран", [make_file("а.txt")], [after]),
      "Файл «а.txt» не фото и не видео.")
check("пропавший файл", repair.check_files([os.path.join(folder, "нет.jpg")], "до"), "Файл «нет.jpg» не найден.")
repair.MAX_FILE_MB = 0
check("слишком большой файл", repair.check_files([before], "до"), "Файл «до.jpg» больше 0 МБ.")
repair.MAX_FILE_MB = 50
check("отчёт отправлен", repair.send_report(conn, master, ticket, "перекрыли кран", [before], [after]), "")
report = repair.pending_of(conn, ticket["id"])
check("мастер записан", report["worker"], "Мастер")
check("файл «до» лежит в базе", [(f["name"], f["data"]) for f in repair.files_of(conn, report["id"], "до")], [("до.jpg", b"before")])
check("второй отчёт, пока первый не проверен", repair.send_report(conn, master, ticket, "ещё раз", [before], [after]),
      "Отчёт по этому обращению уже отправлен и ждёт проверки.")
check("центр видит номер обращения", repair.pending_ticket_ids(conn), [ticket["id"]])

print()
print("Проверка отчёта диспетчером")
center.wait_review(ticket)
check("статус «на проверке»", ticket["status"], "на проверке")
check("такое обращение остаётся в очереди", ticket in center.center_queue(tickets), True)
check("и считается открытым", people.open_count(tickets, 4), 1)
check("в отчёте оно «в работе»", center.calculate_statistics(objects, tickets)["work"], 1)
check("проверка объекта не ломается", center.verified_state(objects[3], tickets) is not None, True)
check("эксперт не принимает работу", repair.review(conn, expert, report["id"], True, ""),
      "Отчёт принимает диспетчер или администратор.")
check("вернуть без причины нельзя", repair.review(conn, dispatcher, report["id"], False, ""), "Напишите мастеру, что доделать.")
check("вернули на доработку", repair.review(conn, dispatcher, report["id"], False, "не видно крана"), "")
center.send_back(ticket)
check("обращение снова в работе", ticket["status"], "в работе")
check("мастер видит причину", repair.latest_of(conn, ticket["id"])["review"], "не видно крана")
check("проверенный отчёт второй раз не проверить", repair.review(conn, dispatcher, report["id"], True, ""),
      "Этот отчёт уже проверен.")
check("новый отчёт после возврата", repair.send_report(conn, master, ticket, "снял крупнее", [before], [after]), "")
check("принят", repair.review(conn, dispatcher, repair.pending_of(conn, ticket["id"])["id"], True, ""), "")
center.solve(ticket, objects)
check("после приёмки датчик в норме", objects[3]["sensors"]["газ"], 5.0)

print()
print("Удаление отчётов")
repair.drop_reports(conn, [ticket["id"]])
check("отчёты обращения удалены", repair.latest_of(conn, ticket["id"]), None)
check("файлы удалились вместе с ними", conn.execute("SELECT COUNT(*) FROM repair_files").fetchone()[0], 0)
path = repair.save_to_temp("фото.jpg", b"123")
with open(path, "rb") as f:
    check("файл выгружается из базы", f.read(), b"123")

print()
print("Журнал действий")
journal.write("Диспетчер (dispatcher)", "центр", "первая | запись\nв две строки")
journal.write("датчик (эмулятор)", "датчик", "вторая")
records = journal.read_last(10)
check("новые записи первыми", [r["text"] for r in records], ["вторая", "первая / запись в две строки"])
check("есть кто, откуда, дата и время", (records[1]["who"], records[1]["source"], len(records[1]["date"]), len(records[1]["time"])),
      ("Диспетчер (dispatcher)", "центр", 10, 8))
check("фильтр по источнику", [r["text"] for r in journal.read_last(10, ["датчик"])], ["вторая"])
check("не больше заданного числа", len(journal.read_last(1)), 1)
with open(journal.FILE, encoding="utf-8") as f:
    check("в файле по строке на действие", len(f.read().splitlines()), 2)

print()
print("Итого: верно " + str(passed) + ", ошибок " + str(failed))

if failed:
    raise SystemExit(1)
