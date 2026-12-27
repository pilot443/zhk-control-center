import base64
import email
import email.policy
import os
import re
import socketserver
import sqlite3
import sys
import tempfile
import threading

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for name in ["ZHK_SMTP_HOST", "ZHK_SMTP_PORT", "ZHK_SMTP_USER", "ZHK_SMTP_PASSWORD", "ZHK_SMTP_FROM", "ZHK_SMTP_SECURITY"]:
    os.environ.pop(name, None)

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QPushButton

import auth
import channel
import db
import journal
import mail_ui
import mailer
import storage
import cabinet_app as c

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


folder = tempfile.mkdtemp(prefix="mail_")
storage.FOLDER = folder
storage.FILE = os.path.join(folder, "center.db")
journal.FILE = os.path.join(folder, "журнал.txt")
channel.FOLDER = os.path.join(folder, "обмен")
channel.INBOX = os.path.join(channel.FOLDER, "входящие.txt")
channel.COMMANDS = os.path.join(channel.FOLDER, "команды.txt")
channel.CENTER_PULSE = os.path.join(channel.FOLDER, "пульс-центр.txt")
channel.EMULATOR_PULSE = os.path.join(channel.FOLDER, "пульс-эмулятор.txt")
mailer.OUTBOX = os.path.join(folder, "почта")
auth.RESET_PAUSE = 0


class Handler(socketserver.StreamRequestHandler):
    def reply(self, text):
        self.wfile.write(text.encode("utf-8") + b"\r\n")

    def handle(self):
        server = self.server
        self.reply("220 test")
        while True:
            line = self.rfile.readline()
            if not line:
                return
            text = line.decode("utf-8", "replace").strip()
            word = text.upper()
            if word.startswith("EHLO"):
                self.reply("250-test")
                self.reply("250 AUTH PLAIN" if server.user else "250 OK")
            elif word.startswith("AUTH PLAIN"):
                parts = base64.b64decode(text.split()[2]).split(b"\0")
                self.reply("235 ok" if parts[1:] == [server.user, server.password] else "535 bad login")
            elif word.startswith("MAIL FROM"):
                self.reply("250 ok")
            elif word.startswith("RCPT TO"):
                address = text[text.index("<") + 1:text.index(">")]
                if address in server.refuse:
                    self.reply("550 no such user")
                else:
                    self.reply("250 ok")
            elif word == "DATA":
                self.reply("354 go")
                lines = []
                while True:
                    part = self.rfile.readline()
                    if part == b".\r\n" or not part:
                        break
                    lines.append(part)
                server.messages.append(b"".join(lines))
                self.reply("250 queued")
            elif word == "QUIT":
                self.reply("221 bye")
                return
            else:
                self.reply("250 ok")


def start_server(user=b"", password=b"", refuse=()):
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Handler)
    server.user, server.password, server.refuse, server.messages = user, password, list(refuse), []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def use_server(server):
    os.environ["ZHK_SMTP_HOST"] = "127.0.0.1"
    os.environ["ZHK_SMTP_PORT"] = str(server.server_address[1])
    os.environ["ZHK_SMTP_SECURITY"] = "none"
    os.environ["ZHK_SMTP_FROM"] = "center@test.kz"


def no_server():
    for name in ["ZHK_SMTP_HOST", "ZHK_SMTP_PORT", "ZHK_SMTP_USER", "ZHK_SMTP_PASSWORD", "ZHK_SMTP_FROM", "ZHK_SMTP_SECURITY"]:
        os.environ.pop(name, None)


def drive(steps, delay=60):
    state = {"i": 0}

    def tick():
        if state["i"] < len(steps):
            steps[state["i"]]()
            state["i"] += 1
            QTimer.singleShot(delay, tick)

    QTimer.singleShot(delay, tick)


def click(text):
    for button in mail_ui.dialog.findChildren(QPushButton):
        if button.text() == text:
            button.click()
            return True
    return False


def saved_files():
    folder_name = mailer.outbox_folder()
    return sorted(os.listdir(folder_name)) if os.path.isdir(folder_name) else []


def parse(data):
    return email.message_from_bytes(data, policy=email.policy.default)


def read_eml(name):
    with open(os.path.join(mailer.outbox_folder(), name), "rb") as f:
        return parse(f.read())


def code_from(message):
    return re.search(r"\b(\d{6})\b", message.get_body(("plain",)).get_content()).group(1)


