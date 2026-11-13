import sys
import time
import tkinter as tk
from tkinter import messagebox, filedialog
import data
import sensors
import people
import center
import channel
import checks
import storage
import ui

objects = data.start_objects()
tickets = data.start_tickets()
day = 1
done = 0
toast_job = None
dialog_id = None
current_page = "Панель"
log_items = []
PAGES = ["Панель", "Поддержка", "Очередь проблем", "Рейтинг", "Объекты", "Отчёт", "Журнал"]
LOG_FILTERS = ["Все события", "Датчики", "Жители", "Действия центра"]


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


def add_log(text, source="центр"):
    log_items.insert(0, {"day": day, "time": time.strftime("%H:%M"), "source": source, "text": text})
    if len(log_items) > 300:
        del log_items[300]
    if "log_table" in globals():
        fill_log()


def answer(ticket):
    line = ("ответ;" + str(ticket["id"]) + ";" + str(ticket["object"]) + ";" + ticket["status"] +
            ";" + ticket["service"])
    channel.send(channel.COMMANDS, line)


def send_sync():
    for line in center.sync_lines(objects, day):
        channel.send(channel.COMMANDS, line)


def resend():
    send_sync()
    add_log("данные отправлены эмулятору заново")


def show_page(name):
    global current_page
    current_page = name
    pages[name].tkraise()
    ui.raise_widget(toast)
    refresh_nav()


def refresh_nav():
    stats = center.calculate_statistics(objects, tickets)
    queue_size = stats["center"] + stats["work"]
    badges = {"Поддержка": stats["new"], "Очередь проблем": queue_size}
    for name in PAGES:
        badge = ""
        if name in badges and badges[name] > 0:
            badge = str(badges[name])
        ui.nav_set(nav[name], name == current_page, badge)


def go_panel():
    show_page("Панель")


def go_support():
    show_page("Поддержка")


def go_queue():
    show_page("Очередь проблем")


def go_rating():
    show_page("Рейтинг")


def go_objects():
    show_page("Объекты")


def go_report():
    show_page("Отчёт")


def go_log():
    show_page("Журнал")


def open_queue(event=None):
    show_page("Очередь проблем")
    hide_toast()


def show_toast(title, text):
    global toast_job
    toast.title.config(text=title)
    toast.text.config(text=text)
    toast.place(relx=1.0, rely=1.0, x=-28, y=-28, anchor="se")
    ui.raise_widget(toast)
    if toast_job is not None:
        root.after_cancel(toast_job)
    toast_job = root.after(8000, hide_toast)


def hide_toast():
    global toast_job
    toast.place_forget()
    toast_job = None


def update_emulator_state():
    if channel.is_alive(channel.EMULATOR_PULSE):
        ui.dot_set(status_dot, ui.GREEN)
        status_label.config(text="эмулятор на связи")
    else:
        ui.dot_set(status_dot, ui.FAINT)
        status_label.config(text="эмулятор не запущен")


def draw_day():
    day_canvas.delete("all")
    ui.base(day_canvas, 0, 11, "День " + str(day), ui.CARD_T, ui.TEXT, "w")
    ui.paragraph(day_canvas, 0, 29.5, "Новый день обнуляет оценки и прибавляет день ожидания обращениям",
                 ui.SMALL, ui.MUTED, 175, 14.75)


def draw_info(mood, index_text, formula):
    info_canvas.delete("all")
    ui.base(info_canvas, 0, 27, "Жители сегодня", ui.CARD_T, ui.TEXT, "w")
    ui.base(info_canvas, 0, 46, mood, ui.TEXT13, ui.MUTED, "w")
    ui.base(info_canvas, 0, 73, index_text, ui.CARD_T, ui.TEXT, "w")
    ui.base(info_canvas, 0, 92, formula, ui.TEXT13, ui.MUTED, "w")
    ui.paragraph(info_canvas, 0, 110.5, "При аварии уровень всегда «критично», какой бы ни был индекс.",
                 ui.SMALL, ui.MUTED, 330, 15)


def fill_panel():
    rows = []
    for obj in objects:
        level = center.index_level(obj, tickets)
        rows.append({"id": obj["id"], "cells": [
            obj["id"], obj["name"], ("chip", sensors.object_status(obj)), center.object_index(obj, tickets),
            ("chip", level), people.open_count(tickets, obj["id"])]})
    ui.table_set(panel_table, rows, "Объектов нет, добавьте их в разделе «Объекты»")
    if ui.table_selected(panel_table) is None and len(objects) > 0:
        ui.table_select(panel_table, objects[0]["id"])
    fill_card()


