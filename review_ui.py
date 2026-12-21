from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QPixmap, QDesktopServices
from PySide6.QtWidgets import QDialog, QHBoxLayout, QVBoxLayout, QLabel, QListWidget

import repair
from qt_ui import make_label, make_button, make_field, with_caption, set_message

dialog = None
decision = None
files = {}
file_lists = {}


def ask_decision(parent, conn, report, title):
    global dialog, decision, reason_field, message
    decision = None
    dialog = QDialog(parent)
    dialog.setWindowTitle("Проверка ремонта")
    dialog.setMinimumWidth(820)
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(28, 28, 28, 28)
    layout.setSpacing(12)
    layout.addWidget(make_label(title, "h2"))
    layout.addWidget(make_label("Мастер: " + report["worker"] + " · отправлено " + report["created"], "small"))
    layout.addWidget(make_label("Что сделано: " + report["comment"]))
    columns = QHBoxLayout()
    columns.setSpacing(16)
    for stage in repair.STAGES:
        files[stage] = repair.files_of(conn, report["id"], stage)
        column = QVBoxLayout()
        column.addWidget(make_label("«" + stage.capitalize() + "»", "cardtitle"))
        preview = QLabel("видео: нажмите «Открыть»")
        preview.setObjectName("preview")
        preview.setFixedSize(374, 240)
        preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for item in files[stage]:
            image = QPixmap()
            if image.loadFromData(item["data"]):
                preview.setPixmap(image.scaled(374, 240, Qt.AspectRatioMode.KeepAspectRatio,
                                               Qt.TransformationMode.SmoothTransformation))
                break
        column.addWidget(preview)
        file_lists[stage] = QListWidget()
        file_lists[stage].setObjectName("files")
        file_lists[stage].setFixedHeight(76)
        file_lists[stage].addItems([item["name"] for item in files[stage]])
        file_lists[stage].setCurrentRow(0)
        column.addWidget(file_lists[stage])
        column.addWidget(make_button("Открыть «" + stage + "»", "", open_before if stage == "до" else open_after))
        columns.addLayout(column, 1)
    layout.addLayout(columns)
    reason_field = make_field("Если возвращаете: что доделать")
    layout.addWidget(with_caption("Ответ мастеру", reason_field))
    message = make_label("", "msg")
    layout.addWidget(message)
    row = QHBoxLayout()
    row.addWidget(make_button("Принять работу", "primary", accept))
    row.addWidget(make_button("Вернуть на доработку", "soft", send_back))
    row.addStretch()
    row.addWidget(make_button("Отмена", "", dialog.reject))
    layout.addLayout(row)
    dialog.exec()
    return decision, reason_field.text().strip()


def open_file(stage):
    row = file_lists[stage].currentRow()
    if 0 <= row < len(files[stage]):
        item = files[stage][row]
        QDesktopServices.openUrl(QUrl.fromLocalFile(repair.save_to_temp(item["name"], item["data"])))


def open_before():
    open_file("до")


def open_after():
    open_file("после")


def accept():
    global decision
    decision = "принять"
    dialog.accept()


def send_back():
    global decision
    if len(reason_field.text().strip()) < 5:
        set_message(message, "Напишите мастеру, что доделать.")
        return
    decision = "вернуть"
    dialog.accept()