conn = db.connect(":memory:")
user, error = auth.register(conn, "ivan", "Иван", "ivan@test.kz", "abc12300", "abc12300", auth.DISPATCHER)
check("аккаунт для проверок создан", error, "")

row, code, error = auth.start_reset(conn, "")
check("пустая почта", (row, code, error), (None, "", "Введите почту."))
row, code, error = auth.start_reset(conn, "не-почта")
check("почта неверного вида", error, "Почта должна быть вида имя@сайт.ру.")
row, code, error = auth.start_reset(conn, "nobody@test.kz")
check("незнакомая почта: ни кода, ни ошибки", (row, code, error), (None, "", ""))
check("для незнакомой почты код не записан", conn.execute("SELECT COUNT(*) FROM password_resets").fetchone()[0], 0)

row, code, error = auth.start_reset(conn, " IVAN@test.kz ")
check("почта находится без учёта регистра и пробелов", (row["login"], error), ("ivan", ""))
check("код из шести цифр", bool(re.fullmatch(r"\d{6}", code)), True)
stored = conn.execute("SELECT * FROM password_resets").fetchone()
check("в базе только хеш, самого кода нет", code in (stored["salt"], stored["code_hash"], stored["expires"]), False)
check("код действует отведённое время", stored["expires"] > db.now(), True)

check("пустой код", auth.finish_reset(conn, "ivan@test.kz", "  ", "xyz78900", "xyz78900"), "Введите код из письма.")
wrong = "123456" if code != "123456" else "654321"
check("неверный код", auth.finish_reset(conn, "ivan@test.kz", wrong, "xyz78900", "xyz78900"), "Код неверный или устарел. Запросите новый.")
check("неверный код тратит попытку", db.active_reset(conn, user["id"])["attempts"], 1)
check("чужая почта с этим кодом", auth.finish_reset(conn, "nobody@test.kz", code, "xyz78900", "xyz78900"), "Код неверный или устарел. Запросите новый.")
check("слабый новый пароль при верном коде", auth.finish_reset(conn, "ivan@test.kz", code, "123", "123"), "Пароль не короче 8 знаков.")
check("пароль без цифр при верном коде", auth.finish_reset(conn, "ivan@test.kz", code, "abcdefgh", "abcdefgh"), "В пароле нужны и буквы, и цифры.")
check("пароли не совпадают", auth.finish_reset(conn, "ivan@test.kz", code, "xyz78900", "xyz78800"), "Новые пароли не совпадают.")
check("слабый пароль не сжигает код", db.active_reset(conn, user["id"]) is not None, True)
check("смена пароля по верному коду", auth.finish_reset(conn, "ivan@test.kz", code, "xyz78900", "xyz78900"), "")
check("вход со старым паролем закрыт", auth.login_user(conn, "ivan", "abc12300")[0], None)
check("вход с новым паролем открыт", auth.login_user(conn, "ivan", "xyz78900")[0]["login"], "ivan")
check("использованный код больше не работает", auth.finish_reset(conn, "ivan@test.kz", code, "qwe45600", "qwe45600"), "Код неверный или устарел. Запросите новый.")

row, code, error = auth.start_reset(conn, "ivan@test.kz")
conn.execute("UPDATE password_resets SET expires = '2000-01-01 00:00:00' WHERE used = 0")
check("просроченный код", auth.finish_reset(conn, "ivan@test.kz", code, "qwe45600", "qwe45600"), "Код неверный или устарел. Запросите новый.")

row, code, error = auth.start_reset(conn, "ivan@test.kz")
wrong = "000000" if code != "000000" else "111111"
for i in range(auth.RESET_ATTEMPTS):
    auth.finish_reset(conn, "ivan@test.kz", wrong, "qwe45600", "qwe45600")
check("после пяти ошибок верный код тоже не принимается",
      auth.finish_reset(conn, "ivan@test.kz", code, "qwe45600", "qwe45600"), "Слишком много неверных попыток. Запросите новый код.")
check("после блокировки пароль прежний", auth.login_user(conn, "ivan", "xyz78900")[0] is not None, True)

row, first_code, error = auth.start_reset(conn, "ivan@test.kz")
row, second_code, error = auth.start_reset(conn, "ivan@test.kz")
check("новый код отменяет прежний", db.active_reset(conn, user["id"])["id"] != 0 and
      conn.execute("SELECT COUNT(*) FROM password_resets WHERE user_id = ? AND used = 0", (user["id"],)).fetchone()[0], 1)
