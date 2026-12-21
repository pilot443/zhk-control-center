import sys
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QMainWindow, QWidget, QBoxLayout, QVBoxLayout, QHBoxLayout, QLabel, QStackedWidget, QListWidget,
                               QListWidgetItem, QComboBox, QFrame, QDialog, QFileDialog, QApplication, QLayout, QSizePolicy)
from PySide6.QtNetwork import QNetworkAccessManager
import ai_api
import data
import sensors
import people
import center
import channel
import checks
import storage
import auth
import db
import journal
import mail_ui
import repair
import review_ui
import request_ui
from qt_ui import (enable_sorting, make_app, make_label, make_button, make_card, make_field, with_caption, make_page, scrolled,
                   make_table, make_chip, set_message, fill_table, selected_id, make_kpi, set_kpi, add_action,
                   clear_layout, chip_level, ask, show_message)

objects = data.start_objects()
tickets = data.start_tickets()
day = 1
done = 0
dialog_id = None
current_page = "Панель"
PAGES = ["Панель", "Поддержка", "Очередь проблем", "Заявки жителей", "Рейтинг", "Объекты", "Отчёт", "Журнал"]
LOG_FILTERS = ["Все события", "Датчики", "Жители", "Сотрудники"]
LOG_SOURCES = {"Все события": None, "Датчики": ["датчик"], "Жители": ["житель"],
               "Сотрудники": ["центр", "обмен", "вход", "кабинет", "ремонт"]}
LOG_SHOWN = 100
PANEL_SIDE_BY_SIDE_WIDTH = 1500

window = None
log_table = None
nav = None
content = None
holders = {}
pages = {}
toast = None
session_conn = None
session_actor = None
to_cabinet_call = None
logout_call = None
closed_call = None
request_revision = None
advice_reply = None
advice_ticket = None


def load_saved():
    global objects, tickets, day
    state = storage.load()
    if state is None:
        return False
    objects = state["objects"]
    tickets = state["tickets"]
    day = state["day"]
    return True


def object_name(obj_id):
    obj = people.find_by_id(objects, obj_id)
    if obj is None:
        return "удалён"
    return obj["name"]


def scale_text(scale):
    for name in data.SCALES:
        if data.SCALES[name] == scale:
            return name
    return str(scale)


def ticket_text(t):
    if t["service"] == "":
        return t["text"]
    return t["text"] + " · " + t["service"]


def staff_name():
    account = db.get_user(session_conn, session_actor) if session_conn is not None else None
    return journal.person(dict(account)) if account is not None else "система"


def add_log(text, source="центр", who=""):
    if who == "":
        if source == "датчик":
            who = "датчик (эмулятор)"
        elif source == "житель":
            who = "житель (эмулятор)"
        else:
            who = staff_name()
    journal.write(who, source, text)
    if log_table is not None:
        fill_log()


def answer(ticket):
    line = ("ответ;" + str(ticket["id"]) + ";" + str(ticket["object"]) + ";" + ticket["status"] +
            ";" + ticket["service"])
    channel.send(channel.COMMANDS, line)


def send_sync():
    for line in center.sync_lines(objects, day):
        channel.send(channel.COMMANDS, line)


def resend():
    if not authorized():
        close_session()
        return
    send_sync()
    add_log("данные отправлены эмулятору заново")


def show_page(name):
    for row in range(nav.count()):
        if nav.item(row).data(Qt.ItemDataRole.UserRole) == name:
            nav.setCurrentRow(row)
            return


def on_nav(row):
    global current_page
    if row < 0:
        return
    current_page = nav.item(row).data(Qt.ItemDataRole.UserRole)
    content.setCurrentWidget(holders[current_page])
    if current_page == "Журнал":
        fill_log()
    refresh_nav()


def refresh_nav():
    stats = center.calculate_statistics(objects, tickets)
    badges = {"Поддержка": stats["new"], "Очередь проблем": stats["center"] + stats["work"]}
    if authorized():
        badges["Заявки жителей"] = session_conn.execute(
            "SELECT COUNT(*) FROM resident_requests WHERE status='новое'").fetchone()[0]
    for row in range(nav.count()):
        name = nav.item(row).data(Qt.ItemDataRole.UserRole)
        text = name
        if name in badges and badges[name] > 0:
            text = name + "   " + str(badges[name])
        nav.item(row).setText(text)


def go_queue():
    show_page("Очередь проблем")


def open_queue():
    show_page("Очередь проблем")
    hide_toast()


def show_toast(title, text):
    toast_title.setText(title)
    toast_text.setText(text)
    toast.ensurePolished()
    toast_title.ensurePolished()
    toast_text.ensurePolished()
    toast_button.ensurePolished()
    toast.adjustSize()
    window.arrange_toast()
    toast.show()
    toast.raise_()
    toast_timer.start(8000)


def hide_toast():
    toast.hide()


def update_emulator_state():
    alive = channel.is_alive(channel.EMULATOR_PULSE)
    if alive:
        status_label.setText("эмулятор на связи")
    else:
        status_label.setText("эмулятор не запущен")
    status_label.setProperty("good", "true" if alive else "false")
    status_label.style().unpolish(status_label)
    status_label.style().polish(status_label)


def draw_day():
    day_title.setText("День " + str(day))


def draw_info(mood, index_text, formula):
    info_mood.setText(mood)
    info_index.setText(index_text)
    info_formula.setText(formula)


def fill_panel():
    rows = []
    for obj in objects:
        state = center.verified_state(obj, tickets)
        if state is None:
            rows.append({"id": obj["id"], "cells": [obj["id"], obj["name"], "Ошибка проверки", "-", "-", "-"]})
            continue
        rows.append({"id": obj["id"], "cells": [
            obj["id"], obj["name"], ("chip", state["status"]), state["index"],
            ("chip", state["level"]), state["open"]]})
    fill_table(panel_table, rows, "Объектов нет, добавьте их в разделе «Объекты»")
    if selected_id(panel_table) is None and len(objects) > 0:
        panel_table.selectRow(0)
    fill_card()


