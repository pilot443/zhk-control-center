import html

from PySide6.QtCore import Qt, QDate
from PySide6.QtNetwork import QNetworkAccessManager
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QComboBox,
                               QDateEdit, QDialog, QTextBrowser, QScrollArea)
import ai_api
import checks
import data
import db
import housing
import journal
from qt_ui import (make_page, make_card, make_label, make_field, make_button, with_caption,
                   make_table, put_text, set_message)

session_conn = None
session_user = None
current_report = None
pending = None
request_status = ""
request_facts = None


def housing_fields():
    widget = QWidget()
    layout = QGridLayout(widget)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setHorizontalSpacing(12)
    layout.setVerticalSpacing(12)
    kind = QComboBox()
    kind.addItems(["Квартира", "Частный дом"])
    complex_name = make_field("Если есть")
    address = make_field("Город, улица, дом")
    apartment = make_field("Номер квартиры")
    fields = {"kind": kind, "complex": complex_name, "address": address, "apartment": apartment}
    layout.addWidget(with_caption("Тип жилья", kind), 0, 0)
    layout.addWidget(with_caption("ЖК", complex_name), 0, 1)
    layout.addWidget(with_caption("Адрес", address), 1, 0)
    layout.addWidget(with_caption("Квартира", apartment), 1, 1)

    def change_kind():
        flat = kind.currentText() == "Квартира"
        complex_name.setEnabled(flat)
        apartment.setEnabled(flat)
        if not flat:
            complex_name.clear()
            apartment.clear()
    kind.currentIndexChanged.connect(change_kind)
    return widget, fields


def housing_values(fields):
    return {"kind": fields["kind"].currentText(),
            "complex": fields["complex"].text(), "address": fields["address"].text(),
            "apartment": fields["apartment"].text()}