if first_code != second_code:
    check("прежний код после нового не подходит", auth.finish_reset(conn, "ivan@test.kz", first_code, "qwe45600", "qwe45600"),
          "Код неверный или устарел. Запросите новый.")
auth.RESET_PAUSE = 60
row, code, error = auth.start_reset(conn, "ivan@test.kz")
check("код чаще раза в минуту не выдаётся, ответ тот же", (row, code, error), (None, "", ""))
auth.RESET_PAUSE = 0

demo_conn = db.connect(":memory:")
auth.seed_users(demo_conn)
auth.require_demo_password_change(demo_conn)
check("у учебного аккаунта требуют смену пароля", db.find_user(demo_conn, "dispatcher")["must_change_password"], 1)
row, code, error = auth.start_reset(demo_conn, "dispatcher@zhk.local")
check("замена пароля по коду", auth.finish_reset(demo_conn, "dispatcher@zhk.local", code, "mine78900", "mine78900"), "")
check("после этого требование смены снято", db.find_user(demo_conn, "dispatcher")["must_change_password"], 0)

old_path = os.path.join(folder, "старая.db")
old = db.connect(old_path)
auth.register(old, "olga", "Ольга", "olga@test.kz", "abc12300", "abc12300", auth.RESIDENT)
old.execute("DROP TABLE password_resets")
old.execute("PRAGMA user_version = 3")
old.commit()
old.close()
new = db.connect(old_path)
check("версия схемы", new.execute("PRAGMA user_version").fetchone()[0], db.SCHEMA_VERSION)
check("таблица кодов появилась в старой базе", new.execute("SELECT COUNT(*) FROM password_resets").fetchone()[0], 0)
check("пользователь старой базы на месте", db.find_user(new, "olga")["email"], "olga@test.kz")
new.close()


check("без настроек ящик не настроен", mailer.smtp_settings(), None)
mode, text, path = mailer.send("anna@test.kz", "Проверка связи", "Привет", [("файл.csv", "a;b\n".encode("utf-8"), "text/csv")])
check("без ящика письмо сохраняется", (mode, os.path.isfile(path)), ("saved", True))
message = read_eml(os.path.basename(path))
check("в файле адрес и тема", (message["To"], str(message["Subject"])), ("anna@test.kz", "Проверка связи"))
check("в файле вложение", [part.get_filename() for part in message.iter_attachments()], ["файл.csv"])
check("в письме есть отправитель", "noreply@zhk.local" in message["From"], True)

before = len(saved_files())
for bad, why in [("", "Укажите адрес получателя."), ("a@b", "Почта должна быть вида имя@сайт.ру."),
                 ("a@x.kz, b@x.kz", "Укажите один адрес почты."), ("a@x.kz\nBcc: z@x.kz", "Укажите один адрес почты.")]:
    check("плохой адрес «" + bad.replace("\n", "\\n") + "»", mailer.send(bad, "Тема", "Текст"), ("error", why, ""))
check("пустая тема", mailer.send("anna@test.kz", "  ", "Текст")[:2], ("error", "Укажите тему письма."))
check("после ошибок файлов не прибавилось", len(saved_files()), before)
check("тема с переводом строки не ломает письмо", mailer.send("anna@test.kz", "Тема\r\nBcc: z@x.kz", "Текст")[0], "saved")
check("перевод строки в теме убран", "Bcc" in str(read_eml(saved_files()[-1])["Subject"]) and read_eml(saved_files()[-1])["Bcc"] is None, True)


server = start_server()
use_server(server)
check("настройки ящика читаются", (mailer.smtp_settings()["host"], mailer.smtp_settings()["security"]), ("127.0.0.1", "none"))
mode, text, path = mailer.send_report("boss@test.kz", "отчёт центра за день 3", "Показатель;Значение\nДень;3\n", "отчёт-день-3.csv")
check("письмо по SMTP отправлено", (mode, path), ("sent", ""))
check("сообщение дошло до сервера", len(server.messages), 1)
got = parse(server.messages[0])
check("адрес и отправитель", (got["To"], got["From"].endswith("<center@test.kz>")), ("boss@test.kz", True))
attached = list(got.iter_attachments())[0]
check("вложение CSV с меткой UTF-8", attached.get_payload(decode=True).startswith("\ufeffПоказатель".encode("utf-8")), True)
check("имя вложения", attached.get_filename(), "отчёт-день-3.csv")

