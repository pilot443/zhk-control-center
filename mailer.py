import os
import smtplib
import ssl
import datetime
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from pathlib import Path

import auth
import db

SENDER_NAME = "Центр управления ЖК"
LOCAL_SENDER = "noreply@zhk.local"
TIMEOUT = 10
OUTBOX = None


def read_setting(name, default=""):
    value = os.environ.get(name, "").strip()
    if value:
        return value
    path = Path(__file__).with_name(".env")
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key, separator, rest = line.partition("=")
            if separator and key.strip() == name:
                return rest.strip().strip("'\"") or default
    return default


def smtp_settings():
    host = read_setting("ZHK_SMTP_HOST")
    if host == "":
        return None
    port = read_setting("ZHK_SMTP_PORT", "587")
    user = read_setting("ZHK_SMTP_USER")
    return {"host": host, "port": int(port) if port.isdigit() else 587, "user": user,
            "password": read_setting("ZHK_SMTP_PASSWORD"), "sender": read_setting("ZHK_SMTP_FROM") or user,
            "security": read_setting("ZHK_SMTP_SECURITY", "starttls").lower()}


def outbox_folder():
    return OUTBOX or os.path.join(db.FOLDER, "почта")


def build_message(sender, to, subject, body, attachments=None):
    message = EmailMessage()
    name, _, site = sender.partition("@")
    message["From"] = Address(display_name=SENDER_NAME, username=name, domain=site)
    message["To"] = to
    message["Subject"] = subject
    message["Date"] = formatdate(localtime=True)
    message["Message-ID"] = make_msgid(domain="zhk.local")
    message.set_content(body)
    for file_name, content, kind in attachments or []:
        main, _, sub = kind.partition("/")
        message.add_attachment(content, maintype=main, subtype=sub, filename=file_name)
    return message


def save_to_outbox(message, to):
    folder = outbox_folder()
    os.makedirs(folder, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    safe = "".join(ch if ch.isalnum() or ch in "@._-" else "_" for ch in to)
    path = os.path.join(folder, stamp + "_" + safe + ".eml")
    number = 1
    while os.path.exists(path):
        number += 1
        path = os.path.join(folder, stamp + "_" + safe + "_" + str(number) + ".eml")
    with open(path, "wb") as f:
        f.write(message.as_bytes())
    return path


def send_smtp(settings, message):
    context = ssl.create_default_context()
    if settings["security"] == "ssl":
        server = smtplib.SMTP_SSL(settings["host"], settings["port"], timeout=TIMEOUT, context=context)
    else:
        server = smtplib.SMTP(settings["host"], settings["port"], timeout=TIMEOUT)
    with server:
        server.ehlo()
        if settings["security"] == "starttls":
            server.starttls(context=context)
            server.ehlo()
        if settings["user"]:
            server.login(settings["user"], settings["password"])
        server.send_message(message)


def send(to, subject, body, attachments=None):
    to = to.strip()
    subject = " ".join(subject.split())
    if to == "":
        return "error", "Укажите адрес получателя.", ""
    if "," in to or ";" in to or "\n" in to or "\r" in to:
        return "error", "Укажите один адрес почты.", ""
    problem = auth.check_email_text(to)
    if problem != "":
        return "error", problem, ""
    if subject == "":
        return "error", "Укажите тему письма.", ""
    settings = smtp_settings()
    if settings is None:
        message = build_message(LOCAL_SENDER, to, subject, body, attachments)
        path = save_to_outbox(message, to)
        return "saved", "Почтовый ящик не настроен (учебный режим): письмо сохранено в файл.", path
    if auth.check_email_text(settings["sender"]) != "":
        return "error", "В настройках почты неверный адрес отправителя (ZHK_SMTP_FROM или ZHK_SMTP_USER).", ""
    message = build_message(settings["sender"], to, subject, body, attachments)
    try:
        send_smtp(settings, message)
    except smtplib.SMTPAuthenticationError:
        return "error", "Почтовый сервер не принял логин или пароль из настроек.", ""
    except smtplib.SMTPRecipientsRefused:
        return "error", "Сервер отклонил адрес получателя. Проверьте адрес.", ""
    except (smtplib.SMTPException, OSError) as error:
        return "error", "Письмо не отправлено: нет связи с почтовым сервером (" + error.__class__.__name__ + ").", ""
    return "sent", "Письмо отправлено на " + to + ".", ""


def send_reset_code(user, code):
    body = ("Здравствуйте, " + user["name"] + "!\n\n"
            "Код для смены пароля в системе «Центр управления ЖК»: " + code + "\n\n"
            "Код действует " + str(auth.RESET_MINUTES) + " минут и подходит один раз.\n"
            "Если пароль вы не меняли, удалите это письмо: пока код не введён, пароль остаётся прежним.\n")
    return send(user["email"], "Код восстановления пароля", body)


def send_report(to, title, csv_text, file_name):
    body = ("Во вложении отчёт «" + title + "».\n"
            "Сформирован программой «Центр управления ЖК» " + datetime.datetime.now().strftime("%d.%m.%Y в %H:%M") + ".\n")
    attachment = (file_name, ("\ufeff" + csv_text).encode("utf-8"), "text/csv")
    return send(to, "Отчёт: " + title, body, [attachment])