def on_panel_row(row, col, prev_row, prev_col):
    fill_card()


def fill_card():
    obj = None
    obj_id = selected_id(panel_table)
    if obj_id is not None:
        obj = people.find_by_id(objects, obj_id)
    clear_layout(card_chip_row)
    if obj is None:
        card_title.setText("Объект не выбран")
        card_address.setText("")
        fill_table(sensor_table, [])
        draw_info("", "Индекс состояния", "")
        set_message(info_check, "")
        return
    card_title.setText(obj["name"])
    card_address.setText(obj["kind"] + " · " + obj["address"] + " · помещений " + str(obj["rooms"]))
    state = center.verified_state(obj, tickets)
    if state is None:
        fill_table(sensor_table, [])
        draw_info("", "Индекс состояния", "")
        set_message(info_check, "Ошибка проверки: состояние датчиков или индекс не совпали с исходными данными.")
        return
    level = state["level"]
    card_chip_row.addWidget(make_chip(level, chip_level(level)))
    rows = []
    for kind, status in state["statuses"].items():
        value = obj["sensors"][kind]
        rows.append({"id": kind, "cells": [kind, sensors.value_text(kind, value), sensors.norm_range(kind),
                                           ("chip", status)]})
    fill_table(sensor_table, rows)
    mood = (str(len(obj["ratings"])) + " оценок · средняя " + str(round(people.average_rating(obj), 1)) +
            " · плохих " + str(round(people.bad_share(obj))) + "% · " + people.mood_level(obj))
    d, r, t = state["parts"]
    w1, w2, w3 = data.INDEX_WEIGHTS
    formula = (str(w1) + " × " + str(round(d, 1)) + " + " + str(w2) + " × " + str(round(r, 1)) +
               " + " + str(w3) + " × " + str(round(t, 1)))
    draw_info(mood, "Индекс состояния " + str(state["index"]), formula)
    set_message(info_check, "Проверено: статусы датчиков и индекс согласованы с показаниями и нормами.", True)


def fill_support():
    rows = []
    for t in people.tickets_with_status(tickets, {"новое"}):
        rows.append({"id": t["id"], "cells": [
            t["id"], object_name(t["object"]), t["category"], scale_text(t["scale"]), str(t["days"]) + " дн", t["text"]]})
    fill_table(support_table, rows, "Новых обращений нет")


def fill_queue():
    rows = []
    place = 1
    for t in center.center_queue(tickets):
        rows.append({"id": t["id"], "cells": [
            place, center.priority(t), object_name(t["object"]), t["category"], t["source"],
            scale_text(t["scale"]), str(t["days"]) + " дн", ("chip", t["status"]), ticket_text(t)]})
        place += 1
    fill_table(queue_table, rows, "Очередь пуста")
    fill_queue_hint()
    if advice_ticket is not None and advice_ticket != selected_id(queue_table):
        clear_advice()


def fill_queue_hint():
    t = people.find_by_id(tickets, selected_id(queue_table))
    if t is None:
        queue_hint.setText("")
        return
    text = "Выбрано: " + object_name(t["object"]) + ", " + t["category"]
    if t["service"] != "":
        text = text + " · служба: " + t["service"]
    queue_hint.setText(text)


def on_queue_row(row, col, prev_row, prev_col):
    fill_queue_hint()
    if advice_ticket is not None and advice_ticket != selected_id(queue_table):
        clear_advice()


def ask_advice():
    global advice_reply, advice_ticket
    if not authorized():
        close_session()
        return
    t = selected_queue_ticket()
    if t is None or advice_reply is not None:
        return
    obj = people.find_by_id(objects, t["object"])
    reply, error = ai_api.request_advice(advice_network, center.advice_facts(obj, t))
    advice_ticket = t["id"]
    advice_title.setText("Совет DeepSeek · " + object_name(t["object"]) + " · " + t["category"])
    advice_card.setVisible(True)
    if error:
        advice_text.setText(error)
        return
    advice_reply = reply
    advice_text.setText("Запрашиваем совет…")
    add_log("запрошен совет DeepSeek по обращению №" + str(t["id"]))


def on_advice_finished(reply):
    global advice_reply
    if reply is advice_reply:
        advice_reply = None
        answer, error = ai_api.read_explanation(reply)
        advice = None
        if not error:
            advice, error = ai_api.check_advice(answer)
        if error:
            advice_text.setText(error)
        else:
            show_advice(advice)
    reply.deleteLater()


def show_advice(advice):
    t = people.find_by_id(tickets, advice_ticket)
    lines = []
    if t is not None and t["service"] != "":
        lines.append("По правилам программы: служба «" + t["service"] + "».")
    lines.append(advice["summary"])
    for number, step in enumerate(advice["steps"], 1):
        lines.append(str(number) + ". " + step)
    advice_text.setText("\n\n".join(lines))


def clear_advice():
    global advice_reply, advice_ticket
    reply = advice_reply
    advice_reply = None
    advice_ticket = None
    if reply is not None:
        reply.abort()
    advice_card.setVisible(False)


def fill_rating():
    rows = []
    place = 1
    for obj in center.rating(objects, tickets):
        state = center.verified_state(obj, tickets)
        if state is None:
            rows.append({"id": obj["id"], "cells": ["-", obj["name"], "-", "-", "-", "-", "Ошибка проверки"]})
            continue
        d, r, t = state["parts"]
        rows.append({"id": obj["id"], "cells": [
            place, obj["name"], state["index"], round(d, 1), round(r, 1), round(t, 1),
            ("chip", state["level"])]})
        place += 1
    fill_table(rating_table, rows, "Объектов нет")


def fill_objects():
    query = search_field.text().strip().lower()
    rows = []
    for obj in objects:
        if query in obj["name"].lower() or query in obj["address"].lower():
            state = center.verified_state(obj, tickets)
            status = ("chip", state["status"]) if state is not None else "Ошибка проверки"
            rows.append({"id": obj["id"], "cells": [
                obj["id"], obj["name"], obj["kind"], obj["address"], obj["rooms"], status]})
    fill_table(objects_table, rows, "Ничего не найдено")
    found_label.setText("найдено " + str(len(rows)) + " из " + str(len(objects)))


