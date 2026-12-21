import os

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QWidget

import auth
import db
import journal
import mailer
from qt_ui import make_label, make_button, make_field, with_caption, set_message

dialog = None
changed_login = ""
sent_text = ""
step = 0


def fit():
    dialog.layout().invalidate()
    dialog.layout().activate()
    dialog.resize(dialog.width(), dialog.layout().sizeHint().height())


def say(text, good=False):
    set_message(message, text, good)
    fit()


def show_step(number):
    global step
    step = number
    first_step.setVisible(number == 0)
    second_step.setVisible(number == 1)
    fit()


def mode_note():
    if mailer.smtp_settings() is None:
        return "Учебный режим: почтовый ящик не настроен, письма сохраняются файлами в папку данные/почта."
    return "Письма уходят через почтовый ящик из настроек программы."


def open_outbox():
    folder = mailer.outbox_folder()
    os.makedirs(folder, exist_ok=True)
    QDesktopServices.openUrl(QUrl.fromLocalFile(folder))


def reset_password(parent, conn, email=""):
    global dialog, changed_login, first_step, second_step, email_field, code_field, new_field, new2_field, message, info_label
    changed_login = ""
    dialog = QDialog(parent)
    dialog.setWindowTitle("Восстановление пароля")
    dialog.setFixedWidth(460)
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(28, 28, 28, 28)
    layout.setSpacing(12)
    layout.addWidget(make_label("Забыли пароль?", "h2"))
    first_step = QWidget()
    fl = QVBoxLayout(first_step)
    fl.setContentsMargins(0, 0, 0, 0)
    fl.setSpacing(12)
    fl.addWidget(make_label("Укажите почту аккаунта. На неё придёт код для смены пароля.", "muted"))
    email_field = make_field("имя@сайт.ру")
    email_field.setText(email)
    fl.addWidget(with_caption("Почта", email_field))
    fl.addWidget(make_button("Отправить код", "primary", lambda: send_code(conn)))
    second_step = QWidget()
    sl = QVBoxLayout(second_step)
    sl.setContentsMargins(0, 0, 0, 0)
    sl.setSpacing(12)
    info_label = make_label("", "muted")
    sl.addWidget(info_label)
    code_field = make_field("Шесть цифр из письма")
    new_field = make_field("Не короче 6 знаков, буквы и цифры", True)
    new2_field = make_field("Повторите пароль", True)
    sl.addWidget(with_caption("Код из письма", code_field))
    sl.addWidget(with_caption("Новый пароль", new_field))
    sl.addWidget(with_caption("Повторите пароль", new2_field))
    sl.addWidget(make_button("Сменить пароль", "primary", lambda: change(conn)))
    sl.addWidget(make_button("Отправить код ещё раз", "ghost", lambda: back_to_email()))
    layout.addWidget(first_step)
    layout.addWidget(second_step)
    message = make_label("", "msg")
    layout.addWidget(message)
    layout.addWidget(make_label(mode_note(), "small"))
    row = QHBoxLayout()
    if mailer.smtp_settings() is None:
        row.addWidget(make_button("Папка с письмами", "soft", open_outbox))
    row.addStretch()
    row.addWidget(make_button("Отмена", "", dialog.reject))
    layout.addLayout(row)
    show_step(0)
    dialog.exec()
    return changed_login


def back_to_email():
    say("")
    show_step(0)


def send_code(conn):
    row, code, error = auth.start_reset(conn, email_field.text())
    if error != "":
        say(error)
        return
    if row is not None:
        mode, text, path = mailer.send_reset_code(row, code)
        if mode == "error":
            say(text)
            return
        journal.write(journal.person(dict(row)), "вход", "запрошен код восстановления пароля, письмо " +
                      ("отправлено" if mode == "sent" else "сохранено в файл"))
    info_label.setText("Если такая почта зарегистрирована, на неё отправлено письмо с кодом. Код действует " +
                       str(auth.RESET_MINUTES) + " минут. Введите его и новый пароль.")
    say("")
    show_step(1)


def change(conn):
    global changed_login
    error = auth.finish_reset(conn, email_field.text(), code_field.text(), new_field.text(), new2_field.text())
    if error != "":
        say(error)
        return
    row = db.find_email(conn, email_field.text().strip())
    journal.write(journal.person(dict(row)), "вход", "пароль заменён по коду из письма")
    changed_login = row["login"]
    dialog.accept()


def send_report(parent, title, csv_text, file_name, default_to=""):
    global dialog, sent_text, to_field, message
    sent_text = ""
    dialog = QDialog(parent)
    dialog.setWindowTitle("Отправить отчёт на почту")
    dialog.setFixedWidth(460)
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(28, 28, 28, 28)
    layout.setSpacing(12)
    layout.addWidget(make_label("Отправить отчёт на почту", "h2"))
    layout.addWidget(make_label("Отчёт «" + title + "» уйдёт вложением в формате CSV.", "muted"))
    to_field = make_field("имя@сайт.ру")
    to_field.setText(default_to)
    layout.addWidget(with_caption("Адрес получателя", to_field))
    message = make_label("", "msg")
    layout.addWidget(message)
    layout.addWidget(make_label(mode_note(), "small"))
    row = QHBoxLayout()
    row.addWidget(make_button("Отправить", "primary", lambda: do_send(title, csv_text, file_name)))
    if mailer.smtp_settings() is None:
        folder_button = make_button("Папка с письмами", "soft", open_outbox)
        folder_button.setMinimumWidth(190)
        row.addWidget(folder_button)
    row.addStretch()
    row.addWidget(make_button("Закрыть", "", dialog.reject))
    layout.addLayout(row)
    dialog.exec()
    return sent_text


def do_send(title, csv_text, file_name):
    global sent_text
    mode, text, path = mailer.send_report(to_field.text(), title, csv_text, file_name)
    if mode == "error":
        say(text)
        return
    if mode == "saved":
        text = text + " " + os.path.basename(path)
    say(text, True)
    sent_text = ("отчёт «" + title + "» " + ("отправлен на " + to_field.text().strip() if mode == "sent" else "сохранён письмом в файл"))
