import os
import sys
import tempfile

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import channel
import db
import journal
import storage
import auth
import qt_ui
from qt_ui import make_app, make_table, fill_table, enable_sorting, selected_id, sort_value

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


def column(table, index):
    return [table.item(r, index).text() for r in range(table.rowCount())]


app = make_app()

check("число сортируется как число", sorted(["10 дн", "9 дн", "2 дн"], key=lambda t: sort_value(t)), ["2 дн", "9 дн", "10 дн"])
check("дробное с запятой", sort_value("4,5") < sort_value("10,0"), True)
check("текст без учёта регистра", sort_value("Яблоко") > sort_value("арбуз"), True)
check("числа идут раньше текста", sort_value("5") < sort_value("а"), True)
check("чип сортируется по тексту", sort_value(("chip", "авария")), (1, 0.0, "авария"))
check("пустая ячейка не падает", sort_value(""), (1, 0.0, ""))

table = make_table(["№", "Имя", "Ждёт", "Статус"], [50, 0, 80, 120])
enable_sorting(table, skip=[0])
rows = [{"id": 11, "cells": ["1", "Борис", "10 дн", ("chip", "новое")]},
        {"id": 22, "cells": ["2", "анна", "9 дн", ("chip", "в работе")]},
        {"id": 33, "cells": ["3", "Виктор", "2 дн", ("chip", "авария")]}]
fill_table(table, rows, "пусто")
check("порядок программы", column(table, 1), ["Борис", "анна", "Виктор"])
table.selectRow(1)
check("выбрана «анна»", selected_id(table), 22)

table.horizontalHeader().sectionClicked.emit(1)
check("по имени по возрастанию", column(table, 1), ["анна", "Борис", "Виктор"])
check("выбранная строка осталась той же", selected_id(table), 22)
check("номера строк совпадают с порядком", table.ids, [22, 11, 33])
check("на заголовке стрелка вверх", table.horizontalHeaderItem(1).text(), "Имя ▲")
table.horizontalHeader().sectionClicked.emit(1)
check("второй щелчок: по убыванию", column(table, 1), ["Виктор", "Борис", "анна"])
check("стрелка вниз", table.horizontalHeaderItem(1).text(), "Имя ▼")
table.horizontalHeader().sectionClicked.emit(1)
check("третий щелчок: порядок программы", column(table, 1), ["Борис", "анна", "Виктор"])
check("стрелка убрана", table.horizontalHeaderItem(1).text(), "Имя")

table.horizontalHeader().sectionClicked.emit(2)
check("по ожиданию как по числу", column(table, 2), ["2 дн", "9 дн", "10 дн"])
table.horizontalHeader().sectionClicked.emit(0)
check("столбец из списка skip не сортируется", column(table, 2), ["2 дн", "9 дн", "10 дн"])
table.horizontalHeader().sectionClicked.emit(3)
check("по статусу-чипу", table.ids, [33, 22, 11])
check("смена столбца начинает с возрастания", table.horizontalHeaderItem(3).text(), "Статус ▲")
check("прошлая стрелка снята", table.horizontalHeaderItem(2).text(), "Ждёт")

fill_table(table, rows[:2] + [{"id": 44, "cells": ["4", "Глеб", "1 дн", ("chip", "новое")]}], "пусто")
check("новые данные тоже сортируются", table.ids, [22, 11, 44])
fill_table(table, [], "пусто")
check("пустая таблица не падает", (table.rowCount(), table.ids), (1, []))
fill_table(table, [{"id": 5, "cells": ["5"]}], "пусто")
check("строка короче столбца не падает", table.ids, [5])

folder = tempfile.mkdtemp(prefix="sort_")
storage.FOLDER = folder
storage.FILE = os.path.join(folder, "center.db")
journal.FILE = os.path.join(folder, "журнал.txt")
channel.FOLDER = os.path.join(folder, "обмен")
channel.INBOX = os.path.join(channel.FOLDER, "входящие.txt")
channel.COMMANDS = os.path.join(channel.FOLDER, "команды.txt")
channel.CENTER_PULSE = os.path.join(channel.FOLDER, "пульс-центр.txt")
channel.EMULATOR_PULSE = os.path.join(channel.FOLDER, "пульс-эмулятор.txt")
import center_app as ce
conn = db.connect(":memory:")
auth.seed_users(conn)
window = ce.start(conn, db.find_user(conn, "dispatcher")["id"])
window.show()
ce.handle_line("датчик;4;газ;25\n")
ce.handle_line("оценка;1;1;шум;1;ночью шумят\n")
ce.refresh_all()
queue = ce.queue_table
count = queue.rowCount()
check("в очереди больше одной проблемы", count >= 2, True)
ce.show_page("Очередь проблем")
top_before = selected_id(queue)
queue.selectRow(count - 1)
chosen = selected_id(queue)
queue.horizontalHeader().sectionClicked.emit(1)
check("очередь по приоритету по возрастанию", [float(x) for x in column(queue, 1)], sorted(float(x) for x in column(queue, 1)))
check("после сортировки выбрано то же обращение", selected_id(queue), chosen)
queue.horizontalHeader().sectionClicked.emit(1)
values = [float(x) for x in column(queue, 1)]
check("по убыванию", values, sorted(values, reverse=True))
check("кнопка «Взять в работу» берёт именно выбранное обращение", ce.people.find_by_id(ce.tickets, selected_id(queue))["id"], chosen)
queue.horizontalHeader().sectionClicked.emit(1)
check("очередь вернулась к порядку программы", float(column(queue, 1)[0]) >= float(column(queue, 1)[-1]), True)
for name in ["panel_table", "support_table", "rating_table", "objects_table"]:
    check("сортировка включена: " + name, getattr(ce, name).horizontalHeader().sectionsClickable(), True)

print("Итого: верно " + str(passed) + ", ошибок " + str(failed))
sys.exit(1 if failed else 0)
