import os
import sys
import tempfile

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import channel
import storage
import data
import people

folder = tempfile.mkdtemp(prefix="win_")
channel.FOLDER = os.path.join(folder, "обмен")
channel.INBOX = os.path.join(channel.FOLDER, "входящие.txt")
channel.COMMANDS = os.path.join(channel.FOLDER, "команды.txt")
channel.CENTER_PULSE = os.path.join(channel.FOLDER, "пульс-центр.txt")
channel.EMULATOR_PULSE = os.path.join(channel.FOLDER, "пульс-эмулятор.txt")
storage.FOLDER = os.path.join(folder, "данные")
storage.FILE = os.path.join(storage.FOLDER, "кабинет.db")

import center_app as ce
import emulator_app as em
from PySide6.QtCore import QTimer

passed = 0
failed = 0
messages = []


def check(name, got, expected):
    global passed, failed
    if got == expected:
        passed += 1
        print("ОК      " + name + ": " + str(got))
    else:
        failed += 1
        print("ОШИБКА  " + name + ": получили " + str(got) + ", ждали " + str(expected))


def talk(title, text):
    messages.append(title)


def pump():
    em.poll()
    ce.poll()
    em.poll()


def texts(table, col):
    result = []
    for r in range(table.rowCount()):
        item = table.item(r, col)
        if item is not None:
            result.append(item.text())
    return result


ce.show_message = talk
em.show_message = talk
ce.ask = lambda title, text, yes="Да": True

print("Запуск центра и эмулятора")
import db, auth
access = db.connect(":memory:")
auth.seed_users(access)
actor = db.find_user(access,"dispatcher")["id"]
center_window = ce.start(access,actor)
center_window.show()
check("центр открылся", center_window is not None, True)
check("файл пульса центра создан", os.path.exists(channel.CENTER_PULSE), True)
check("в меню Файл, Объекты, Справка", [a.text() for a in center_window.menuBar().actions()], ["Файл", "Объекты", "Справка"])
file_actions = [a.text() for a in center_window.menuBar().actions()[0].menu().actions()]
check("в меню Файл есть кабинет", "Кабинет и экспертная оценка" in file_actions, True)
check("восемь разделов слева", ce.nav.count(), 8)
check("пять объектов на панели", ce.panel_table.rowCount(), 5)
check("состояние сети проверено перед показом", ce.info_check.text().startswith("Проверено:"), True)
selected = ce.objects[0]
reading = selected["sensors"]["газ"]
selected["sensors"]["газ"] = float("inf")
ce.fill_card()
check("непроверенное состояние не отображается", ce.info_check.text().startswith("Ошибка проверки"), True)
selected["sensors"]["газ"] = reading
ce.fill_card()
check("аварий нет", ce.kpi_alarm[1].text(), "0")
check("в очереди два обращения", ce.kpi_queue[1].text(), "2")
check("у поддержки одно новое", ce.kpi_support[1].text(), "1")
check("у раздела «Поддержка» метка с числом", ce.nav.item(1).text(), "Поддержка   1")
check("центр второй раз не запускается", ce.start(access,actor), None)
check("предупреждение об этом показано", messages[-1], "Центр управления")

emulator_window = em.start()
emulator_window.show()
check("эмулятор открылся", emulator_window is not None, True)
check("эмулятор попросил данные", "синхронизация" in "".join(channel.read_lines(channel.INBOX)), True)
pump()
check("эмулятор получил пять объектов", em.sensor_box.count(), 5)
check("в таблице шесть датчиков", em.sensor_table.rowCount(), 6)
check("центр виден как «на связи»", em.status_label.text().startswith("центр на связи"), True)
check("эмулятор виден как «на связи»", ce.status_label.text(), "эмулятор на связи")
check("ответ центра в списке", em.answers_table.item(0, 1).text().startswith("данные центра получены"), True)

print()
print("Авария датчика")
em.sensor_box.setCurrentIndex(3)
for r in range(em.sensor_table.rowCount()):
    if em.sensor_table.item(r, 0).text() == "газ":
        em.sensor_table.selectRow(r)
em.set_alarm()
pump()
check("авария посчитана", ce.kpi_alarm[1].text(), "1")
check("плитка аварий красная", ce.kpi_alarm[0].property("alert"), "true")
check("в очереди три обращения", ce.queue_table.rowCount(), 3)
check("первое в очереди газ у БЦ Восток", (ce.queue_table.item(0, 2).text(), ce.queue_table.item(0, 3).text()), ("БЦ Восток", "газ"))
check("показано уведомление", ce.toast.isVisibleTo(ce.window), True)
check("заголовок уведомления", ce.toast_title.text(), "Новая авария")
check("уровень объекта «критично»", ce.panel_table.cellWidget(3, 4).findChild(ce.QLabel).text(), "критично")
check("в журнале запись про датчик", ce.log_table.item(0, 2).text().startswith("БЦ Восток, газ"), True)
ce.queue_table.selectRow(0)
ce.take_ticket()
pump()
check("центр взял в работу", ce.queue_table.cellWidget(0, 7).findChild(ce.QLabel).text(), "в работе")
check("эмулятор получил ответ со службой", em.answers_table.item(0, 1).text().endswith("Газовая служба"), True)
ce.take_ticket()
check("повторно «в работе» предупреждение", messages[-1], "Уже в работе")
ce.solve_ticket()
pump()
pump()
check("авария ушла после ремонта", ce.kpi_alarm[1].text(), "0")
check("эмулятор сообщил о ремонте", any("бригада починила" in x["text"] for x in em.answers), True)
check("плитка снова не красная", ce.kpi_alarm[0].property("alert"), "false")

