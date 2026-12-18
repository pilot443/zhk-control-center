import sys
import time
import random
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QMainWindow, QHBoxLayout, QVBoxLayout, QComboBox, QCheckBox, QPushButton, QButtonGroup,
                               QApplication)
import data
import sensors
import people
import channel
import checks
from qt_ui import (make_app, make_label, make_button, make_card, make_field, with_caption, make_page, scrolled,
                   make_table, set_message, fill_table, selected_id, add_action, show_message)

objects = []
answers = []
done = 0
first_line = ""
day = "?"
quiet = False
COMMENT_HINT = "При оценке 1 или 2 комментарий обязателен."
ANSWERS_SHOWN = 30

window = None


def box_values():
    values = []
    for obj in objects:
        values.append(str(obj["id"]) + " · " + obj["name"])
    return values


def object_from_box(box):
    text = box.currentText()
    if text == "":
        return None
    return people.find_by_id(objects, int(text.split(" · ")[0]))


def update_boxes():
    for box in (sensor_box, resident_box):
        keep = box.currentText()
        box.blockSignals(True)
        box.clear()
        box.addItems(box_values())
        if keep in box_values():
            box.setCurrentText(keep)
        box.blockSignals(False)
    fill_sensors()


def on_object_change(index):
    fill_sensors()


def add_answer(text):
    answers.insert(0, {"time": time.strftime("%H:%M"), "text": text})
    if len(answers) > 100:
        del answers[100]
    rows = []
    for i in range(min(len(answers), ANSWERS_SHOWN)):
        rows.append({"id": i, "cells": [answers[i]["time"], answers[i]["text"]]})
    fill_table(answers_table, rows, "Ответов пока нет")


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
    fill_table(sensor_table, rows, "Ждём данные от центра")
    if len(rows) > 0 and selected_id(sensor_table) is None:
        sensor_table.selectRow(0)
    update_value_label()


def on_sensor_row(row, col, prev_row, prev_col):
    update_value_label()


def update_value_label():
    kind = selected_id(sensor_table)
    text = "Новое показание"
    if kind is not None:
        text = "Новое показание · " + kind
    value_caption.setText(text)


def selected_sensor():
    obj = object_from_box(sensor_box)
    kind = selected_id(sensor_table)
    if obj is None or kind is None:
        show_message("Нет выбора", "Выберите объект и датчик в таблице.")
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
    text = value_field.text()
    if not checks.is_number(text):
        show_message("Ошибка", "Показание должно быть числом, например 21.5")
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
        show_message("Зависание", "У датчиков дыма и протечки зависание не проверяется: они подолгу присылают один и тот же 0.")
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
    if auto_box.isChecked() and len(objects) > 0:
        obj = random.choice(objects)
        kind = random.choice(list(obj["sensors"].keys()))
        if random.randint(1, 100) <= 8:
            obj["sensors"][kind] = sensors.random_failure(kind)
        else:
            obj["sensors"][kind] = sensors.drift(kind, obj["sensors"][kind])
        send_reading(obj, kind)
        fill_sensors()


def send_rating():
    obj = object_from_box(resident_box)
    if obj is None:
        show_message("Нет выбора", "Выберите объект.")
        return
    value = rating_group.checkedId()
    category = category_box.currentText()
    scale = data.SCALES[scale_box.currentText()]
    text = comment_field.text().strip().replace(";", ",")
    if value <= 2 and text == "":
        set_message(comment_error, "Опишите, что случилось: при оценке 1 или 2 комментарий обязателен.")
        comment_field.setFocus()
        return
    set_message(comment_error, "")
    line = "оценка;" + str(obj["id"]) + ";" + str(value) + ";" + category + ";" + str(scale) + ";" + text
    channel.send(channel.INBOX, line)
    comment_field.setText("")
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
    alive = channel.is_alive(channel.CENTER_PULSE)
    if alive:
        status_label.setText("центр на связи · день " + day)
    else:
        status_label.setText("центр не отвечает")
    status_label.setProperty("good", "true" if alive else "false")
    status_label.style().unpolish(status_label)
    status_label.style().polish(status_label)


def open_center():
    if channel.is_alive(channel.CENTER_PULSE):
        show_message("Центр", "Центр управления уже запущен.")
        return
    channel.open_program("center_app.py")


def show_about():
    show_message("Эмулятор датчиков и жителей",
                 "Учебный проект. Заменяет датчики на домах и приложение жителей. Показания и оценки уходят в центр "
                 "управления через папку «обмен», ответы центра показываются внизу. Кнопка «Неисправен» шлёт "
                 "невозможное показание (например, газ 110 %), «Завис» шлёт 12 одинаковых показаний подряд.")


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


def on_quit():
    channel.stop(channel.EMULATOR_PULSE)


def build_menu():
    bar = window.menuBar()
    file_menu = bar.addMenu("Файл")
    add_action(file_menu, "Открыть центр управления", "Ctrl+O", open_center)
    file_menu.addSeparator()
    add_action(file_menu, "Выход", "Ctrl+Q", window.close)
    help_menu = bar.addMenu("Справка")
    add_action(help_menu, "О программе", "", show_about)