def on_search(text):
    fill_objects()


def report_rows(stats):
    rows = [("День", day), ("Объектов", stats["objects"]), ("Датчиков всего", stats["sensors"]),
            ("Датчиков в норме", stats["normal"]), ("Датчиков с вниманием", stats["warning"]),
            ("Датчиков в аварии", stats["alarm"]), ("Датчиков неисправных", stats["fault"]),
            ("Средний индекс состояния", round(stats["index_avg"], 2))]
    if stats["best"] is not None:
        rows.append(("Лучший объект", stats["best"]["name"] + " (" + str(stats["best"]["index"]) + ")"))
        rows.append(("Худший объект", stats["worst"]["name"] + " (" + str(stats["worst"]["index"]) + ")"))
    rows.append(("Оценок жителей сегодня", stats["ratings"]))
    rows.append(("Средняя оценка", round(stats["rating_avg"], 2)))
    rows.append(("Объектов, где жители недовольны", stats["mood_bad"]))
    rows.append(("Обращений у поддержки", stats["new"]))
    rows.append(("Обращений в центре", stats["center"]))
    rows.append(("Обращений в работе", stats["work"]))
    rows.append(("Решено", stats["solved"]))
    rows.append(("Закрыто поддержкой", stats["closed"]))
    rows.append(("Средний приоритет в очереди", round(stats["priority_avg"], 2)))
    return rows


def pair_rows(pairs):
    rows = []
    for i in range(len(pairs)):
        rows.append({"id": i, "cells": [pairs[i][0], pairs[i][1]]})
    return rows


def fill_report():
    stats = center.calculate_statistics(objects, tickets)
    report_title.setText("Отчёт за день " + str(day))
    note = str(stats["warning"]) + " с вниманием, " + str(stats["alarm"]) + " в аварии"
    if stats["fault"] > 0:
        note = note + ", " + str(stats["fault"]) + " неисправны"
    set_kpi(report_kpi[0], str(stats["normal"]) + " из " + str(stats["sensors"]), note)
    best = ""
    best_text = "-"
    worst_text = "-"
    if stats["best"] is not None:
        best = "лучший " + str(stats["best"]["index"]) + ", худший " + str(stats["worst"]["index"])
        best_text = stats["best"]["name"] + " · " + str(stats["best"]["index"])
        worst_text = stats["worst"]["name"] + " · " + str(stats["worst"]["index"])
    set_kpi(report_kpi[1], str(round(stats["index_avg"], 2)), best)
    set_kpi(report_kpi[2], str(stats["ratings"]), "средняя " + str(round(stats["rating_avg"], 2)) + " из 5")
    set_kpi(report_kpi[3], str(round(stats["priority_avg"], 2)), "по очереди центра")
    fill_table(report_left, pair_rows([
        ("Объектов", stats["objects"]), ("Датчиков всего", stats["sensors"]), ("Лучший объект", best_text),
        ("Худший объект", worst_text), ("Объектов, где жители недовольны", stats["mood_bad"])]))
    fill_table(report_right, pair_rows([
        ("У поддержки", stats["new"]), ("В центре", stats["center"]), ("В работе", stats["work"]),
        ("Решено", stats["solved"]), ("Закрыто поддержкой", stats["closed"])]))


def fill_log():
    records = journal.read_last(LOG_SHOWN, LOG_SOURCES[log_filter.currentText()])
    rows = []
    for i in range(len(records)):
        item = records[i]
        rows.append({"id": i, "cells": [item["date"][:5] + " " + item["time"], ("chip", item["source"]),
                                        item["who"], item["text"]]})
    fill_table(log_table, rows, "Событий нет")


def on_log_filter(index):
    fill_log()


def report_csv_text():
    lines = ["Показатель;Значение"]
    for row in report_rows(center.calculate_statistics(objects, tickets)):
        lines.append(str(row[0]) + ";" + checks.safe_cell(row[1]))
    return "\n".join(lines) + "\n"


def send_report_mail():
    account = db.get_user(session_conn, session_actor) if session_conn is not None else None
    text = mail_ui.send_report(window, "отчёт центра за день " + str(day), report_csv_text(),
                               "отчёт-день-" + str(day) + ".csv", account["email"] if account is not None else "")
    if text != "":
        add_log(text)


def save_report():
    path, chosen = QFileDialog.getSaveFileName(window, "Сохранить отчёт", "отчёт-день-" + str(day) + ".csv", "Таблица CSV (*.csv)")
    if path == "":
        return
    try:
        with open(path, "w", encoding="utf-8-sig") as f:
            f.write(report_csv_text())
    except OSError:
        show_message("Отчёт не сохранён", "Закройте файл в другой программе или выберите другую папку.")
        return
    add_log("отчёт сохранён в файл " + path)


def fill_summary():
    stats = center.calculate_statistics(objects, tickets)
    set_kpi(kpi_alarm, str(stats["alarm"]), "датчиков за границей аварии", stats["alarm"] > 0)
    set_kpi(kpi_queue, str(stats["center"] + stats["work"]), "в центре и в работе")
    set_kpi(kpi_support, str(stats["new"]), "новых обращений жителей")
    set_kpi(kpi_index, str(round(stats["index_avg"], 1)), "от 0 до 100 по всем объектам")


def refresh_all():
    if not authorized():
        close_session()
        return
    fill_summary()
    fill_panel()
    fill_support()
    fill_queue()
    fill_rating()
    fill_report()
    refresh_nav()
    draw_day()
    storage.save(objects, tickets, day)


def handle_line(text):
    if not authorized():
        close_session()
        return
    if text.strip() == "синхронизация":
        send_sync()
        add_log("эмулятор запросил данные, отправили заново", "обмен")
        return
    source = "житель"
    if text.startswith("датчик"):
        source = "датчик"
    count = len(tickets)
    add_log(center.handle_event(text, objects, tickets), source)
    if len(tickets) > count:
        t = tickets[len(tickets) - 1]
        if t["source"] == "датчик":
            title = "Новая авария"
            if t["service"] == data.TECHNICIAN:
                title = "Датчик неисправен"
            show_toast(title, object_name(t["object"]) + " · " + t["category"] + " · " + t["service"])