user_row = db.find_user(conn, "ivan")
mode, text, path = mailer.send_reset_code(user_row, "123456")
body = parse(server.messages[1]).get_body(("plain",)).get_content()
check("письмо с кодом ушло", mode, "sent")
check("в письме код и срок", ("123456" in body, str(auth.RESET_MINUTES) in body), (True, True))

server.refuse = ["bad@test.kz"]
check("сервер отклонил адрес", mailer.send("bad@test.kz", "Тема", "Текст")[:2], ("error", "Сервер отклонил адрес получателя. Проверьте адрес."))
server.shutdown()
server.server_close()
mode, text, path = mailer.send("boss@test.kz", "Тема", "Текст")
check("сервер выключен: понятная ошибка", mode, "error")
check("в ошибке нет паролей и адресов сервера", ("Письмо не отправлено" in text, "127.0.0.1" in text), (True, False))

secure = start_server(b"robot", b"right-password")
use_server(secure)
os.environ["ZHK_SMTP_USER"] = "robot"
os.environ["ZHK_SMTP_PASSWORD"] = "wrong"
check("неверный пароль ящика", mailer.send("boss@test.kz", "Тема", "Текст")[:2], ("error", "Почтовый сервер не принял логин или пароль из настроек."))
os.environ["ZHK_SMTP_PASSWORD"] = "right-password"
os.environ["ZHK_SMTP_FROM"] = "не-адрес"
check("неверный адрес отправителя", mailer.send("boss@test.kz", "Тема", "Текст")[0], "error")
os.environ["ZHK_SMTP_FROM"] = "robot@test.kz"
check("верный логин и пароль", mailer.send("boss@test.kz", "Тема", "Текст")[0], "sent")
secure.shutdown()
secure.server_close()
no_server()


window = c.start(os.path.join(folder, "окна.db"))
c.go_login()
check("пока нет аккаунтов, «Забыли пароль?» скрыта", c.forgot_button.isVisibleTo(c.window), False)
owner, error = auth.bootstrap_admin(c.conn, "owner", "Владелец", "owner@test.kz", "owner123", "owner123")
check("владелец создан", error, "")
c.go_login()
check("когда аккаунты есть, «Забыли пароль?» видна", c.forgot_button.isVisibleTo(c.window), True)

before = set(saved_files())
result = {}


def step_send():
    mail_ui.email_field.setText("owner@test.kz")
    result["found"] = click("Отправить код")


def step_check_page():
    result["page"] = mail_ui.step
    result["info"] = mail_ui.info_label.text()
    new = sorted(set(saved_files()) - before)
    result["letter"] = new[-1] if new else ""
    if result["letter"]:
        result["code"] = code_from(read_eml(result["letter"]))


def step_wrong():
    mail_ui.code_field.setText("999999" if result.get("code") != "999999" else "888888")
    mail_ui.new_field.setText("fresh123")
    mail_ui.new2_field.setText("fresh123")
    click("Сменить пароль")


def step_wrong_message():
    result["wrong"] = mail_ui.message.text()


def step_right():
    mail_ui.code_field.setText(result["code"])
    click("Сменить пароль")


drive([step_send, step_check_page, step_wrong, step_wrong_message, step_right])
QTimer.singleShot(8000, lambda: mail_ui.dialog.reject())
c.on_forgot()
check("кнопка «Отправить код» найдена", result.get("found"), True)
check("после отправки открылся второй шаг", result["page"], 1)
check("в окне нет утверждения, что почта существует", "Если такая почта зарегистрирована" in result["info"], True)
check("письмо с кодом сохранено файлом", result["letter"] != "", True)
check("неверный код в окне", result["wrong"], "Код неверный или устарел. Запросите новый.")
check("логин подставлен после смены пароля", c.login_field.text(), "owner")
check("сообщение об успехе на входе", c.login_info.text(), "Пароль заменён. Войдите с новым паролем.")
check("вход с новым паролем", auth.login_user(c.conn, "owner", "fresh123")[0]["login"], "owner")
check("вход со старым паролем закрыт", auth.login_user(c.conn, "owner", "owner123")[0], None)
records = journal.read_last(20)
check("в журнале запрос кода и смена пароля", [x["text"] for x in records if x["source"] == "вход" and ("код" in x["text"] or "пароль заменён" in x["text"])][:2],
      ["пароль заменён по коду из письма", "запрошен код восстановления пароля, письмо сохранено в файл"])