def fill_card():
    obj = None
    obj_id = ui.table_selected(panel_table)
    if obj_id is not None:
        obj = people.find_by_id(objects, obj_id)
    if obj is None:
        card_title.config(text="Объект не выбран")
        card_address.config(text="")
        ui.set_chip(card_chip, "")
        ui.table_set(sensor_table, [])
        draw_info("", "Индекс состояния", "")
        return
    card_title.config(text=obj["name"])
    card_address.config(text=obj["kind"] + " · " + obj["address"] + " · помещений " + str(obj["rooms"]))
    ui.set_chip(card_chip, center.index_level(obj, tickets))
    rows = []
    for kind in obj["sensors"]:
        value = obj["sensors"][kind]
        rows.append({"id": kind, "cells": [kind, sensors.value_text(kind, value), sensors.norm_range(kind),
                                           ("chip", sensors.status_of(obj, kind))]})
    ui.table_set(sensor_table, rows)
    mood = (str(len(obj["ratings"])) + " оценок · средняя " + str(round(people.average_rating(obj), 1)) +
            " · плохих " + str(round(people.bad_share(obj))) + "% · " + people.mood_level(obj))
    d, r, t = center.index_parts(obj, tickets)
    w1, w2, w3 = data.INDEX_WEIGHTS
    formula = (str(w1) + " × " + str(round(d, 1)) + " + " + str(w2) + " × " + str(round(r, 1)) +
               " + " + str(w3) + " × " + str(round(t, 1)))
    draw_info(mood, "Индекс состояния " + str(center.object_index(obj, tickets)), formula)


def fill_support():
    rows = []
    for t in people.tickets_with_status(tickets, {"новое"}):
        rows.append({"id": t["id"], "cells": [
            t["id"], object_name(t["object"]), t["category"], scale_text(t["scale"]), str(t["days"]) + " дн",
            t["text"], ("buttons", [("Передать в центр", "outline"), ("Закрыть", "ghost")])]})
    ui.table_set(support_table, rows, "Новых обращений нет")


def fill_queue():
    rows = []
    place = 1
    for t in center.center_queue(tickets):
        rows.append({"id": t["id"], "cells": [
            place, ("accent", center.priority(t)), object_name(t["object"]), t["category"], t["source"],
            scale_text(t["scale"]), str(t["days"]) + " дн", ("chip", t["status"]), ticket_text(t)]})
        place += 1
    ui.table_set(queue_table, rows, "Очередь пуста")
    fill_queue_hint()


def fill_queue_hint():
    t = people.find_by_id(tickets, ui.table_selected(queue_table))
    if t is None:
        queue_hint.config(text="")
        return
    text = "Выбрано: " + object_name(t["object"]) + ", " + t["category"]
    if t["service"] != "":
        text = text + " · служба: " + t["service"]
    queue_hint.config(text=text)


def fill_rating():
    rows = []
    place = 1
    for obj in center.rating(objects, tickets):
        d, r, t = center.index_parts(obj, tickets)
        rows.append({"id": obj["id"], "cells": [
            place, obj["name"], obj["index"], round(d, 1), round(r, 1), round(t, 1),
            ("chip", center.index_level(obj, tickets))]})
        place += 1
    ui.table_set(rating_table, rows, "Объектов нет")


def fill_objects():
    query = ui.field_get(search_field).strip().lower()
    rows = []
    for obj in objects:
        if query in obj["name"].lower() or query in obj["address"].lower():
            rows.append({"id": obj["id"], "cells": [
                obj["id"], obj["name"], obj["kind"], obj["address"], obj["rooms"],
                ("chip", sensors.object_status(obj)), ("buttons", [("Изменить", "secondary")])]})
    ui.table_set(objects_table, rows, "Ничего не найдено")
    found_label.config(text="найдено " + str(len(rows)) + " из " + str(len(objects)))


