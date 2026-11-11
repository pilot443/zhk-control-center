import sys
import time
import tkinter as tk
from tkinter import messagebox
import random
import data
import sensors
import people
import channel
import checks
import ui

objects = []
answers = []
done = 0
first_line = ""
day = "?"
quiet = False
COMMENT_HINT = "При оценке 1 или 2 комментарий обязателен."


def box_values():
    values = []
    for obj in objects:
        values.append(str(obj["id"]) + " · " + obj["name"])
    return values


def object_from_box(box):
    text = ui.select_get(box)
    if text == "":
        return None
    return people.find_by_id(objects, int(text.split(" · ")[0]))


def update_boxes():
    for box in (sensor_box, resident_box):
        ui.select_values(box, box_values())
    fill_sensors()


def add_answer(text):
    answers.insert(0, {"time": time.strftime("%H:%M"), "text": text})
    if len(answers) > 100:
        del answers[100]
    rows = []
    for i in range(len(answers)):
        rows.append({"id": i, "cells": [answers[i]["time"], answers[i]["text"]]})
    ui.table_set(answers_table, rows, "Ответов пока нет")


def send_reading(obj, kind):
    line = "датчик;" + str(obj["id"]) + ";" + kind + ";" + str(obj["sensors"][kind])
    channel.send(channel.INBOX, line)


def fill_sensors():
    obj = object_from_box(sensor_box)
    rows = []
    if obj is not None:
        for kind in obj["sensors"]:
            value = obj["sensors"][kind]
            rows.append({"id": kind, "cells": [kind, sensors.value_text(kind, value), sensors.norm_range(kind),
                                               ("chip", sensors.sensor_status(kind, value))]})
    ui.table_set(sensor_table, rows, "Ждём данные от центра")
    if len(rows) > 0 and ui.table_selected(sensor_table) is None:
        ui.table_select(sensor_table, rows[0]["id"])
    update_value_label()


def update_value_label():
    kind = ui.table_selected(sensor_table)
    text = "Новое показание"
    if kind is not None:
        text = "Новое показание · " + kind
    value_label.config(text=text)


def selected_sensor():
    obj = object_from_box(sensor_box)
    kind = ui.table_selected(sensor_table)
    if obj is None or kind is None:
        ui.message(root, "Нет выбора", "Выберите объект и датчик в таблице.")
        return None, None
    return obj, kind


def apply_value(value):
    obj, kind = selected_sensor()
    if obj is None:
        return
    obj["sensors"][kind] = round(value, 1)
    send_reading(obj, kind)
    fill_sensors()


def send_typed():
    text = ui.field_get(value_field)
    if not checks.is_number(text):
        ui.message(root, "Ошибка", "Показание должно быть числом, например 21.5")
        return
    apply_value(checks.to_number(text))


def set_normal():
    obj, kind = selected_sensor()
    if obj is not None:
        apply_value(sensors.normal_value(kind))


def set_warning():
    obj, kind = selected_sensor()
    if obj is not None:
        apply_value(sensors.warning_value(kind))


def set_alarm():
    obj, kind = selected_sensor()
    if obj is not None:
        apply_value(sensors.alarm_value(kind))


def set_fault():
    obj, kind = selected_sensor()
    if obj is not None:
        apply_value(sensors.fault_value(kind))


def set_stuck():
    obj, kind = selected_sensor()
    if obj is None:
        return
    if sensors.is_binary(kind):
        ui.message(root, "Зависание", "У датчиков дыма и протечки зависание не проверяется: они подолгу присылают один и тот же 0.")
        return
    for i in range(data.STUCK_COUNT):
        send_reading(obj, kind)
    add_answer("датчик «" + kind + "» завис: отправлено " + str(data.STUCK_COUNT) + " одинаковых показаний")


def send_all():
    count = 0
    for obj in objects:
        for kind in obj["sensors"]:
            send_reading(obj, kind)
            count += 1
    add_answer("отправлено показаний: " + str(count))


def auto_tick():
    if auto_var.get() and len(objects) > 0:
        obj = random.choice(objects)
        kind = random.choice(list(obj["sensors"].keys()))
        if random.randint(1, 100) <= 8:
            obj["sensors"][kind] = sensors.random_failure(kind)
        else:
            obj["sensors"][kind] = sensors.drift(kind, obj["sensors"][kind])
        send_reading(obj, kind)
        fill_sensors()
    root.after(2000, auto_tick)