check("в журнале нет самого кода", any(result["code"] in x["text"] for x in records), False)

before = set(saved_files())
result.clear()


def step_unknown():
    mail_ui.email_field.setText("ghost@test.kz")
    click("Отправить код")


def step_after_unknown():
    result["page"] = mail_ui.step
    result["info"] = mail_ui.info_label.text()
    mail_ui.dialog.reject()


drive([step_unknown, step_after_unknown])
mail_ui.reset_password(c.window, c.conn)
check("незнакомая почта: тот же второй шаг", (result["page"], "Если такая почта зарегистрирована" in result["info"]), (1, True))
check("незнакомая почта: письмо не создано", set(saved_files()) - before, set())

window = c.start(os.path.join(folder, "учебная.db"), demo=True)
window.show()
c.ask = lambda title, text: True


def login(name, password):
    c.login_field.setText(name)
    c.password_field.setText(password)
    c.on_login()
    c.app.processEvents()
    if c.center_shown():
        c.show_cabinet()


login("admin", "admin123")
c.go_page("результаты")
check("на странице результатов есть кнопка «Отправить на почту»", c.res_mail_button.text(), "Отправить на почту")
c.on_send_csv()
check("до расчёта отправлять нечего", c.res_msg.text(), "Сначала нажмите «Рассчитать»: отправлять пока нечего.")
c.on_fill_demo()
c.go_page("результаты")
c.on_calculate()
check("расчёт выполнен", c.res_msg.text(), "Расчёт выполнен и записан в историю.")
csv_text = c.result_csv_text()
check("текст отчёта: заголовок", csv_text.splitlines()[0], "Очередь работ;Объект;Балл экспертов;Место по баллу;Рекомендация")
check("текст отчёта: строка на каждый объект", len(csv_text.splitlines()) - 1, len(c.current_view["items"]))

before = set(saved_files())
result.clear()


def step_fill_address():
    result["prefill"] = mail_ui.to_field.text()
    mail_ui.to_field.setText("bad address")
    click("Отправить")


def step_bad_address():
    result["bad"] = mail_ui.message.text()
    mail_ui.to_field.setText("teacher@test.kz")
    click("Отправить")


def step_done():
    result["ok"] = mail_ui.message.text()
    mail_ui.dialog.reject()


drive([step_fill_address, step_bad_address, step_done])
c.on_send_csv()
check("адрес по умолчанию из профиля", result["prefill"], "admin@zhk.local")
check("неверный адрес в окне", result["bad"], "Почта должна быть вида имя@сайт.ру.")
check("успех в окне", result["ok"].startswith("Почтовый ящик не настроен"), True)
sent_files = sorted(set(saved_files()) - before)
check("письмо с отчётом сохранено", len(sent_files), 1)
letter = read_eml(sent_files[0])
check("получатель отчёта", letter["To"], "teacher@test.kz")
attachment = list(letter.iter_attachments())[0]
check("вложение совпадает с текстом отчёта", attachment.get_payload(decode=True).decode("utf-8-sig"), csv_text)
check("сообщение на странице результатов", c.res_msg.text().startswith("Отчёт «результаты расчёта № "), True)
check("в журнале запись об отправке отчёта", any("сохранён письмом в файл" in x["text"] for x in journal.read_last(10)), True)

import center_app as ce
center_window = ce.start(c.conn, c.user["id"])
before = set(saved_files())
result.clear()


def step_center():
    result["prefill"] = mail_ui.to_field.text()
    click("Отправить")


def step_center_done():
    result["ok"] = mail_ui.message.text()
    mail_ui.dialog.reject()


drive([step_center, step_center_done])
ce.send_report_mail()
check("центр: адрес по умолчанию", result["prefill"], "admin@zhk.local")
check("центр: письмо с отчётом сохранено", len(set(saved_files()) - before), 1)
check("центр: запись в журнале", any(x["text"].startswith("отчёт «отчёт центра за день") for x in journal.read_last(10)), True)
check("центр: текст отчёта начинается с заголовка", ce.report_csv_text().splitlines()[0], "Показатель;Значение")

print("Итого: верно " + str(passed) + ", ошибок " + str(failed))
sys.exit(1 if failed else 0)