print()
print("Неисправный и зависший датчик")
for r in range(em.sensor_table.rowCount()):
    if em.sensor_table.item(r, 0).text() == "электричество":
        em.sensor_table.selectRow(r)
em.set_fault()
pump()
check("уведомление про неисправность", ce.toast_title.text(), "Датчик неисправен")
check("второй текст в уведомлении не обрезан", ce.toast_text.width() >= ce.toast_text.sizeHint().width(), True)
ce.window.resize(1100, 680)
pump()
check("после уменьшения окна уведомление внутри", ce.window.rect().contains(ce.toast.geometry()), True)
ce.window.resize(1440, 900)
pump()
check("в очереди обращение с техником КИПиА", any(x.endswith(data.TECHNICIAN) for x in texts(ce.queue_table, 8)), True)
for r in range(em.sensor_table.rowCount()):
    if em.sensor_table.item(r, 0).text() == "отопление":
        em.sensor_table.selectRow(r)
em.set_stuck()
pump()
check("12 одинаковых показаний отправлено", em.answers[0]["text"].startswith("датчик «отопление» завис"), True)
for r in range(em.sensor_table.rowCount()):
    if em.sensor_table.item(r, 0).text() == "дым":
        em.sensor_table.selectRow(r)
em.set_stuck()
check("у датчика дыма зависание не проверяется", messages[-1], "Зависание")
em.value_field.setText("abc")
em.send_typed()
check("показание не число", messages[-1], "Ошибка")

print()
print("Жители")
em.rating_group.button(1).setChecked(True)
em.comment_field.setText("")
em.send_rating()
check("оценка 1 без комментария не уходит", em.comment_error.text().startswith("Опишите, что случилось"), True)
em.comment_field.setText("течёт с потолка; срочно")
em.category_box.setCurrentText("протечка")
em.scale_box.setCurrentText("подъезд")
em.send_rating()
check("комментарий очищен", em.comment_field.text(), "")
pump()
check("у поддержки два новых обращения", ce.support_table.rowCount(), 2)
check("точка с запятой в тексте заменена", "течёт с потолка, срочно" in texts(ce.support_table, 5), True)
check("у поддержки метка 2", ce.nav.item(1).text(), "Поддержка   2")
ce.support_table.selectRow(0)
ce.support_forward()
pump()
check("обращение ушло в центр", ce.support_table.rowCount(), 1)
ce.support_table.selectRow(0)
ce.support_close()
check("второе закрыто", ce.support_table.item(0, 0).text(), "Новых обращений нет")
em.random_residents()
check("жители отправили 25 оценок", em.answers[0]["text"], "жители отправили оценок: 25, из них жалоб: " + em.answers[0]["text"].split(": ")[2])
pump()
check("оценки дошли до центра", int(ce.report_kpi[2][1].text()) >= 25, True)

print()
print("Объекты")
ce.search_field.setText("зелёный")
check("поиск находит один объект", ce.found_label.text(), "найдено 1 из 5")
ce.search_field.setText("")
ce.search_field.setText("нет такого")
check("поиск ничего не нашёл", ce.objects_table.item(0, 0).text(), "Ничего не найдено")
ce.search_field.setText("")


def fill_new():
    ce.d_name.setText("ЖК Новый")
    ce.d_kind.setCurrentText("ЖК")
    ce.d_address.setText("ул. Тестовая, 1")
    ce.d_rooms.setText("80")
    ce.save_dialog()


QTimer.singleShot(0, fill_new)
ce.open_dialog(None)
check("объект добавлен", len(ce.objects), 6)
pump()
check("эмулятор получил шестой объект", em.sensor_box.count(), 6)
check("в справочнике шесть строк", ce.objects_table.rowCount(), 6)


def fill_duplicate():
    ce.d_name.setText("жк новый")
    ce.d_address.setText("ул. Другая, 2")
    ce.d_rooms.setText("10")
    ce.save_dialog()
    check("одинаковое название отклонено", ce.d_error.text(), "Объект с таким названием уже есть.")
    ce.dialog.reject()


QTimer.singleShot(0, fill_duplicate)
ce.open_dialog(None)
check("шестой объект остался один", len(ce.objects), 6)