def apply_reports():
    changed = False
    for ticket_id in repair.pending_ticket_ids(session_conn):
        t = people.find_by_id(tickets, ticket_id)
        if t is None or t["status"] != "в работе":
            continue
        report = repair.pending_of(session_conn, ticket_id)
        center.wait_review(t)
        answer(t)
        add_log("получен отчёт о ремонте по обращению №" + str(t["id"]) + ", ждёт проверки", "ремонт", report["worker"] + " (" + report["login"] + ")")
        show_toast("Мастер прислал отчёт", object_name(t["object"]) + " · " + t["category"] + " · " + report["worker"])
        changed = True
    return changed


def poll():
    if not authorized():
        close_session()
        return
    global done
    channel.beat(channel.CENTER_PULSE)
    lines = channel.read_lines(channel.INBOX)
    if len(lines) < done:
        done = 0
    changed = False
    while done < len(lines) and lines[done].endswith("\n"):
        handle_line(lines[done])
        done += 1
        changed = True
    if apply_reports():
        changed = True
    if changed:
        refresh_all()
    update_emulator_state()
    global request_revision
    revision = (session_conn.execute("PRAGMA data_version").fetchone()[0],session_conn.total_changes)
    if revision != request_revision:
        pages["Заявки жителей"].refresh_requests()
        refresh_nav()
        request_revision = revision


def support_ticket():
    t = people.find_by_id(tickets, selected_id(support_table))
    if t is None:
        show_message("Нет выбора", "Сначала выберите обращение в таблице.")
    return t


def support_forward():
    if not authorized():
        close_session()
        return
    t = support_ticket()
    if t is None:
        return
    people.forward(t)
    answer(t)
    add_log("поддержка передала обращение №" + str(t["id"]) + " в центр")
    refresh_all()


def support_close():
    if not authorized():
        close_session()
        return
    t = support_ticket()
    if t is None:
        return
    people.close(t)
    answer(t)
    add_log("поддержка закрыла обращение №" + str(t["id"]))
    refresh_all()


def selected_queue_ticket():
    t = people.find_by_id(tickets, selected_id(queue_table))
    if t is None:
        show_message("Нет выбора", "Сначала выберите обращение в таблице.")
    return t


def take_ticket():
    if not authorized():
        close_session()
        return
    t = selected_queue_ticket()
    if t is None:
        return
    if t["status"] == "в работе":
        show_message("Уже в работе", "Это обращение уже в работе.")
        return
    if t["status"] == "на проверке":
        show_message("Ждёт проверки", "Мастер уже прислал отчёт, проверьте его.")
        return
    center.take(t)
    answer(t)
    if t["service"] == "":
        add_log("обращение №" + str(t["id"]) + " взято в работу")
    else:
        add_log("обращение №" + str(t["id"]) + " взято в работу, вызвана служба (учебный вызов): " + t["service"])
    refresh_all()


def review_ticket():
    if not authorized():
        close_session()
        return
    t = selected_queue_ticket()
    if t is None:
        return
    apply_reports()
    report = repair.pending_of(session_conn, t["id"])
    if report is None:
        show_message("Отчёта пока нет", "Решённым обращение становится после приёмки отчёта мастера. "
                     "Возьмите обращение в работу и дождитесь фото до и после.")
        return
    title = object_name(t["object"]) + " · " + t["category"] + " · обращение №" + str(t["id"])
    decision, reason = review_ui.ask_decision(window, session_conn, report, title)
    if decision is not None:
        finish_review(t, report, decision == "принять", reason)


def finish_review(t, report, accept, reason):
    if not authorized():
        close_session()
        return
    error = repair.review(session_conn, session_actor, report["id"], accept, reason)
    if error:
        show_message("Отчёт не проверен", error)
        return
    if accept:
        center.solve(t, objects)
        if t["source"] == "датчик":
            channel.send(channel.COMMANDS, "ремонт;" + str(t["object"]) + ";" + t["category"])
        add_log("работа мастера принята, обращение №" + str(t["id"]) + " решено")
    else:
        center.send_back(t)
        add_log("отчёт по обращению №" + str(t["id"]) + " возвращён мастеру: " + reason)
    answer(t)
    refresh_all()


def next_day():
    if not authorized():
        close_session()
        return
    global day
    center.new_day(objects, tickets)
    day += 1
    channel.send(channel.COMMANDS, "день;" + str(day))
    add_log("начался новый день, оценки обнулены, дни ожидания +1")
    refresh_all()


def reset_all():
    if not authorized():
        close_session()
        return
    global objects, tickets, day
    if not ask("Начать с начала", "Вернуть начальные объекты и обращения? Сохранённые данные пропадут.", "Сбросить"):
        return
    original = [(obj["id"], obj["name"], obj["address"]) for obj in data.start_objects()]
    for obj in objects:
        if (obj["id"], obj["name"], obj["address"]) not in original:
            db.drop_alternative(session_conn, obj["id"])
    repair.drop_all(session_conn)
    clear_advice()
    storage.erase()
    objects = data.start_objects()
    tickets = data.start_tickets()
    day = 1
    for obj in objects:
        for kind in obj["sensors"]:
            center.check_sensor(obj, tickets, kind)
    send_sync()
    add_log("данные сброшены к начальным")
    refresh_all()
    fill_objects()


def open_emulator():
    if not authorized():
        close_session()
        return
    if channel.is_alive(channel.EMULATOR_PULSE):
        show_message("Эмулятор", "Эмулятор уже запущен.")
        return
    channel.open_program("emulator_app.py")


def open_cabinet():
    if not authorized():
        close_session()
        return False
    if to_cabinet_call is not None:
        to_cabinet_call()
        return True
    return False


def open_repair_window():
    if not authorized():
        close_session()
        return
    channel.open_program("cabinet_app.py")