def search_objects(event=None):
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
    report_page.head.itemconfigure("title", text="Отчёт за день " + str(day))
    note = str(stats["warning"]) + " с вниманием, " + str(stats["alarm"]) + " в аварии"
    if stats["fault"] > 0:
        note = note + ", " + str(stats["fault"]) + " неисправны"
    ui.kpi_set(report_kpi[0], str(stats["normal"]) + " из " + str(stats["sensors"]), note, False)
    best = ""
    if stats["best"] is not None:
        best = "лучший " + str(stats["best"]["index"]) + ", худший " + str(stats["worst"]["index"])
    ui.kpi_set(report_kpi[1], str(round(stats["index_avg"], 2)), best, False)
    ui.kpi_set(report_kpi[2], str(stats["ratings"]), "средняя " + str(round(stats["rating_avg"], 2)) + " из 5", False)
    ui.kpi_set(report_kpi[3], str(round(stats["priority_avg"], 2)), "по очереди центра", False)
    best_text = "-"
    worst_text = "-"
    if stats["best"] is not None:
        best_text = stats["best"]["name"] + " · " + str(stats["best"]["index"])
        worst_text = stats["worst"]["name"] + " · " + str(stats["worst"]["index"])
    ui.table_set(report_left, pair_rows([
        ("Объектов", stats["objects"]), ("Датчиков всего", stats["sensors"]), ("Лучший объект", best_text),
        ("Худший объект", worst_text), ("Объектов, где жители недовольны", stats["mood_bad"])]))
    ui.table_set(report_right, pair_rows([
        ("У поддержки", stats["new"]), ("В центре", stats["center"]), ("В работе", stats["work"]),
        ("Решено", stats["solved"]), ("Закрыто поддержкой", stats["closed"])]))


def fill_log():
    flt = ui.pills_value(log_pills)
    allowed = {"Все события": ["датчик", "житель", "центр", "обмен"], "Датчики": ["датчик"], "Жители": ["житель"],
               "Действия центра": ["центр", "обмен"]}[flt]
    rows = []
    for i in range(len(log_items)):
        item = log_items[i]
        if item["source"] in allowed:
            rows.append({"id": i, "cells": ["день " + str(item["day"]) + " · " + item["time"],
                                            ("chip", item["source"]), item["text"]]})
    ui.table_set(log_table, rows, "Событий нет")


def log_filter():
    fill_log()


def save_report(event=None):
    path = filedialog.asksaveasfilename(title="Сохранить отчёт", defaultextension=".csv",
                                        initialfile="отчёт-день-" + str(day) + ".csv",
                                        filetypes=[("Таблица CSV", "*.csv")])
    if path == "":
        return
    f = open(path, "w", encoding="utf-8-sig")
    f.write("Показатель;Значение\n")
    for row in report_rows(center.calculate_statistics(objects, tickets)):
        f.write(str(row[0]) + ";" + checks.safe_cell(row[1]) + "\n")
    f.close()
    add_log("отчёт сохранён в файл " + path)


def fill_summary():
    stats = center.calculate_statistics(objects, tickets)
    queue_size = stats["center"] + stats["work"]
    ui.kpi_set(kpi_alarm, str(stats["alarm"]), "датчиков за границей аварии", stats["alarm"] > 0)
    ui.kpi_set(kpi_queue, str(queue_size), "в центре и в работе", False)
    ui.kpi_set(kpi_support, str(stats["new"]), "новых обращений жителей", False)
    ui.kpi_set(kpi_index, str(round(stats["index_avg"], 1)), "от 0 до 100 по всем объектам", False)


def refresh_all():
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


def poll():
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
    if changed:
        refresh_all()
    update_emulator_state()
    root.after(1000, poll)


def support_button(row_id, label):
    t = people.find_by_id(tickets, row_id)
    if t is None:
        return
    if label == "Закрыть":
        people.close(t)
        answer(t)
        add_log("поддержка закрыла обращение №" + str(t["id"]))
    else:
        people.forward(t)
        answer(t)
        add_log("поддержка передала обращение №" + str(t["id"]) + " в центр")
    refresh_all()


def selected_queue_ticket():
    t = people.find_by_id(tickets, ui.table_selected(queue_table))
    if t is None:
        ui.message(root, "Нет выбора", "Сначала выберите обращение в таблице.")
    return t


def take_ticket():
    t = selected_queue_ticket()
    if t is None:
        return
    if t["status"] == "в работе":
        ui.message(root, "Уже в работе", "Это обращение уже в работе.")
        return
    center.take(t)
    answer(t)
    if t["service"] == "":
        add_log("обращение №" + str(t["id"]) + " взято в работу")
    else:
        add_log("обращение №" + str(t["id"]) + " взято в работу, вызвана служба (учебный вызов): " + t["service"])
    refresh_all()


def solve_ticket():
    t = selected_queue_ticket()
    if t is None:
        return
    center.solve(t, objects)
    answer(t)
    if t["source"] == "датчик":
        channel.send(channel.COMMANDS, "ремонт;" + str(t["object"]) + ";" + t["category"])
    add_log("обращение №" + str(t["id"]) + " решено")
    refresh_all()


def next_day(event=None):
    global day
    center.new_day(objects, tickets)
    day += 1
    channel.send(channel.COMMANDS, "день;" + str(day))
    add_log("начался новый день, оценки обнулены, дни ожидания +1")
    refresh_all()