def fill_bad_rooms():
    ce.d_name.setText("ЖК Ещё один")
    ce.d_address.setText("ул. Другая, 3")
    ce.d_rooms.setText("много")
    ce.save_dialog()
    check("число помещений не число", ce.d_error.text(), "Квартир или помещений: целое число от 1 до 5000.")
    ce.d_rooms.setText("5001")
    ce.save_dialog()
    check("помещений слишком много", ce.d_error.text(), "Квартир или помещений: целое число от 1 до 5000.")
    ce.d_name.setText("A;B")
    ce.d_rooms.setText("10")
    ce.save_dialog()
    check("точка с запятой в названии", ce.d_error.text(), "В названии и адресе нельзя использовать точку с запятой.")
    ce.dialog.reject()


QTimer.singleShot(0, fill_bad_rooms)
ce.open_dialog(None)
check("после отказов объектов по-прежнему шесть", len(ce.objects), 6)
new_id = ce.objects[5]["id"]
ce.objects_table.selectRow(5)


def fill_edit():
    check("в окне правки старое название", ce.d_name.text(), "ЖК Новый")
    ce.d_name.setText("ЖК Новый квартал")
    ce.d_rooms.setText("90")
    ce.save_dialog()


QTimer.singleShot(0, fill_edit)
ce.edit_dialog()
check("название изменилось", people.find_by_id(ce.objects, new_id)["name"], "ЖК Новый квартал")
pump()
check("эмулятор получил новое название", "ЖК Новый квартал" in em.box_values()[5], True)
ce.objects_table.selectRow(5)
db.sync_alternatives(access, ce.objects)
crit = access.execute("INSERT INTO criteria (name, hint, weight) VALUES ('проверка', '-', 1)").lastrowid
db.save_score(access, actor, new_id, crit, 9)
access.commit()
ce.delete_selected()
check("объект удалён", len(ce.objects), 5)
check("оценки экспертов по удалённому объекту стёрты", db.count_scores(access, actor), 0)
pump()
check("эмулятор убрал объект", em.sensor_box.count(), 5)
ce.objects_table.clearSelection()
ce.objects_table.setCurrentCell(-1, -1)
ce.delete_selected()
check("удаление без выбора: сообщение", messages[-1], "Нет выбора")

print()
print("День, отчёт, журнал и сохранение")
ce.next_day()
pump()
check("наступил день 2", ce.day_title.text(), "День 2")
check("эмулятор знает про день 2", em.status_label.text(), "центр на связи · день 2")
check("заголовок отчёта", ce.report_title.text(), "Отчёт за день 2")
csv_path = os.path.join(folder, "отчёт.csv")
ce.QFileDialog.getSaveFileName = lambda *args: (csv_path, "")
ce.save_report()
lines = open(csv_path, encoding="utf-8-sig").read().splitlines()
check("шапка CSV", lines[0], "Показатель;Значение")
check("первая строка CSV", lines[1], "День;2")
ce.log_filter.setCurrentIndex(1)
sources = []
for r in range(ce.log_table.rowCount()):
    sources.append(ce.log_table.cellWidget(r, 1).findChild(ce.QLabel).text())
check("фильтр «Датчики» оставил только датчики", set(sources), {"датчик"})
ce.log_filter.setCurrentIndex(0)
check("в журнале есть записи центра", ce.log_table.rowCount() > 5, True)
check("состояние сохранено в файл", os.path.exists(storage.FILE), True)
saved = storage.load()
check("в файле день 2", saved["day"], 2)
check("в файле пять объектов", len(saved["objects"]), 5)
ce.show_page("Рейтинг")
check("рейтинг: пять строк", ce.rating_table.rowCount(), 5)
check("текущая страница", ce.current_page, "Рейтинг")
ce.QFileDialog.getSaveFileName = lambda *args: (folder, "")
ce.save_report()
check("занятый файл отчёта даёт сообщение, а не тишину", messages[-1], "Отчёт не сохранён")
ce.objects[0]["name"] = "Переименованный"
db.sync_alternatives(access, ce.objects)
db.save_score(access, actor, ce.objects[0]["id"], crit, 8)
db.save_score(access, actor, ce.objects[1]["id"], crit, 7)
access.commit()
ce.reset_all()
check("после сброса оценки изменённого объекта стёрты, остальные целы", db.count_scores(access, actor), 1)
check("сброс вернул день 1", ce.day, 1)
check("после сброса записано начальное состояние", storage.load()["day"], 1)
pump()
pump()
check("эмулятор снова получил пять объектов", em.sensor_box.count(), 5)

ce.window.close()
ce.done = 1
check("центр открывается сразу после закрытия", ce.start(access, actor) is not None, True)
channel.send(channel.INBOX, "датчик;1;газ;25")
ce.poll()
check("после повторного открытия центра первое сообщение не теряется", ce.objects[0]["sensors"]["газ"], 25.0)

print()
print("Итого: верно " + str(passed) + ", ошибок " + str(failed))

if failed:
    raise SystemExit(1)