def send_rating():
    obj = object_from_box(resident_box)
    if obj is None:
        ui.message(root, "Нет выбора", "Выберите объект.")
        return
    value = rating_seg.value
    category = ui.select_get(category_box)
    scale = data.SCALES[ui.select_get(scale_box)]
    text = ui.field_get(comment_field).strip().replace(";", ",")
    if value <= 2 and text == "":
        comment_hint.config(text="Опишите, что случилось: при оценке 1 или 2 комментарий обязателен.", fg=ui.ACCENT)
        ui.field_error(comment_field, True)
        comment_field.entry.focus_set()
        return
    comment_hint.config(text=COMMENT_HINT, fg=ui.MUTED)
    ui.field_error(comment_field, False)
    line = "оценка;" + str(obj["id"]) + ";" + str(value) + ";" + category + ";" + str(scale) + ";" + text
    channel.send(channel.INBOX, line)
    ui.field_set(comment_field, "")
    add_answer("житель из «" + obj["name"] + "» поставил " + str(value))


def worst_sensor(obj):
    worst = None
    for kind in obj["sensors"]:
        status = sensors.sensor_status(kind, obj["sensors"][kind])
        if status == "авария":
            return kind
        if status == "внимание" and worst is None:
            worst = kind
    return worst


def random_residents():
    count = 0
    complaints = 0
    for obj in objects:
        status = sensors.object_status(obj)
        problem = worst_sensor(obj)
        for i in range(5):
            value = people.random_rating(status)
            category = "другое"
            text = ""
            scale = 1
            if value <= 2:
                if problem is None:
                    category = random.choice(data.CATEGORIES)
                else:
                    category = problem
                text = data.TEXTS[category]
                scale = random.choice([1, 3, 5])
                complaints += 1
            line = "оценка;" + str(obj["id"]) + ";" + str(value) + ";" + category + ";" + str(scale) + ";" + text
            channel.send(channel.INBOX, line)
            count += 1
    add_answer("жители отправили оценок: " + str(count) + ", из них жалоб: " + str(complaints))


def handle_command(text):
    global day, quiet
    parts = text.strip().split(";")
    if parts[0] == "сброс":
        objects.clear()
        quiet = True
        update_boxes()
        return
    if len(parts) < 2 or not checks.is_int(parts[1]):
        return
    if parts[0] == "значение" and len(parts) == 4:
        obj = people.find_by_id(objects, int(parts[1]))
        if obj is not None and parts[2] in obj["sensors"] and checks.is_number(parts[3]):
            obj["sensors"][parts[2]] = checks.to_number(parts[3])
    elif parts[0] == "ремонт" and len(parts) == 3:
        obj = people.find_by_id(objects, int(parts[1]))
        if obj is not None and parts[2] in obj["sensors"]:
            obj["sensors"][parts[2]] = sensors.normal_value(parts[2])
            send_reading(obj, parts[2])
            add_answer("бригада починила: " + obj["name"] + ", " + parts[2])
    elif parts[0] == "ответ" and len(parts) == 5:
        obj = people.find_by_id(objects, int(parts[2]))
        name = "удалён"
        if obj is not None:
            name = obj["name"]
        line = "обращение №" + parts[1] + " (" + name + "): " + parts[3]
        if parts[3] == "в работе" and parts[4] != "":
            line = line + ", вызвана служба (учебный вызов): " + parts[4]
        add_answer(line)
    elif parts[0] == "объект" and len(parts) == 4:
        obj = people.find_by_id(objects, int(parts[1]))
        if obj is None:
            values = {}
            for kind in data.NORMS:
                values[kind] = sensors.normal_value(kind)
            objects.append({"id": int(parts[1]), "name": parts[2], "kind": parts[3], "sensors": values, "ratings": []})
            if not quiet:
                add_answer("в центре появился объект " + parts[2])
        else:
            obj["name"] = parts[2]
            obj["kind"] = parts[3]
            add_answer("в центре изменили объект " + parts[2])
        update_boxes()
    elif parts[0] == "удалён" and len(parts) == 2:
        obj = people.find_by_id(objects, int(parts[1]))
        if obj is not None:
            objects.remove(obj)
            add_answer("в центре удалили объект " + obj["name"])
        update_boxes()
    elif parts[0] == "день" and len(parts) == 2:
        day = parts[1]
        if quiet:
            quiet = False
            add_answer("данные центра получены, день " + day)
        else:
            add_answer("в центре начался день " + day)


def update_center_state():
    if channel.is_alive(channel.CENTER_PULSE):
        ui.dot_set(status_dot, ui.GREEN)
        status_label.config(text="центр на связи · день " + day)
    else:
        ui.dot_set(status_dot, ui.FAINT)
        status_label.config(text="центр не отвечает")


def quit_app(event=None):
    channel.stop(channel.EMULATOR_PULSE)
    root.destroy()


def open_center(event=None):
    if channel.is_alive(channel.CENTER_PULSE):
        ui.message(root, "Центр", "Центр управления уже запущен.")
        return
    channel.open_program("center_app.py")