def log_out():
    if logout_call is not None:
        logout_call()
    else:
        window.close()


def show_about():
    text = ("Индекс = 0.5 × датчики + 0.3 × жители + 0.2 × обращения. "
            "Приоритет = 0.5 × опасность + 0.3 × масштаб + 0.2 × дни ожидания (не больше 5). "
            "При аварии уровень объекта всегда «критично». Неисправный или зависший датчик зовёт техника КИПиА, "
            "авария зовёт профильную службу. Обращение решено, когда диспетчер принял отчёт мастера с фото до и после.")
    show_message("Центр управления ЖК и зданиями", text)


def read_form():
    name = d_name.text().strip()
    address = d_address.text().strip()
    rooms = d_rooms.text().strip()
    error = ""
    if name == "" or address == "":
        error = "Название и адрес не должны быть пустыми."
    elif ";" in name or ";" in address:
        error = "В названии и адресе нельзя использовать точку с запятой."
    elif not checks.is_int(rooms) or int(rooms) < 1 or int(rooms) > 5000:
        error = "Квартир или помещений: целое число от 1 до 5000."
    else:
        for obj in objects:
            if obj["name"].lower() == name.lower() and obj["id"] != dialog_id:
                error = "Объект с таким названием уже есть."
    set_message(d_error, error)
    if error != "":
        return None
    return {"name": name, "kind": d_kind.currentText(), "address": address, "rooms": int(rooms)}


def save_dialog():
    if not authorized():
        close_session()
        return
    form = read_form()
    if form is None:
        return
    if dialog_id is None:
        values = {}
        for kind in data.NORMS:
            values[kind] = sensors.normal_value(kind)
        obj = {"id": people.new_id(objects), "name": form["name"], "kind": form["kind"],
               "address": form["address"], "rooms": form["rooms"], "sensors": values,
               "ratings": [], "history": {}}
        objects.append(obj)
        add_log("добавлен объект " + obj["name"])
    else:
        obj = people.find_by_id(objects, dialog_id)
        obj["name"] = form["name"]
        obj["kind"] = form["kind"]
        obj["address"] = form["address"]
        obj["rooms"] = form["rooms"]
        add_log("изменён объект " + obj["name"])
    channel.send(channel.COMMANDS, center.object_line(obj))
    dialog.accept()
    refresh_all()
    fill_objects()


def delete_from_dialog():
    obj_id = dialog_id
    dialog.reject()
    delete_object(obj_id)


def open_dialog(obj_id):
    global dialog_id, dialog, d_name, d_kind, d_address, d_rooms, d_error
    dialog_id = obj_id
    title = "Новый объект"
    hint = "Объект появится в справочнике и в эмуляторе. Датчики стартуют в норме."
    if obj_id is not None:
        title = "Изменить объект"
        hint = "Изменения сразу уйдут в эмулятор."
    dialog = QDialog(window)
    dialog.setWindowTitle(title)
    dialog.setFixedWidth(520)
    lay = QVBoxLayout(dialog)
    lay.setContentsMargins(28, 28, 28, 28)
    lay.setSpacing(14)
    lay.addWidget(make_label(title, "h2"))
    lay.addWidget(make_label(hint, "muted"))
    d_name = make_field("Название")
    d_kind = QComboBox()
    d_kind.addItems(sorted(data.KINDS))
    d_kind.setCurrentText("ЖК")
    d_address = make_field("Адрес")
    d_rooms = make_field("Например 120")
    lay.addWidget(with_caption("Название", d_name))
    lay.addWidget(with_caption("Тип", d_kind))
    lay.addWidget(with_caption("Адрес", d_address))
    lay.addWidget(with_caption("Квартир или помещений", d_rooms))
    d_error = make_label("", "msg")
    lay.addWidget(d_error)
    row = QHBoxLayout()
    if obj_id is not None:
        row.addWidget(make_button("Удалить", "soft", delete_from_dialog))
    row.addStretch()
    row.addWidget(make_button("Отмена", "", dialog.reject))
    save = make_button("Сохранить изменения" if obj_id is not None else "Сохранить", "primary", save_dialog)
    save.setDefault(True)
    row.addWidget(save)
    lay.addLayout(row)
    if obj_id is not None:
        obj = people.find_by_id(objects, obj_id)
        d_name.setText(obj["name"])
        d_kind.setCurrentText(obj["kind"])
        d_address.setText(obj["address"])
        d_rooms.setText(str(obj["rooms"]))
    dialog.exec()


def add_dialog():
    open_dialog(None)


def edit_dialog():
    obj_id = selected_id(objects_table)
    if obj_id is None:
        show_message("Нет выбора", "Сначала выберите объект в таблице.")
        return
    open_dialog(obj_id)


def on_objects_double(row, col):
    edit_dialog()


def delete_selected():
    obj_id = selected_id(objects_table)
    if obj_id is None:
        show_message("Нет выбора", "Сначала выберите объект в таблице.")
        return
    delete_object(obj_id)


def delete_object(obj_id):
    if not authorized():
        close_session()
        return
    obj = people.find_by_id(objects, obj_id)
    if obj is None:
        return
    count = 0
    removed = []
    for t in tickets:
        if t["object"] == obj_id:
            count += 1
            removed.append(t["id"])
    text = ("Вместе с объектом удалятся все его обращения: " + str(count) + ". Эмулятор тоже уберёт этот объект. "
            "Отменить удаление нельзя.")
    if not ask("Удалить «" + obj["name"] + "»?", text, "Удалить"):
        return
    objects.remove(obj)
    for i in range(len(tickets) - 1, -1, -1):
        if tickets[i]["object"] == obj_id:
            del tickets[i]
    db.drop_alternative(session_conn, obj_id)
    repair.drop_reports(session_conn, removed)
    clear_advice()
    channel.send(channel.COMMANDS, "удалён;" + str(obj_id))
    add_log("удалён объект " + obj["name"])
    refresh_all()
    fill_objects()