def build():
    global home_box, message, state_label, meter_kind, meter_value, meter_date, reading_table
    global sensor_kind, sensor_value, sensor_table, ai_button, ai_output, ai_key, network
    global requests_table
    page, layout, header = make_page("Моё жильё", "Показания счётчиков, состояние и рекомендации для вашей квартиры или дома.")
    ai_button = make_button("Разобрать состояние с DeepSeek", "primary", on_analyze)
    header.addWidget(ai_button)
    choice, choice_layout = make_card()
    row = QHBoxLayout()
    home_box = QComboBox()
    home_box.setMinimumWidth(300)
    home_box.currentIndexChanged.connect(refresh)
    row.addWidget(home_box, 1)
    row.addWidget(make_button("Добавить жильё", "", on_add_home))
    row.addWidget(make_button("Обновить", "", refresh))
    choice_layout.addLayout(row)
    state_label = make_label("", "cardtitle")
    state_label.setTextFormat(Qt.TextFormat.PlainText)
    choice_layout.addWidget(state_label)
    message = make_label("", "msg")
    choice_layout.addWidget(message)
    layout.addWidget(choice)

    meters, ml = make_card()
    ml.addWidget(make_label("Передать показания счётчика", "cardtitle"))
    row = QHBoxLayout()
    meter_kind = QComboBox()
    meter_kind.addItems(list(housing.METER_UNITS))
    meter_value = make_field("Накопительное показание")
    meter_date = QDateEdit(QDate.currentDate())
    meter_date.setDisplayFormat("dd.MM.yyyy")
    meter_date.setCalendarPopup(True)
    meter_date.setMaximumDate(QDate.currentDate())
    row.addWidget(with_caption("Ресурс", meter_kind))
    row.addWidget(with_caption("Показание на счётчике", meter_value), 1)
    row.addWidget(with_caption("Дата", meter_date))
    row.addWidget(make_button("Сохранить", "primary", on_save_reading), 0, Qt.AlignmentFlag.AlignBottom)
    ml.addLayout(row)
    buttons = QHBoxLayout()
    buttons.addWidget(make_button("Добавить счётчик", "", lambda: on_meter(False)))
    buttons.addWidget(make_button("Заменить выбранный", "", lambda: on_meter(True)))
    ml.addLayout(buttons)
    ml.addWidget(make_label("Первое показание задаёт начало истории. Расход - разница между последовательными показаниями.", "muted"))
    reading_table = make_table(["Ресурс", "Дата", "Показание", "Расход", "Дней"], [160, 110, 140, 160, 0])
    reading_table.setMinimumHeight(170)
    reading_table.setMaximumHeight(260)
    reading_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    ml.addWidget(reading_table)
    layout.addWidget(meters)

    sensors, sl = make_card()
    sl.addWidget(make_label("Состояние по показаниям датчиков", "cardtitle"))
    sl.addWidget(make_label("Ручные показания действуют 24 часа. Затем нужно измерить заново. Аварийное значение создаёт заявку диспетчеру.", "muted"))
    row = QHBoxLayout()
    sensor_kind = QComboBox()
    sensor_kind.addItems(list(data.NORMS))
    sensor_value = make_field("Значение")
    sensor_hint = make_label("", "muted")

    def update_hint():
        kind = sensor_kind.currentText()
        sensor_hint.setText("Единица: " + (data.UNITS[kind].strip() or "0 - нет, 1 - есть"))
    sensor_kind.currentTextChanged.connect(update_hint)
    update_hint()
    row.addWidget(sensor_kind)
    row.addWidget(sensor_value, 1)
    row.addWidget(sensor_hint)
    row.addWidget(make_button("Проверить и сохранить", "", on_save_sensor))
    sl.addLayout(row)
    sensor_table = make_table(["Датчик", "Значение", "Состояние", "Обновлено"], [150, 100, 150, 0])
    sensor_table.setMinimumHeight(150)
    sensor_table.setMaximumHeight(230)
    sensor_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    sl.addWidget(sensor_table)
    sl.addWidget(make_button("История измерений", "", on_sensor_history))
    layout.addWidget(sensors)

    advice, al = make_card()
    al.addWidget(make_label("Что проверить и что делать дальше", "cardtitle"))
    ai_output = QTextBrowser()
    ai_output.setMinimumHeight(260)
    ai_output.setPlainText("После ввода показаний здесь появятся проверенные замечания. Для разбора нажмите кнопку DeepSeek вверху.")
    al.addWidget(ai_output)
    ai_key = make_field("Ключ DeepSeek для текущего сеанса", True)
    al.addWidget(ai_key)
    al.addWidget(make_label("В DeepSeek передаются тип жилья и показания. Имя, адрес и номер квартиры остаются в приложении.", "muted"))
    layout.addWidget(advice)
    requests, rl = make_card()
    rl.addWidget(make_label("Мои заявки", "cardtitle"))
    rl.addWidget(make_label("Аварийные показания отправляются автоматически. Для других проблем создайте заявку.", "muted"))
    rl.addWidget(make_button("Сообщить о проблеме", "", on_request))
    requests_table = make_table(["№", "Категория", "Статус", "Проблема", "Ответ диспетчера"], [55,130,100,240,0])
    requests_table.setMinimumHeight(190)
    rl.addWidget(requests_table)
    layout.addWidget(requests)
    layout.addStretch()
    network = QNetworkAccessManager(page)
    network.finished.connect(on_finished)
    return page


def note(text):
    journal.write(journal.person(session_user), "житель", text)


def fill(user, conn):
    global session_conn, session_user
    changed_user = session_user is None or session_user["id"] != user["id"] or session_conn is not conn
    session_conn, session_user = conn, user
    if changed_user:
        clear_analysis()
        ai_key.clear()
        home_box.clear()
    keep = home_box.currentData()
    home_box.blockSignals(True)
    home_box.clear()
    for home in db.homes_of(conn, user["id"]):
        label = home["complex"] or home["kind"]
        label += " · " + home["address"]
        if home["apartment"]:
            label += " · кв. " + home["apartment"]
        home_box.addItem(label, home["id"])
    index = home_box.findData(keep)
    if index >= 0:
        home_box.setCurrentIndex(index)
    home_box.blockSignals(False)
    refresh()