def show_about():
    ui.message(root, "Эмулятор датчиков и жителей",
               "Учебный проект. Заменяет датчики на домах и приложение жителей. Показания и оценки уходят в центр "
               "управления через папку «обмен», ответы центра показываются внизу. Кнопка «Неисправен» шлёт "
               "невозможное показание (газ −10), «Завис» шлёт 12 одинаковых показаний подряд.")


def open_file_menu(anchor):
    ui.popup_menu(root, anchor, [("Открыть центр управления", "Ctrl+O", open_center), None, ("Выход", "Alt+F4", quit_app)])


def open_help_menu(anchor):
    ui.popup_menu(root, anchor, [("О программе", "", show_about)])


def poll():
    global done, first_line
    channel.beat(channel.EMULATOR_PULSE)
    lines = channel.read_lines(channel.COMMANDS)
    if len(lines) > 0 and lines[0] != first_line:
        first_line = lines[0]
        done = 0
    if len(lines) < done:
        done = 0
    changed = False
    while done < len(lines) and lines[done].endswith("\n"):
        handle_command(lines[done])
        done += 1
        changed = True
    if changed:
        fill_sensors()
    update_center_state()
    root.after(1000, poll)


ui.prepare()
root = tk.Tk()
if channel.is_alive(channel.EMULATOR_PULSE):
    root.withdraw()
    messagebox.showinfo("Эмулятор", "Эмулятор уже запущен.")
    sys.exit()