def build_panel():
    global kpi_alarm, kpi_queue, kpi_support, kpi_index, panel_table, card_title, card_chip_row, card_address
    global sensor_table, info_mood, info_index, info_formula, info_check
    page, lay, head = make_page("Панель объектов", "Состояние объектов по датчикам и оценкам жителей. Сообщения от эмулятора приходят каждую секунду.")
    head.addWidget(make_button("Добавить объект", "soft", add_dialog))
    kpis = QHBoxLayout()
    kpis.setSpacing(16)
    kpi_alarm = make_kpi("Аварий сейчас", "датчиков за границей аварии")
    kpi_queue = make_kpi("Проблем в очереди", "в центре и в работе")
    kpi_support = make_kpi("Ждут поддержку", "новых обращений жителей")
    kpi_index = make_kpi("Средний индекс", "от 0 до 100 по всем объектам")
    for kpi in (kpi_alarm, kpi_queue, kpi_support, kpi_index):
        kpis.addWidget(kpi[0], 1)
    lay.addLayout(kpis)
    main = QHBoxLayout()
    main.setSpacing(24)
    table_card, tl = make_card()
    panel_table = make_table(["№", "Объект", "Датчики", "Индекс", "Уровень", "Открыто"], [40, 0, 120, 80, 140, 80])
    enable_sorting(panel_table)
    panel_table.horizontalHeaderItem(2).setTextAlignment(Qt.AlignmentFlag.AlignCenter)
    panel_table.currentCellChanged.connect(on_panel_row)
    tl.addWidget(panel_table)
    main.addWidget(table_card, 1, Qt.AlignmentFlag.AlignTop)
    side, sl = make_card()
    side.setFixedWidth(440)
    title_row = QHBoxLayout()
    card_title = make_label("", "h2")
    title_row.addWidget(card_title, 1)
    card_chip_row = QHBoxLayout()
    title_row.addLayout(card_chip_row)
    sl.addLayout(title_row)
    card_address = make_label("", "small")
    sl.addWidget(card_address)
    sensor_table = make_table(["", "", "", ""], [120, 80, 70, 0], header=False, row_height=40)
    sl.addWidget(sensor_table)
    info_mood = make_label("", "muted")
    info_index = make_label("", "cardtitle")
    info_formula = make_label("", "muted")
    info_check = make_label("", "msg")
    sl.addWidget(info_mood)
    sl.addWidget(info_index)
    sl.addWidget(info_formula)
    sl.addWidget(info_check)
    sl.addWidget(make_label("При аварии уровень всегда «критично», какой бы ни был индекс.", "small"))
    sl.addWidget(make_button("Показать в очереди", "soft", go_queue))
    sl.addStretch()
    main.addWidget(side, 0, Qt.AlignmentFlag.AlignTop)
    window.panel_layout = main
    window.arrange_panel()
    lay.addLayout(main)
    lay.addStretch()
    return page


def build_support():
    global support_table
    page, lay, head = make_page("Поддержка", "Новые обращения жителей. Настоящие проблемы передаём в центр, остальное закрываем.")
    card, cl = make_card()
    support_table = make_table(["№", "Объект", "Категория", "Кого касается", "Ждёт", "Текст обращения"], [50, 200, 130, 130, 80, 0])
    enable_sorting(support_table)
    cl.addWidget(support_table)
    lay.addWidget(card)
    row = QHBoxLayout()
    row.addWidget(make_button("Передать в центр", "primary", support_forward))
    row.addWidget(make_button("Закрыть", "", support_close))
    row.addStretch()
    lay.addLayout(row)
    lay.addWidget(make_label("Если такая проблема уже открыта, новое обращение не создаётся: жалобы одной категории по одному объекту собираются в одно.", "small"))
    lay.addStretch()
    return page


def build_queue():
    global queue_table, queue_hint, advice_card, advice_title, advice_text, advice_network
    page, lay, head = make_page("Очередь проблем", "Приоритет = 0.5 × опасность + 0.3 × масштаб + 0.2 × дни ожидания (не больше 5). Сверху то, что делать первым. Решённым становится после приёмки отчёта мастера.")
    card, cl = make_card()
    queue_table = make_table(["Место", "Приоритет", "Объект", "Категория", "Источник", "Масштаб", "Ждёт", "Статус", "Текст"],
                             [70, 100, 170, 120, 90, 100, 70, 145, 0])
    queue_table.currentCellChanged.connect(on_queue_row)
    enable_sorting(queue_table)
    cl.addWidget(queue_table)
    lay.addWidget(card)
    row = QHBoxLayout()
    row.addWidget(make_button("Проверить отчёт мастера", "primary", review_ticket))
    row.addWidget(make_button("Взять в работу", "", take_ticket))
    row.addWidget(make_button("Совет DeepSeek", "soft", ask_advice))
    queue_hint = make_label("", "muted")
    row.addWidget(queue_hint, 1)
    lay.addLayout(row)
    advice_card, al = make_card()
    advice_title = make_label("", "cardtitle")
    al.addWidget(advice_title)
    advice_text = make_label("", "")
    al.addWidget(advice_text)
    al.addWidget(make_label("Это подсказка, решение принимает диспетчер. Отправляются категория, показания и текст обращения; "
                            "название объекта и адрес не отправляются.", "small"))
    advice_card.setVisible(False)
    lay.addWidget(advice_card)
    advice_network = QNetworkAccessManager(page)
    advice_network.finished.connect(on_advice_finished)
    lay.addStretch()
    return page