def refresh():
    global current_report
    clear_analysis()
    reading_table.setRowCount(0)
    sensor_table.setRowCount(0)
    set_message(message, "")
    if session_user is None:
        return
    current_report = housing.report(session_conn, session_user["id"], home_box.currentData())
    ai_button.setEnabled(current_report is not None and current_report["status"] != "авария")
    requests_table.setRowCount(0)
    keep_meter = meter_kind.currentData()
    meter_kind.clear()
    if current_report is None:
        state_label.setText("Добавьте своё жильё, чтобы вести показания.")
        ai_output.clear()
        return
    state_label.setText("По последним введённым данным: " + current_report["status"])
    for meter in db.meters_of(session_conn,session_user["id"],home_box.currentData()):
        if meter["active"]:
            meter_kind.addItem(meter["name"], meter["id"])
            meter_kind.setItemData(meter_kind.count()-1,meter["kind"],Qt.ItemDataRole.UserRole+1)
    if meter_kind.findData(keep_meter) >= 0:
        meter_kind.setCurrentIndex(meter_kind.findData(keep_meter))
    for row,item in enumerate(housing.requests_of(session_conn,session_user["id"],home_box.currentData())):
        requests_table.insertRow(row)
        for col,key in enumerate(("id","category","status","message","response")):
            put_text(requests_table,row,col,str(item[key]))
    for row, item in enumerate(reversed(current_report["readings"])):
        reading_table.insertRow(row)
        unit = housing.METER_UNITS[item["kind"]]
        consumption = "Начало истории" if item["consumption"] is None else str(item["consumption"]) + " " + unit
        for col, value in enumerate([item["name"], item["date"], str(item["value"]) + " " + unit, consumption, item["days"] or "-"]):
            put_text(reading_table, row, col, str(value))
    for row, item in enumerate(current_report["sensors"]):
        sensor_table.insertRow(row)
        for col, value in enumerate([item["kind"], str(item["value"]) + data.UNITS[item["kind"]], (item["status"] + " · устарело" if item["stale"] else item["status"]), item["updated"]]):
            put_text(sensor_table, row, col, value)
    local = housing.local_advice(current_report)
    ai_output.setPlainText("\n\n".join(local))
    if current_report["status"] == "авария":
        set_message(message, "Есть аварийное показание. " + " ".join(local))
    else:
        set_message(message, "Проверено: расход рассчитан по разнице показаний, статусы сверены с нормами.", True)


def on_add_home():
    if session_user is None:
        return
    dialog = QDialog(home_box.window())
    dialog.setWindowTitle("Добавить жильё")
    dialog.resize(650, 320)
    layout = QVBoxLayout(dialog)
    widget, fields = housing_fields()
    layout.addWidget(widget)
    error_label = make_label("", "msg")
    layout.addWidget(error_label)

    def save():
        home_id, error = housing.add_home(session_conn, session_user["id"], housing_values(fields))
        if error:
            set_message(error_label, error)
            return
        note("добавил жильё")
        dialog.accept()
        fill(session_user, session_conn)
        home_box.setCurrentIndex(home_box.findData(home_id))
    layout.addWidget(make_button("Добавить", "primary", save))
    dialog.exec()


def on_save_reading():
    if session_user is None:
        return
    if not checks.is_number(meter_value.text()):
        set_message(message, "Введите числовое показание счётчика.")
        return
    error = housing.save_reading(session_conn, session_user["id"], home_box.currentData(),
                                 meter_kind.currentData(Qt.ItemDataRole.UserRole+1), checks.to_number(meter_value.text()),
                                 meter_date.date().toString("yyyy-MM-dd"), meter_kind.currentData())
    if error:
        set_message(message, error)
        return
    note("передал показание счётчика: " + meter_kind.currentText() + ", " + meter_value.text())
    meter_value.clear()
    refresh()


def on_save_sensor():
    if session_user is None:
        return
    if not checks.is_number(sensor_value.text()):
        set_message(message, "Введите числовое показание датчика.")
        return
    error = housing.save_sensor(session_conn, session_user["id"], home_box.currentData(),
                               sensor_kind.currentText(), checks.to_number(sensor_value.text()))
    if error:
        set_message(message, error)
        return
    note("ввёл показание датчика квартиры: " + sensor_kind.currentText() + " " + sensor_value.text())
    sensor_value.clear()
    refresh()


def on_analyze():
    global pending, request_status, request_facts
    if current_report is None or pending is not None:
        return
    refresh()
    if current_report is None or current_report["status"] == "авария":
        return
    request_status = current_report["status"]
    request_facts = housing.ai_facts(current_report)
    pending, error = ai_api.request_home_analysis(network, request_facts, ai_key.text())
    if error:
        set_message(message, error)
        show_widget(ai_key)
        ai_key.setFocus()
        return
    ai_button.setEnabled(False)
    set_message(message, "DeepSeek разбирает показания и следующие действия…")