def reset_all(event=None):
    global objects, tickets, day
    if not ui.confirm(root, "Начать с начала", "Вернуть начальные объекты и обращения? Сохранённые данные пропадут.", "Сбросить"):
        return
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


def quit_app(event=None):
    channel.stop(channel.CENTER_PULSE)
    root.destroy()


def open_emulator(event=None):
    if channel.is_alive(channel.EMULATOR_PULSE):
        ui.message(root, "Эмулятор", "Эмулятор уже запущен.")
        return
    channel.open_program("emulator_app.py")


def open_cabinet(event=None):
    storage.save(objects, tickets, day)
    if not channel.open_cabinet():
        ui.message(root, "Кабинет", "Для кабинета нужна библиотека PySide6. Установите её командой: pip install PySide6")


def show_about():
    text = ("Учебный проект. Индекс = 0.5 × датчики + 0.3 × жители + 0.2 × обращения. "
            "Приоритет = 0.5 × опасность + 0.3 × масштаб + 0.2 × дни ожидания (не больше 5). "
            "При аварии уровень объекта всегда «критично». Неисправный или зависший датчик зовёт техника КИПиА, "
            "авария зовёт профильную службу. Вызовы служб учебные.")
    ui.message(root, "Центр управления ЖК и зданиями", text)


def save_dialog(event=None):
    form = read_form(dialog_id)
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
    ui.dialog_cancel()
    refresh_all()
    fill_objects()


def read_form(skip_id):
    name = ui.field_get(d_name).strip()
    kind = ui.select_get(d_kind)
    address = ui.field_get(d_address).strip()
    rooms = ui.field_get(d_rooms).strip()
    error = ""
    if name == "" or address == "":
        error = "Название и адрес не должны быть пустыми."
    elif ";" in name or ";" in address:
        error = "В названии и адресе нельзя использовать точку с запятой."
    elif not checks.is_int(rooms) or int(rooms) < 1 or int(rooms) > 5000:
        error = "Квартир или помещений: целое число от 1 до 5000."
    else:
        for obj in objects:
            if obj["name"].lower() == name.lower() and obj["id"] != skip_id:
                error = "Объект с таким названием уже есть."
    d_error.config(text=error)
    ui.field_error(d_name, error != "" and (name == "" or error.startswith("Объект с таким")))
    if error != "":
        return None
    return {"name": name, "kind": kind, "address": address, "rooms": int(rooms)}


def open_dialog(obj_id):
    global dialog_id, d_name, d_kind, d_address, d_rooms, d_error
    if len(ui.dialogs) > 0:
        return
    dialog_id = obj_id
    title = "Новый объект"
    hint = "Объект появится в справочнике и в эмуляторе. Датчики стартуют в норме."
    if obj_id is not None:
        title = "Изменить объект"
        hint = "Изменения сразу уйдут в эмулятор."
    win = ui.dialog(root, 520)
    ui.dialog_title(win, title, hint)
    form = tk.Frame(win.inner, bg=ui.SURFACE)
    form.pack(fill="x", pady=(20, 0))
    ui.label(form, "Название", "small_m").pack(anchor="w", pady=(0, 8))
    d_name = ui.field(form)
    d_name.pack(fill="x")
    ui.label(form, "Тип", "small_m").pack(anchor="w", pady=(16, 8))
    d_kind = ui.select(form, sorted(data.KINDS))
    ui.select_set(d_kind, "ЖК")
    d_kind.pack(fill="x")
    ui.label(form, "Адрес", "small_m").pack(anchor="w", pady=(16, 8))
    d_address = ui.field(form)
    d_address.pack(fill="x")
    ui.label(form, "Квартир или помещений", "small_m").pack(anchor="w", pady=(16, 8))
    d_rooms = ui.field(form)
    d_rooms.pack(fill="x")
    d_error = ui.label(form, "", "error")
    d_error.pack(anchor="w", pady=(10, 0))
    row = tk.Frame(win.inner, bg=ui.SURFACE)
    row.pack(fill="x", pady=(16, 0))
    if obj_id is not None:
        ui.button(row, "Удалить", delete_from_dialog, "soft").pack(side="left")
        ui.button(row, "Сохранить изменения", save_dialog, "primary").pack(side="right")
    else:
        ui.button(row, "Сохранить", save_dialog, "primary").pack(side="right")
    ui.button(row, "Отмена", ui.dialog_cancel, "secondary").pack(side="right", padx=12)
    win.bind("<Return>", save_dialog)
    if obj_id is not None:
        obj = people.find_by_id(objects, obj_id)
        ui.field_set(d_name, obj["name"])
        ui.select_set(d_kind, obj["kind"])
        ui.field_set(d_address, obj["address"])
        ui.field_set(d_rooms, str(obj["rooms"]))
    ui.dialog_show(win)
    d_name.entry.focus_set()