ui.setup(root)
root.protocol("WM_DELETE_WINDOW", quit_app)
root.title("Эмулятор датчиков и жителей")
win_w = min(1240, root.winfo_screenwidth() - 40)
win_h = min(1000, root.winfo_screenheight() - 90)
root.geometry(str(win_w) + "x" + str(win_h) + "+" + str((root.winfo_screenwidth() - win_w) // 2 + 40) + "+20")
root.minsize(1100, 760)

topbar = tk.Frame(root, bg=ui.SURFACE, height=40)
topbar.pack(side="top", fill="x")
topbar.pack_propagate(False)
tk.Frame(root, bg=ui.BORDER, height=1).pack(side="top", fill="x")
ui.logo(topbar, "Э", ui.DARK, ui.LEMON).pack(side="left", padx=(14, 10))
tk.Label(topbar, text="Эмулятор датчиков и жителей", font=ui.SMALL_M, fg=ui.TEXT, bg=ui.SURFACE).pack(side="left")
ui.menu_label(topbar, "Файл", open_file_menu).pack(side="left", padx=(24, 2))
ui.menu_label(topbar, "Справка", open_help_menu).pack(side="left", padx=2)

body = tk.Frame(root, bg=ui.CANVAS, padx=32, pady=28)
body.pack(side="top", fill="both", expand=True)
head = ui.new_canvas(body, 100, 48, ui.CANVAS)
head.pack(fill="x", pady=(0, 16))
ui.base(head, 0, 22, "Эмулятор", ui.H1, ui.TEXT, "w")
ui.base(head, 0, 43, "Заменяет датчики на домах и приложение жителей. Сообщения уходят в центр через папку «обмен».", ui.TEXT13, ui.MUTED, "w")
head_actions = tk.Frame(head, bg=ui.CANVAS)
head.create_window(0, 0, window=head_actions, anchor="ne", tags="actions")
ui.button(head_actions, "Открыть центр управления", open_center, "outline").pack(side="right")
status_label = tk.Label(head_actions, text="центр не отвечает", font=ui.TEXT13, fg=ui.MUTED, bg=ui.CANVAS)
status_label.pack(side="right", padx=(0, 16))
status_dot = ui.dot(head_actions, ui.FAINT)
status_dot.pack(side="right", padx=(0, 8))
head.bind("<Configure>", ui.page_configure)

main = tk.Frame(body, bg=ui.CANVAS)
main.pack(fill="both", expand=True)
right = ui.card(main, 20, 22)
right.configure(width=380)
right.pack(side="right", fill="y", padx=(20, 0))
right.pack_propagate(False)
left = tk.Frame(main, bg=ui.CANVAS)
left.pack(side="left", fill="both", expand=True)

sensors_card = ui.card(left, 20, 22, auto="h")
sensors_card.pack(fill="x")
top_row = tk.Frame(sensors_card.inner, bg=ui.SURFACE)
top_row.pack(fill="x")
ui.label(top_row, "Датчики на объекте", "h2").pack(side="left")
auto_var = tk.BooleanVar(value=False)
ui.switch(top_row, "Датчики живут сами", auto_var).pack(side="right")
ui.label(sensors_card.inner, "Объект", "small_m").pack(anchor="w", pady=(16, 8))
sensor_box = ui.select(sensors_card.inner, [], command=fill_sensors)
sensor_box.pack(fill="x")
sensor_table = ui.table(sensors_card.inner, [("Датчик", 0, "l"), ("Показание", 96, "r", "name"), ("Норма", 84, "r", "small"),
                                              ("Статус", 96, "l")], row_h=40, head_h=34, radius=10)
sensor_table.body.configure(height=240)
sensor_table.pack(fill="x", pady=(16, 0))
sensor_table.on_select = update_value_label
input_row = tk.Frame(sensors_card.inner, bg=ui.SURFACE)
input_row.pack(fill="x", pady=(16, 0))
value_box = tk.Frame(input_row, bg=ui.SURFACE)
value_box.pack(side="left")
value_label = ui.label(value_box, "Новое показание", "small_m")
value_label.pack(anchor="w", pady=(0, 8))
value_field = ui.field(value_box, 200)
value_field.pack(anchor="w")
send_box = tk.Frame(input_row, bg=ui.SURFACE)
send_box.pack(side="left", padx=(12, 0), anchor="s")
ui.button(send_box, "Отправить", send_typed, "primary").pack()
preset_box = tk.Frame(input_row, bg=ui.SURFACE)
preset_box.pack(side="right", anchor="s")
ui.button(preset_box, "Авария", set_alarm, "soft").pack(side="right")
ui.button(preset_box, "Внимание", set_warning, "secondary").pack(side="right", padx=12)
ui.button(preset_box, "Норма", set_normal, "secondary").pack(side="right")
extra_row = tk.Frame(sensors_card.inner, bg=ui.SURFACE)
extra_row.pack(fill="x", pady=(12, 0))
ui.button(extra_row, "Отправить все показания", send_all, "ghost").pack(side="right")
ui.button(extra_row, "Завис", set_stuck, "secondary").pack(side="right", padx=(0, 12))
ui.button(extra_row, "Неисправен", set_fault, "secondary").pack(side="right", padx=(0, 12))

answers_card = ui.card(left, 20, 20)
answers_card.pack(fill="both", expand=True, pady=(20, 0))
ui.label(answers_card.inner, "Ответы центра", "card").pack(anchor="w", pady=(0, 4))
answers_table = ui.table(answers_card.inner, [("", 50, "l", "small"), ("", 0, "l")], row_h=34, head_h=0, gap=16, pad=0, selectable=False)
answers_table.pack(fill="both", expand=True)

ui.label(right.inner, "Житель", "h2").pack(anchor="w")
ui.label(right.inner, "Как в приложении жителя: оценка дня и жалоба.", "small").pack(anchor="w", pady=(4, 16))
ui.label(right.inner, "Где живёте", "small_m").pack(anchor="w", pady=(0, 8))
resident_box = ui.select(right.inner, [])
resident_box.pack(fill="x")
ui.label(right.inner, "Как сегодня в доме", "small_m").pack(anchor="w", pady=(16, 8))
rating_seg = ui.segments(right.inner, 5, 5)
rating_seg.pack(fill="x")
ui.label(right.inner, "Что не так", "small_m").pack(anchor="w", pady=(16, 8))
category_box = ui.select(right.inner, data.CATEGORIES)
ui.select_set(category_box, "другое")
category_box.pack(fill="x")
ui.label(right.inner, "Кого касается", "small_m").pack(anchor="w", pady=(16, 8))
scale_box = ui.select(right.inner, list(data.SCALES.keys()))
ui.select_set(scale_box, "квартира")
scale_box.pack(fill="x")
ui.label(right.inner, "Комментарий", "small_m").pack(anchor="w", pady=(16, 8))
comment_field = ui.field(right.inner)
comment_field.pack(fill="x")
comment_hint = ui.label(right.inner, COMMENT_HINT, "small")
comment_hint.config(wraplength=330)
comment_hint.pack(anchor="w", pady=(10, 0))
ui.button(right.inner, "Отправить оценку", send_rating, "primary").pack(side="bottom", fill="x")
ui.button(right.inner, "Случайные жители, по 5 на объект", random_residents, "secondary").pack(side="bottom", fill="x", pady=(0, 12))

root.bind("<Control-o>", open_center)

lines = channel.read_lines(channel.COMMANDS)
if len(lines) > 0:
    first_line = lines[0]
    done = len(lines)
channel.send(channel.INBOX, "синхронизация")
channel.beat(channel.EMULATOR_PULSE)
update_boxes()
add_answer("эмулятор запущен, просим данные у центра")
root.after(1000, poll)
root.after(2000, auto_tick)
root.mainloop()