def on_finished(reply):
    global pending
    if reply is pending:
        pending = None
        answer, error = ai_api.read_explanation(reply)
        result = None
        if not error:
            latest = housing.report(session_conn,session_user["id"],home_box.currentData()) if session_user else None
            if latest is None or housing.ai_facts(latest) != request_facts:
                refresh()
                error = "Показания изменились. Повторите разбор по новым данным."
            else:
                result, error = ai_api.check_home_analysis(answer, request_status)
        if error:
            set_message(message, error)
        else:
            summary = html.escape(result["summary"])
            actions = []
            for number, action in enumerate(result["actions"], 1):
                actions.append("<p>" + str(number) + ". " + html.escape(action) + "</p>")
            ai_output.setHtml('<style>p { font-size: 16px; margin: 0 0 14px 0; line-height: 140%; }</style>'
                              + "".join("<p>"+html.escape(line)+"</p>" for line in housing.local_advice(current_report))
                              + "<p><b>Пояснение DeepSeek</b></p><p>" + summary + "</p><p><b>Что сделать</b></p>" + "".join(actions))
            set_message(message, "Формат и статус проверены. Текст DeepSeek - дополнительное пояснение; причина требует проверки.", True)
            show_widget(ai_output)
        ai_button.setEnabled(current_report is not None and current_report["status"] != "авария")
    reply.deleteLater()


def show_widget(widget):
    parent = widget.parentWidget()
    while parent is not None and not isinstance(parent, QScrollArea):
        parent = parent.parentWidget()
    if parent is not None:
        parent.ensureWidgetVisible(widget)


def clear_analysis():
    global pending
    reply = pending
    pending = None
    if reply is not None:
        reply.abort()


def logout():
    global session_user, current_report
    clear_analysis()
    session_user = None
    current_report = None
    home_box.clear()
    reading_table.setRowCount(0)
    sensor_table.setRowCount(0)
    requests_table.setRowCount(0)
    ai_output.clear()
    ai_key.clear()
    ai_button.setEnabled(False)
    meter_value.clear()
    sensor_value.clear()


def on_meter(replace):
    if not session_user or current_report is None:
        return
    dialog = QDialog(home_box.window())
    dialog.setWindowTitle("Заменить счётчик" if replace else "Добавить счётчик")
    layout = QVBoxLayout(dialog)
    kind = QComboBox()
    kind.addItems(list(housing.METER_UNITS))
    if replace:
        kind.setCurrentText(meter_kind.currentData(Qt.ItemDataRole.UserRole+1) or "")
        kind.setEnabled(False)
    name = make_field("Название, например: Вода на кухне")
    serial = make_field("Заводской номер, если известен")
    for widget in (kind,name,serial):
        layout.addWidget(widget)
    layout.addWidget(make_label("Новый прибор начинает отдельную историю. Старые показания сохраняются.", "muted"))
    error_label = make_label("","msg")
    layout.addWidget(error_label)
    def save():
        meter_id,error = housing.add_meter(session_conn,session_user["id"],home_box.currentData(),
                                            kind.currentText(),name.text(),serial.text(),
                                            meter_kind.currentData() if replace else None)
        if error:
            set_message(error_label,error)
            return
        note(("заменил счётчик: " if replace else "добавил счётчик: ") + kind.currentText())
        dialog.accept()
        refresh()
        meter_kind.setCurrentIndex(meter_kind.findData(meter_id))
    layout.addWidget(make_button("Сохранить","primary",save))
    dialog.exec()


def on_sensor_history():
    if not session_user:
        return
    dialog = QDialog(home_box.window())
    dialog.setWindowTitle("История измерений · последние 200")
    dialog.resize(780,500)
    layout = QVBoxLayout(dialog)
    table = make_table(["Датчик","Значение","Время","Источник"], [150,110,190,0])
    for row,item in enumerate(db.sensor_history(session_conn,session_user["id"],home_box.currentData())):
        table.insertRow(row)
        for col,key in enumerate(("kind","value","updated","source")):
            put_text(table,row,col,str(item[key]))
    layout.addWidget(table)
    dialog.exec()


def on_request():
    if not session_user or current_report is None:
        return
    dialog = QDialog(home_box.window())
    dialog.setWindowTitle("Сообщить о проблеме")
    dialog.resize(600,300)
    layout = QVBoxLayout(dialog)
    kind = QComboBox()
    kind.addItems(list(data.NORMS))
    description = make_field("Что случилось и когда")
    error_label = make_label("","msg")
    for widget in (kind,description,error_label):
        layout.addWidget(widget)
    def save():
        error = housing.create_request(session_conn,session_user["id"],home_box.currentData(),
                                        kind.currentText(),description.text())
        if error:
            set_message(error_label,error)
            return
        note("отправил заявку: " + kind.currentText() + ", " + description.text())
        dialog.accept()
        refresh()
        set_message(message,"Заявка отправлена диспетчеру.",True)
    layout.addWidget(make_button("Отправить","primary",save))
    dialog.exec()