def add_dialog(event=None):
    open_dialog(None)


def edit_dialog(event=None):
    obj_id = ui.table_selected(objects_table)
    if obj_id is None:
        ui.message(root, "Нет выбора", "Сначала выберите объект в таблице.")
        return
    open_dialog(obj_id)


def objects_button(row_id, label):
    open_dialog(row_id)


def delete_from_dialog():
    obj_id = dialog_id
    ui.dialog_cancel()
    delete_object(obj_id)


def delete_selected(event=None):
    obj_id = ui.table_selected(objects_table)
    if obj_id is None:
        ui.message(root, "Нет выбора", "Сначала выберите объект в таблице.")
        return
    delete_object(obj_id)


def delete_object(obj_id):
    obj = people.find_by_id(objects, obj_id)
    if obj is None:
        return
    count = 0
    for t in tickets:
        if t["object"] == obj_id:
            count += 1
    text = ("Вместе с объектом удалятся все его обращения: " + str(count) + ". Эмулятор тоже уберёт этот объект. "
            "Отменить удаление нельзя.")
    if not ui.confirm(root, "Удалить «" + obj["name"] + "»?", text, "Удалить"):
        return
    objects.remove(obj)
    for i in range(len(tickets) - 1, -1, -1):
        if tickets[i]["object"] == obj_id:
            del tickets[i]
    channel.send(channel.COMMANDS, "удалён;" + str(obj_id))
    add_log("удалён объект " + obj["name"])
    refresh_all()
    fill_objects()


def open_file_menu(anchor):
    ui.popup_menu(root, anchor, [
        ("Новый объект", "Ctrl+N", add_dialog), ("Новый день", "Ctrl+D", next_day), None,
        ("Открыть эмулятор", "Ctrl+E", open_emulator), ("Кабинет и экспертная оценка", "Ctrl+K", open_cabinet), None,
        ("Выход", "Alt+F4", quit_app)])


def open_objects_menu(anchor):
    ui.popup_menu(root, anchor, [
        ("Новый объект", "Ctrl+N", add_dialog), ("Изменить выбранный", "", edit_dialog),
        ("Удалить выбранный", "", delete_selected)])


def open_view_menu(anchor):
    ui.popup_menu(root, anchor, [
        ("Панель", "", go_panel), ("Поддержка", "", go_support), ("Очередь проблем", "", go_queue),
        ("Рейтинг", "", go_rating), ("Объекты", "", go_objects), ("Отчёт", "", go_report), ("Журнал", "", go_log)])


def open_help_menu(anchor):
    ui.popup_menu(root, anchor, [
        ("О программе", "", show_about), None, ("Отправить данные эмулятору", "", resend),
        ("Начать с начала", "", reset_all)])


ui.prepare()
root = tk.Tk()
if channel.is_alive(channel.CENTER_PULSE):
    root.withdraw()
    messagebox.showinfo("Центр управления", "Центр управления уже запущен.")
    sys.exit()