def build_page():
    global sensor_box, sensor_table, value_caption, value_field, auto_box, answers_table, resident_box, rating_group
    global category_box, scale_box, comment_field, comment_error, status_label
    page, lay, head = make_page("Эмулятор", "Заменяет датчики на домах и приложение жителей. Сообщения уходят в центр через папку «обмен».")
    status_label = make_label("", "status", False)
    head.addWidget(status_label)
    head.addWidget(make_button("Открыть центр управления", "soft", open_center))
    main = QHBoxLayout()
    main.setSpacing(20)
    left = QVBoxLayout()
    left.setSpacing(20)
    sensors_card, sl = make_card()
    top = QHBoxLayout()
    top.addWidget(make_label("Датчики на объекте", "h2"), 1)
    auto_box = QCheckBox("Датчики живут сами")
    top.addWidget(auto_box)
    sl.addLayout(top)
    sensor_box = QComboBox()
    sensor_box.currentIndexChanged.connect(on_object_change)
    sl.addWidget(with_caption("Объект", sensor_box))
    sensor_table = make_table(["Датчик", "Показание", "Норма", "Статус"], [0, 110, 100, 130], row_height=40)
    sensor_table.currentCellChanged.connect(on_sensor_row)
    sl.addWidget(sensor_table)
    inputs = QHBoxLayout()
    value_field = make_field("Например 21.5")
    value_field.setFixedWidth(200)
    value_caption = make_label("Новое показание", "small", False)
    box = QVBoxLayout()
    box.addWidget(value_caption)
    box.addWidget(value_field)
    inputs.addLayout(box)
    inputs.addWidget(make_button("Отправить", "primary", send_typed), 0, Qt.AlignmentFlag.AlignBottom)
    inputs.addStretch()
    inputs.addWidget(make_button("Норма", "", set_normal), 0, Qt.AlignmentFlag.AlignBottom)
    inputs.addWidget(make_button("Внимание", "", set_warning), 0, Qt.AlignmentFlag.AlignBottom)
    inputs.addWidget(make_button("Авария", "soft", set_alarm), 0, Qt.AlignmentFlag.AlignBottom)
    sl.addLayout(inputs)
    extra = QHBoxLayout()
    extra.addStretch()
    extra.addWidget(make_button("Неисправен", "", set_fault))
    extra.addWidget(make_button("Завис", "", set_stuck))
    extra.addWidget(make_button("Отправить все показания", "ghost", send_all))
    sl.addLayout(extra)
    left.addWidget(sensors_card)
    answers_card, al = make_card()
    al.addWidget(make_label("Ответы центра", "cardtitle"))
    answers_table = make_table(["", ""], [80, 0], header=False, row_height=34)
    al.addWidget(answers_table)
    left.addWidget(answers_card)
    left.addStretch()
    main.addLayout(left, 1)
    right, rl = make_card()
    right.setFixedWidth(380)
    rl.addWidget(make_label("Житель", "h2"))
    rl.addWidget(make_label("Как в приложении жителя: оценка дня и жалоба.", "small"))
    resident_box = QComboBox()
    rl.addWidget(with_caption("Где живёте", resident_box))
    rl.addWidget(make_label("Как сегодня в доме", "small"))
    rating_row = QHBoxLayout()
    rating_group = QButtonGroup(right)
    for number in range(1, 6):
        button = QPushButton(str(number))
        button.setObjectName("rate")
        button.setCheckable(True)
        button.setMinimumHeight(44)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        rating_group.addButton(button, number)
        rating_row.addWidget(button)
        if number == 5:
            button.setChecked(True)
    rl.addLayout(rating_row)
    category_box = QComboBox()
    category_box.addItems(data.CATEGORIES)
    category_box.setCurrentText("другое")
    rl.addWidget(with_caption("Что не так", category_box))
    scale_box = QComboBox()
    scale_box.addItems(list(data.SCALES.keys()))
    rl.addWidget(with_caption("Кого касается", scale_box))
    comment_field = make_field("Что случилось")
    rl.addWidget(with_caption("Комментарий", comment_field))
    rl.addWidget(make_label(COMMENT_HINT, "small"))
    comment_error = make_label("", "msg")
    rl.addWidget(comment_error)
    rl.addStretch()
    rl.addWidget(make_button("Случайные жители, по 5 на объект", "", random_residents))
    rl.addWidget(make_button("Отправить оценку", "primary", send_rating))
    main.addWidget(right, 0, Qt.AlignmentFlag.AlignTop)
    lay.addLayout(main)
    lay.addStretch()
    return page


def start():
    global window, done, first_line, poll_timer, auto_timer
    app = make_app()
    if channel.is_alive(channel.EMULATOR_PULSE):
        show_message("Эмулятор", "Эмулятор уже запущен.")
        return None
    window = QMainWindow()
    window.setWindowTitle("Эмулятор датчиков и жителей")
    window.resize(1240, 1000)
    window.setMinimumSize(1100, 760)
    build_menu()
    window.setCentralWidget(scrolled(build_page()))
    app.aboutToQuit.connect(on_quit)
    lines = channel.read_lines(channel.COMMANDS)
    if len(lines) > 0:
        first_line = lines[0]
        done = len(lines)
    channel.send(channel.INBOX, "синхронизация")
    channel.beat(channel.EMULATOR_PULSE)
    update_boxes()
    add_answer("эмулятор запущен, просим данные у центра")
    update_center_state()
    poll_timer = QTimer()
    poll_timer.timeout.connect(poll)
    poll_timer.start(1000)
    auto_timer = QTimer()
    auto_timer.timeout.connect(auto_tick)
    auto_timer.start(2000)
    return window


def main():
    if start() is None:
        sys.exit()
    window.show()
    sys.exit(QApplication.instance().exec())


if __name__ == "__main__":
    main()