def build_rating():
    global rating_table
    page, lay, head = make_page("Рейтинг объектов", "Сначала объекты без аварий, внутри по индексу. D датчики, R оценки жителей, T открытые обращения.")
    main = QHBoxLayout()
    main.setSpacing(24)
    card, cl = make_card()
    rating_table = make_table(["Место", "Объект", "Индекс", "D", "R", "T", "Уровень"], [70, 0, 90, 70, 70, 70, 170])
    enable_sorting(rating_table)
    cl.addWidget(rating_table)
    main.addWidget(card, 1)
    how, hl = make_card()
    how.setFixedWidth(380)
    hl.addWidget(make_label("Как считается индекс", "h2"))
    hl.addWidget(make_label("Индекс = 0.5 × D + 0.3 × R + 0.2 × T", "cardtitle"))
    for part, text in [("D · датчики", "норма 100, внимание 50, авария 0, среднее по датчикам"),
                       ("R · жители", "средняя оценка / 5 × 100"),
                       ("T · обращения", "100 минус 20 за каждое открытое")]:
        hl.addWidget(make_label(part, "small"))
        hl.addWidget(make_label(text, "muted"))
    for chip_text, rule in [("в порядке", "80 и выше"), ("есть замечания", "60-79"), ("плохо", "40-59"),
                            ("критично", "ниже 40 или есть авария")]:
        row = QHBoxLayout()
        row.addWidget(make_chip(chip_text, chip_level(chip_text)))
        row.addWidget(make_label(rule, "small"), 1)
        hl.addLayout(row)
    hl.addStretch()
    main.addWidget(how, 0, Qt.AlignmentFlag.AlignTop)
    lay.addLayout(main)
    lay.addStretch()
    return page


def build_objects():
    global search_field, found_label, objects_table
    page, lay, head = make_page("Объекты", "Справочник домов и зданий. Новый объект сразу появляется в эмуляторе с датчиками в норме.")
    head.addWidget(make_button("Добавить объект", "primary", add_dialog))
    search = QHBoxLayout()
    search_field = make_field("Поиск по названию и адресу")
    search_field.setFixedWidth(380)
    search_field.textChanged.connect(on_search)
    found_label = make_label("", "muted", False)
    search.addWidget(search_field)
    search.addWidget(found_label)
    search.addStretch()
    lay.addLayout(search)
    card, cl = make_card()
    objects_table = make_table(["№", "Название", "Тип", "Адрес", "Помещений", "Датчики"], [50, 0, 130, 220, 110, 130])
    enable_sorting(objects_table)
    objects_table.cellDoubleClicked.connect(on_objects_double)
    cl.addWidget(objects_table)
    lay.addWidget(card)
    row = QHBoxLayout()
    row.addWidget(make_button("Изменить выбранный", "", edit_dialog))
    row.addWidget(make_button("Удалить выбранный", "soft", delete_selected))
    row.addStretch()
    lay.addLayout(row)
    lay.addStretch()
    return page


def build_report():
    global report_title, report_kpi, report_left, report_right
    page, lay, head = make_page("Отчёт", "Итоги по всем объектам и обращениям. Обновляется вместе с данными.")
    report_title = page.findChild(QLabel, "h1")
    head.addWidget(make_button("Обновить", "", refresh_all))
    head.addWidget(make_button("Отправить на почту", "", send_report_mail))
    head.addWidget(make_button("Сохранить в CSV", "soft", save_report))
    kpis = QHBoxLayout()
    kpis.setSpacing(16)
    report_kpi = []
    for title in ["Датчиков в норме", "Средний индекс", "Оценок жителей", "Средний приоритет"]:
        kpi = make_kpi(title, "")
        report_kpi.append(kpi)
        kpis.addWidget(kpi[0], 1)
    lay.addLayout(kpis)
    two = QHBoxLayout()
    two.setSpacing(24)
    left, ll = make_card()
    ll.addWidget(make_label("Объекты и датчики", "h2"))
    report_left = make_table(["", ""], [0, 220], header=False, row_height=46)
    ll.addWidget(report_left)
    right, rl = make_card()
    rl.addWidget(make_label("Обращения", "h2"))
    report_right = make_table(["", ""], [0, 120], header=False, row_height=46)
    rl.addWidget(report_right)
    two.addWidget(left, 1)
    two.addWidget(right, 1)
    lay.addLayout(two)
    lay.addStretch()
    return page


def build_log():
    global log_filter, log_table
    page, lay, head = make_page("Журнал", "Кто и что сделал: датчики, жители, сотрудники. Хранится в файле данные/журнал.txt. Новое сверху.")
    log_filter = QComboBox()
    log_filter.addItems(LOG_FILTERS)
    log_filter.setFixedWidth(260)
    log_filter.currentIndexChanged.connect(on_log_filter)
    lay.addWidget(log_filter)
    card, cl = make_card()
    log_table = make_table(["Когда", "Откуда", "Кто", "Что сделано"], [125, 110, 210, 0], row_height=48)
    cl.addWidget(log_table)
    lay.addWidget(card)
    lay.addStretch()
    return page


def build_menu():
    global status_label
    bar = window.menuBar()
    bar.setNativeMenuBar(False)
    file_menu = bar.addMenu("Файл")
    add_action(file_menu, "Новый объект", "Ctrl+N", add_dialog)
    add_action(file_menu, "Новый день", "Ctrl+D", next_day)
    file_menu.addSeparator()
    add_action(file_menu, "Открыть эмулятор", "Ctrl+E", open_emulator)
    add_action(file_menu, "Экспертиза и расчёт", "Ctrl+K", open_cabinet)
    add_action(file_menu, "Окно мастера (новый вход)", "Ctrl+M", open_repair_window)
    file_menu.addSeparator()
    add_action(file_menu, "Выйти из аккаунта", "Ctrl+Q", log_out)
    objects_menu = bar.addMenu("Объекты")
    add_action(objects_menu, "Новый объект", "", add_dialog)
    add_action(objects_menu, "Изменить выбранный", "", edit_dialog)
    add_action(objects_menu, "Удалить выбранный", "", delete_selected)
    help_menu = bar.addMenu("Справка")
    add_action(help_menu, "О программе", "", show_about)
    help_menu.addSeparator()
    add_action(help_menu, "Отправить данные эмулятору", "", resend)
    add_action(help_menu, "Начать с начала", "", reset_all)
    status_label = make_label("", "status", False)
    status_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    status_label.setMinimumHeight(bar.sizeHint().height())
    bar.setCornerWidget(status_label)