ui.setup(root)
restored = load_saved()
root.protocol("WM_DELETE_WINDOW", quit_app)
root.title("Центр управления ЖК и зданиями")
win_w = min(1440, root.winfo_screenwidth() - 40)
win_h = min(900, root.winfo_screenheight() - 90)
root.geometry(str(win_w) + "x" + str(win_h) + "+" + str((root.winfo_screenwidth() - win_w) // 2) + "+20")
root.minsize(1100, 680)

topbar = tk.Frame(root, bg=ui.SURFACE, height=40)
topbar.pack(side="top", fill="x")
topbar.pack_propagate(False)
tk.Frame(root, bg=ui.BORDER, height=1).pack(side="top", fill="x")
ui.logo(topbar, "ЖК", ui.ACCENT, ui.ON_ACCENT).pack(side="left", padx=(14, 10))
tk.Label(topbar, text="Центр управления ЖК и зданиями", font=ui.SMALL_M, fg=ui.TEXT, bg=ui.SURFACE).pack(side="left")
ui.menu_label(topbar, "Файл", open_file_menu).pack(side="left", padx=(24, 2))
ui.menu_label(topbar, "Объекты", open_objects_menu).pack(side="left", padx=2)
ui.menu_label(topbar, "Вид", open_view_menu).pack(side="left", padx=2)
ui.menu_label(topbar, "Справка", open_help_menu).pack(side="left", padx=2)
status_label = tk.Label(topbar, text="", font=ui.SMALL, fg=ui.MUTED, bg=ui.SURFACE)
status_label.pack(side="right", padx=(8, 20))
status_dot = ui.dot(topbar, ui.FAINT)
status_dot.pack(side="right")

shell = tk.Frame(root, bg=ui.CANVAS)
shell.pack(side="top", fill="both", expand=True)
sidebar = tk.Frame(shell, bg=ui.SURFACE, width=248)
sidebar.pack(side="left", fill="y")
sidebar.pack_propagate(False)
tk.Frame(shell, bg=ui.BORDER, width=1).pack(side="left", fill="y")

brand = ui.new_canvas(sidebar, 208, 30, ui.SURFACE)
brand.pack(anchor="w", padx=(32, 20), pady=(28, 0))
ui.base(brand, 0, 12, "Центр управления", ui.H2, ui.TEXT, "w")
ui.base(brand, 0, 30, "ЖК и здания · диспетчер", ui.SMALL, ui.MUTED, "w")
nav_box = tk.Frame(sidebar, bg=ui.SURFACE)
nav_box.pack(fill="x", padx=20, pady=(28, 0))
nav = {}
for name in PAGES:
    nav[name] = ui.nav_item(nav_box, name, show_page)
    nav[name].pack(fill="x", pady=(0, 4))

dispatcher = ui.new_canvas(sidebar, 224, 36, ui.SURFACE)
dispatcher.pack(side="bottom", anchor="w", padx=(24, 0), pady=(28, 24))
dispatcher.create_window(0, 0, window=ui.circle(dispatcher, 36, ui.ACCENT_CONTAINER, "АД", ui.ACCENT), anchor="nw")
ui.base(dispatcher, 48, 15, "Айгерим Д.", ui.BODY_M, ui.TEXT, "w")
ui.base(dispatcher, 48, 31.5, "диспетчер · смена до 20:00", ui.SMALL, ui.MUTED, "w")
day_card = ui.card(sidebar, 16, 16, ui.CANVAS, None, bg=ui.SURFACE)
day_card.configure(height=145)
day_card.pack(side="bottom", fill="x", padx=20)
day_canvas = ui.new_canvas(day_card.inner, 175, 63, ui.CANVAS)
day_canvas.pack(anchor="w")
ui.button(day_card.inner, "Новый день", next_day, "secondary").pack(fill="x", pady=(6, 0))

content = tk.Frame(shell, bg=ui.CANVAS)
content.pack(side="left", fill="both", expand=True)
content.grid_rowconfigure(0, weight=1)
content.grid_columnconfigure(0, weight=1)
pages = {}

panel_page = ui.page(content, "Панель объектов", "Состояние объектов по датчикам и оценкам жителей. Сообщения от эмулятора приходят каждую секунду.")
pages["Панель"] = panel_page
ui.button(panel_page.actions, "Добавить объект", add_dialog, "outline").pack()
kpi_row = tk.Frame(panel_page, bg=ui.CANVAS)
kpi_row.pack(fill="x", pady=(0, 24))
kpi_alarm = ui.kpi(kpi_row, "Аварий сейчас", "датчиков за границей аварии")
kpi_queue = ui.kpi(kpi_row, "Проблем в очереди", "в центре и в работе")
kpi_support = ui.kpi(kpi_row, "Ждут поддержку", "новых обращений жителей")
kpi_index = ui.kpi(kpi_row, "Средний индекс", "от 0 до 100 по всем объектам")
for k in (kpi_alarm, kpi_queue, kpi_support):
    k.pack(side="left", fill="x", expand=True, padx=(0, 16))
kpi_index.pack(side="left", fill="x", expand=True)
main_row = tk.Frame(panel_page, bg=ui.CANVAS)
main_row.pack(fill="both", expand=True)
side = ui.card(main_row, 20, 24)
side.configure(width=380)
side.pack(side="right", fill="y", padx=(24, 0))
side.pack_propagate(False)
table_card = ui.card(main_row, 20, 12)
table_card.pack(side="left", fill="both", expand=True)
panel_table = ui.table(table_card.inner, [("№", 28, "r", "muted"), ("Объект", 0, "l", "name"), ("Датчики", 92, "l"),
                                          ("Индекс", 56, "r", "bold"), ("Уровень", 128, "l"), ("Открыто", 60, "r")])
panel_table.pack(fill="both", expand=True)
panel_table.on_select = fill_card
head = tk.Frame(side.inner, bg=ui.SURFACE)
head.pack(fill="x")
card_title = ui.label(head, "", "h2")
card_title.pack(side="left")
card_chip = ui.chip(head, "")
card_chip.pack(side="right")
card_address = ui.label(side.inner, "", "small")
card_address.pack(anchor="w", pady=(2, 14))
sensor_table = ui.table(side.inner, [("", 100, "l"), ("", 64, "r", "name"), ("", 52, "r", "small"), ("", 0, "r")],
                        row_h=40, head_h=0, gap=10, pad=0, selectable=False)
sensor_table.body.configure(height=240)
sensor_table.pack(fill="x")
info_canvas = ui.new_canvas(side.inner, 330, 141, ui.SURFACE)
info_canvas.pack(fill="x")
ui.button(side.inner, "Показать в очереди", go_queue, "outline").pack(fill="x")

support_page = ui.page(content, "Поддержка", "Новые обращения жителей. Настоящие проблемы передаём в центр, остальное закрываем.")
pages["Поддержка"] = support_page
table_card = ui.card(support_page, 20, 12, auto="h")
table_card.pack(fill="x")
support_table = ui.table(table_card.inner, [("№", 28, "r", "muted"), ("Объект", 170, "l", "name"), ("Категория", 110, "l"),
                                            ("Кого касается", 110, "l"), ("Ждёт", 56, "r"),
                                            ("Текст обращения", 0, "l", "muted"), ("Действия", 250, "l")], row_h=64, fit=True)
support_table.pack(fill="x")
support_table.on_button = support_button
ui.label(support_page, "Если такая проблема уже открыта, новое обращение не создаётся: жалобы одной категории по одному объекту собираются в одно.", "small").pack(anchor="w", pady=(24, 0))

queue_page = ui.page(content, "Очередь проблем", "Приоритет = 0.5 × опасность + 0.3 × масштаб + 0.2 × дни ожидания (не больше 5). Сверху то, что делать первым.")
pages["Очередь проблем"] = queue_page
table_card = ui.card(queue_page, 20, 12, auto="h")
table_card.pack(fill="x")
queue_table = ui.table(table_card.inner, [("Место", 44, "r", "muted"), ("Приоритет", 76, "r"), ("Объект", 170, "l", "name"),
                                          ("Категория", 110, "l"), ("Источник", 84, "l"), ("Масштаб", 84, "l"),
                                          ("Ждёт", 52, "r"), ("Статус", 96, "l"), ("Текст", 0, "l", "muted")], row_h=52, fit=True)
queue_table.pack(fill="x")
queue_table.on_select = fill_queue_hint
actions = tk.Frame(queue_page, bg=ui.CANVAS)
actions.pack(fill="x", pady=(24, 0))
ui.button(actions, "Отметить решённой", solve_ticket, "primary").pack(side="left")
ui.button(actions, "Взять в работу", take_ticket, "secondary").pack(side="left", padx=12)
queue_hint = ui.label(actions, "", "muted")
queue_hint.pack(side="left")

rating_page = ui.page(content, "Рейтинг объектов", "Сначала объекты без аварий, внутри по индексу. D датчики, R оценки жителей, T открытые обращения.")
pages["Рейтинг"] = rating_page
rating_row = tk.Frame(rating_page, bg=ui.CANVAS)
rating_row.pack(fill="both", expand=True)
how = ui.card(rating_row, 20, 24, auto="h")
how.configure(width=380)
how.pack(side="right", anchor="n", padx=(24, 0))
table_card = ui.card(rating_row, 20, 12, auto="h")
table_card.pack(side="left", fill="x", expand=True, anchor="n")
rating_table = ui.table(table_card.inner, [("Место", 44, "r", "muted"), ("Объект", 0, "l", "name"), ("Индекс", 60, "r", "bold"),
                                           ("D", 48, "r"), ("R", 48, "r"), ("T", 40, "r"), ("Уровень", 128, "l")], row_h=52, fit=True)
rating_table.pack(fill="x")
rating_table.on_select = None
ui.label(how.inner, "Как считается индекс", "h2").pack(anchor="w")
formula = ui.label(how.inner, "Индекс = 0.5 × D + 0.3 × R + 0.2 × T", "card")
formula.config(fg=ui.ACCENT)
formula.pack(anchor="w", pady=(12, 0))
for part, text in [("D · датчики", "норма 100, внимание 50, авария 0, среднее по датчикам"),
                   ("R · жители", "средняя оценка / 5 × 100"),
                   ("T · обращения", "100 минус 20 за каждое открытое")]:
    ui.label(how.inner, part, "body_m").pack(anchor="w", pady=(12, 0))
    ui.label(how.inner, text, "small").pack(anchor="w")
for chip_text, rule in [("в порядке", "80 и выше"), ("есть замечания", "60-79"), ("плохо", "40-59"),
                        ("критично", "ниже 40 или есть авария")]:
    lv = tk.Frame(how.inner, bg=ui.SURFACE)
    lv.pack(fill="x", pady=(14, 0))
    ui.chip(lv, chip_text).pack(side="left")
    ui.label(lv, rule, "small").pack(side="left", padx=(12, 0))

objects_page = ui.page(content, "Объекты", "Справочник домов и зданий. Новый объект сразу появляется в эмуляторе с датчиками в норме.")
pages["Объекты"] = objects_page
ui.button(objects_page.actions, "Добавить объект", add_dialog, "primary").pack()
search_row = tk.Frame(objects_page, bg=ui.CANVAS)
search_row.pack(fill="x", pady=(0, 24))
search_field = ui.field(search_row, 380, True)
search_field.pack(side="left")
search_field.entry.bind("<KeyRelease>", search_objects)
found_label = ui.label(search_row, "", "muted")
found_label.pack(side="left", padx=(16, 0))
table_card = ui.card(objects_page, 20, 12, auto="h")
table_card.pack(fill="x")
objects_table = ui.table(table_card.inner, [("№", 28, "r", "muted"), ("Название", 0, "l", "name"), ("Тип", 120, "l"),
                                            ("Адрес", 200, "l", "muted"), ("Помещений", 96, "r"), ("Датчики", 92, "l"),
                                            ("", 112, "r")], row_h=56, fit=True)
objects_table.pack(fill="x")
objects_table.on_button = objects_button

report_page = ui.page(content, "Отчёт за день 1", "Итоги по всем объектам и обращениям. Обновляется вместе с данными.")
pages["Отчёт"] = report_page
ui.button(report_page.actions, "Сохранить в CSV", save_report, "outline").pack(side="right", padx=(12, 0))
ui.button(report_page.actions, "Обновить", refresh_all, "secondary").pack(side="right")
report_row = tk.Frame(report_page, bg=ui.CANVAS)
report_row.pack(fill="x", pady=(0, 24))
report_kpi = []
for i in range(4):
    k = ui.kpi(report_row, ["Датчиков в норме", "Средний индекс", "Оценок жителей", "Средний приоритет"][i], "")
    pad = (0, 16)
    if i == 3:
        pad = (0, 0)
    k.pack(side="left", fill="x", expand=True, padx=pad)
    report_kpi.append(k)
two = tk.Frame(report_page, bg=ui.CANVAS)
two.pack(fill="x")
left_card = ui.card(two, 20, 24, auto="h")
left_card.pack(side="left", fill="x", expand=True, padx=(0, 12))
ui.label(left_card.inner, "Объекты и датчики", "h2").pack(anchor="w", pady=(0, 8))
report_left = ui.table(left_card.inner, [("", 0, "l", "muted"), ("", 0, "r", "bold")], row_h=46, head_h=0, gap=12, pad=0, selectable=False)
report_left.body.configure(height=46 * 5)
report_left.pack(fill="x")
right_card = ui.card(two, 20, 24, auto="h")
right_card.pack(side="left", fill="x", expand=True, padx=(12, 0))
ui.label(right_card.inner, "Обращения", "h2").pack(anchor="w", pady=(0, 8))
report_right = ui.table(right_card.inner, [("", 0, "l", "muted"), ("", 0, "r", "bold")], row_h=46, head_h=0, gap=12, pad=0, selectable=False)
report_right.body.configure(height=46 * 5)
report_right.pack(fill="x")

log_page = ui.page(content, "Журнал", "Что пришло от эмулятора и что сделал центр. Новое сверху.")
pages["Журнал"] = log_page
log_pills = ui.pills(log_page, LOG_FILTERS, log_filter)
log_pills.pack(anchor="w", pady=(0, 24))
table_card = ui.card(log_page, 20, 12)
table_card.pack(fill="both", expand=True)
log_table = ui.table(table_card.inner, [("", 130, "l", "small"), ("", 90, "l"), ("", 0, "l")], row_h=48, head_h=0, selectable=False)
log_table.pack(fill="both", expand=True)

for name in PAGES:
    pages[name].grid(row=0, column=0, sticky="nsew")

toast = ui.make_toast(content, open_queue)

root.bind("<Control-n>", add_dialog)
root.bind("<Control-d>", next_day)
root.bind("<Control-e>", open_emulator)
root.bind("<Control-k>", open_cabinet)

channel.clear(channel.INBOX)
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
refresh_all()
fill_objects()
fill_log()
show_page("Панель")
update_emulator_state()
root.after(1000, poll)
root.mainloop()
