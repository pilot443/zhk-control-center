import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QLabel, QListWidget, QFileDialog

import journal
import people
import repair
import storage
from qt_ui import (make_page, make_card, make_label, make_button, make_field, with_caption, make_table, fill_table,
                   selected_id, set_message)

session_conn = None
session_user = None
works = []
objects = []
current_id = None
revision = None
picked = {"до": [], "после": []}


def build():
    global works_table, work_title, returned_note, previews, file_lists, comment_field, message, send_button
    page, layout, header = make_page("Мои работы", "Обращения, по которым вызвана служба. Снимите место до и после ремонта и отправьте на проверку.")
    header.addWidget(make_button("Обновить", "", reload))
    card, box = make_card()
    works_table = make_table(["№", "Объект", "Адрес", "Что случилось", "Отчёт"], [50, 190, 160, 0, 190])
    works_table.currentCellChanged.connect(on_work_row)
    box.addWidget(works_table)
    layout.addWidget(card)
    form, box = make_card()
    work_title = make_label("", "cardtitle")
    box.addWidget(work_title)
    returned_note = make_label("", "warn")
    returned_note.setVisible(False)
    box.addWidget(returned_note)
    columns = QHBoxLayout()
    columns.setSpacing(16)
    previews = {}
    file_lists = {}
    for stage in repair.STAGES:
        column = QVBoxLayout()
        column.addWidget(make_label("Фото или видео «" + stage + "»", "small"))
        previews[stage] = QLabel()
        previews[stage].setObjectName("preview")
        previews[stage].setFixedHeight(190)
        previews[stage].setAlignment(Qt.AlignmentFlag.AlignCenter)
        column.addWidget(previews[stage])
        file_lists[stage] = QListWidget()
        file_lists[stage].setObjectName("files")
        file_lists[stage].setFixedHeight(76)
        column.addWidget(file_lists[stage])
        columns.addLayout(column, 1)
    box.addLayout(columns)
    row = QHBoxLayout()
    row.addWidget(make_button("Добавить файлы «до»", "", pick_before))
    row.addWidget(make_button("Добавить файлы «после»", "", pick_after))
    row.addWidget(make_button("Очистить", "ghost", clear_files))
    row.addStretch()
    box.addLayout(row)
    comment_field = make_field("Например: заменили кран, течи нет")
    box.addWidget(with_caption("Что сделано", comment_field))
    message = make_label("", "msg")
    box.addWidget(message)
    row = QHBoxLayout()
    send_button = make_button("Отправить на проверку", "primary", on_send)
    row.addWidget(send_button)
    row.addStretch()
    box.addLayout(row)
    layout.addWidget(form)
    layout.addStretch()
    return page


def fill(user, conn):
    global session_user, session_conn
    if session_user is None or session_user["id"] != user["id"]:
        logout()
    session_user, session_conn = user, conn
    reload()


def report_text(ticket, report):
    if report is not None and report["status"] == "отправлен":
        return "на проверке"
    if report is not None and report["status"] == "возвращён" and ticket["status"] == "в работе":
        return "вернули на доработку"
    return "нужен отчёт"


def reload():
    global works, objects
    if session_user is None:
        return
    state = storage.load()
    objects = state["objects"] if state else []
    tickets = state["tickets"] if state else []
    works = [t for t in tickets if t["status"] in ("в работе", "на проверке")]
    rows = []
    for t in works:
        obj = people.find_by_id(objects, t["object"])
        name = obj["name"] if obj else "удалён"
        address = obj["address"] if obj else ""
        report = repair.latest_of(session_conn, t["id"])
        rows.append({"id": t["id"], "cells": [t["id"], name, address, t["category"] + ": " + t["text"], report_text(t, report)]})
    fill_table(works_table, rows, "Работ нет: диспетчер пока не взял обращения в работу")
    if selected_id(works_table) is None and len(works) > 0:
        works_table.selectRow(0)
    show_work()


def on_work_row(row, col, prev_row, prev_col):
    set_message(message, "")
    show_work()


def show_work():
    global current_id
    ticket = people.find_by_id(works, selected_id(works_table))
    new_id = ticket["id"] if ticket else None
    if new_id != current_id:
        current_id = new_id
        clear_files()
        comment_field.setText("")
    returned_note.setVisible(False)
    if ticket is None:
        work_title.setText("Выберите работу в таблице")
        send_button.setEnabled(False)
        return
    service = ticket["service"] or "без службы"
    work_title.setText("Обращение №" + str(ticket["id"]) + " · " + ticket["category"] + " · " + service)
    report = repair.latest_of(session_conn, ticket["id"])
    if report_text(ticket, report) == "вернули на доработку":
        returned_note.setText("Диспетчер вернул отчёт: " + report["review"])
        returned_note.setVisible(True)
    send_button.setEnabled(ticket["status"] == "в работе" and repair.pending_of(session_conn, ticket["id"]) is None)


def show_files():
    for stage in repair.STAGES:
        file_lists[stage].clear()
        file_lists[stage].addItems([os.path.basename(path) for path in picked[stage]])
        previews[stage].clear()
        previews[stage].setText("нет файлов" if not picked[stage] else "видео: откроется у диспетчера")
        for path in picked[stage]:
            image = QPixmap(path)
            if not image.isNull():
                previews[stage].setPixmap(image.scaled(360, 180, Qt.AspectRatioMode.KeepAspectRatio,
                                                       Qt.TransformationMode.SmoothTransformation))
                break


def pick(stage):
    masks = " ".join("*" + ending for ending in repair.PHOTO + repair.VIDEO)
    paths, chosen = QFileDialog.getOpenFileNames(works_table.window(), "Фото или видео «" + stage + "»", "",
                                                 "Фото и видео (" + masks + ")")
    for path in paths:
        if path not in picked[stage]:
            picked[stage].append(path)
    show_files()


def pick_before():
    pick("до")


def pick_after():
    pick("после")


def clear_files():
    for stage in repair.STAGES:
        picked[stage].clear()
    show_files()


def on_send():
    ticket = people.find_by_id(works, selected_id(works_table))
    if session_user is None or ticket is None:
        return
    error = repair.send_report(session_conn, session_user["id"], ticket, comment_field.text(), picked["до"], picked["после"])
    if error:
        set_message(message, error)
        return
    obj = people.find_by_id(objects, ticket["object"])
    name = obj["name"] if obj else "удалён"
    journal.write(journal.person(session_user), "ремонт",
                  "отправил отчёт по обращению №" + str(ticket["id"]) + " (" + name + ", " + ticket["category"] + "): " + comment_field.text())
    clear_files()
    comment_field.setText("")
    reload()
    set_message(message, "Отчёт отправлен. Диспетчер увидит его в центре.", True)


def poll():
    global revision
    if session_user is None:
        return
    current = session_conn.execute("PRAGMA data_version").fetchone()[0]
    if current != revision:
        revision = current
        reload()


def logout():
    global session_user, current_id, revision, works
    session_user = None
    current_id = None
    revision = None
    works = []
    works_table.setRowCount(0)
    comment_field.setText("")
    clear_files()
    set_message(message, "")