def build_shell(open_forecast=None):
    global nav, content, day_title
    shell = QWidget()
    lay = QHBoxLayout(shell)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(0)
    side = QFrame()
    side.setObjectName("sidebar")
    side.setFixedWidth(248)
    sl = QVBoxLayout(side)
    sl.setContentsMargins(20, 20, 20, 16)
    sl.addWidget(make_label("Центр управления", "h2", False))
    sl.addWidget(make_label("ЖК и здания · диспетчер", "muted", False))
    if to_cabinet_call is not None:
        sl.addSpacing(12)
        sl.addWidget(make_button("Экспертиза и расчёт", "primary", open_cabinet))
    if open_forecast is not None:
        def show_forecast():
            if open_cabinet():
                open_forecast()
        sl.addSpacing(4)
        sl.addWidget(make_button("Прогноз и DeepSeek", "soft", show_forecast))
    sl.addSpacing(12)
    nav = QListWidget()
    nav.setObjectName("nav")
    nav.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    for name in PAGES:
        item = QListWidgetItem(name)
        item.setData(Qt.ItemDataRole.UserRole, name)
        nav.addItem(item)
    nav.currentRowChanged.connect(on_nav)
    sl.addWidget(nav, 1)
    day_card, dl = make_card()
    dl.setContentsMargins(16, 12, 16, 16)
    dl.setSpacing(8)
    day_title = make_label("День 1", "cardtitle")
    dl.addWidget(day_title)
    day_button = make_button("Новый день", "", next_day)
    day_button.setToolTip("Новый день обнуляет оценки и прибавляет день ожидания обращениям")
    dl.addWidget(day_button)
    day_card.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
    sl.addWidget(day_card)
    lay.addWidget(side)
    content = QStackedWidget()
    lay.addWidget(content, 1)
    pages["Панель"] = build_panel()
    pages["Поддержка"] = build_support()
    pages["Очередь проблем"] = build_queue()
    pages["Рейтинг"] = build_rating()
    pages["Объекты"] = build_objects()
    pages["Отчёт"] = build_report()
    pages["Журнал"] = build_log()
    pages["Заявки жителей"] = request_ui.build(session_conn,session_actor)
    for name in PAGES:
        holders[name] = scrolled(pages[name])
        content.addWidget(holders[name])
    return shell


def build_toast():
    global toast, toast_title, toast_text, toast_button, toast_timer
    toast = QFrame(window)
    toast.setObjectName("toast")
    lay = QHBoxLayout(toast)
    lay.setContentsMargins(20, 14, 20, 14)
    lay.setSpacing(16)
    lay.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)
    texts = QVBoxLayout()
    toast_title = make_label("", "cardtitle", False)
    toast_text = make_label("", "small", False)
    texts.addWidget(toast_title)
    texts.addWidget(toast_text)
    lay.addLayout(texts)
    toast_button = make_button("Открыть", "lemon", open_queue)
    lay.addWidget(toast_button)
    toast.hide()
    window.toast_box = toast
    toast_timer = QTimer()
    toast_timer.setSingleShot(True)
    toast_timer.timeout.connect(hide_toast)


def on_quit():
    channel.stop(channel.CENTER_PULSE)


def start(conn=None, actor_id=None, *, to_cabinet=None, open_forecast=None, logout=None, closed=None):
    global window, log_table, poll_timer, session_conn, session_actor, request_revision, done
    global to_cabinet_call, logout_call, closed_call
    if conn is None or not auth.allowed(conn,actor_id,"центр"):
        return None
    app = make_app()
    if channel.is_alive(channel.CENTER_PULSE):
        show_message("Центр управления", "Центр управления уже запущен.")
        return None
    session_conn, session_actor = conn, actor_id
    to_cabinet_call, logout_call, closed_call = to_cabinet, logout, closed
    request_revision = None
    restored = load_saved()
    log_table = None
    window = StaffWindow()
    window.setWindowTitle("Центр управления ЖК и зданиями")
    window.resize(1440, 900)
    window.setMinimumSize(1100, 680)
    build_menu()
    window.setCentralWidget(build_shell(open_forecast))
    build_toast()
    app.aboutToQuit.connect(on_quit)
    channel.clear(channel.INBOX)
    done = 0
    channel.restart_commands()
    channel.beat(channel.CENTER_PULSE)
    if restored:
        add_log("данные загружены из файла, день " + str(day))
    else:
        for obj in objects:
            for kind in obj["sensors"]:
                center.check_sensor(obj, tickets, kind)
        add_log("центр запущен, ждём сообщения от эмулятора")
    send_sync()
    apply_reports()
    refresh_all()
    fill_objects()
    fill_log()
    pages["Заявки жителей"].refresh_requests()
    show_page("Панель")
    update_emulator_state()
    poll_timer = QTimer()
    poll_timer.timeout.connect(poll)
    poll_timer.start(1000)
    return window


def authorized():
    return session_conn is not None and auth.allowed(session_conn,session_actor,"центр")


class StaffWindow(QMainWindow):
    def arrange_panel(self):
        if hasattr(self, "panel_layout"):
            direction = (QBoxLayout.Direction.LeftToRight if self.width() >= PANEL_SIDE_BY_SIDE_WIDTH
                         else QBoxLayout.Direction.TopToBottom)
            self.panel_layout.setDirection(direction)

    def arrange_toast(self):
        if hasattr(self, "toast_box"):
            box = self.toast_box
            box.move(self.width() - box.width() - 28, self.height() - box.height() - 28)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.arrange_panel()
        self.arrange_toast()

    def closeEvent(self,event):
        global window, session_conn, session_actor, to_cabinet_call, logout_call, closed_call
        if "poll_timer" in globals():
            poll_timer.stop()
        channel.stop(channel.CENTER_PULSE)
        clear_advice()
        notify = closed_call
        session_conn = None
        session_actor = None
        to_cabinet_call = None
        logout_call = None
        closed_call = None
        window = None
        event.accept()
        if notify is not None:
            notify(self)


def close_session():
    if window is not None:
        window.close()


def main():
    import cabinet_app
    cabinet_app.main()


if __name__ == "__main__":
    main()
