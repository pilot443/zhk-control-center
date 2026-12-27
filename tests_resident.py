import datetime
import json
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import auth
import db
import housing
import ai_api
import journal
import storage
import cabinet_app as c
import resident_ui as r

passed = 0


def check(name, value):
    global passed
    assert value, name
    passed += 1
    print("ОК " + name)


with tempfile.TemporaryDirectory(prefix="resident-") as folder:
    database = str(Path(folder) / "cabinet.db")
    storage.FOLDER = folder
    storage.FILE = str(Path(folder) / "center.db")
    journal.FILE = str(Path(folder) / "journal.txt")
    c.start(database, demo=True)
    c.window.show()
    c.app.processEvents()
    flat = {"kind": "Квартира", "complex": "ЖК Тест", "address": "Алматы, Тестовая, 7", "apartment": "12"}
    house = {"kind": "Частный дом", "complex": "ignored", "address": "Астана, Примерная, 8", "apartment": "ignored"}
    user, error = housing.register(c.conn, "resident1", "Иван", "resident1@test.ru", "pass12300", "pass12300", flat)
    other, error2 = housing.register(c.conn, "resident2", "Анна", "resident2@test.ru", "pass12300", "pass12300", house)
    check("два жителя зарегистрированы", not error and not error2 and user["role"] == auth.RESIDENT)
    home1 = db.homes_of(c.conn, user["id"])[0]["id"]
    home2 = db.homes_of(c.conn, other["id"])[0]["id"]
    check("у дома нет номера квартиры или ЖК", not db.home_of(c.conn, other["id"], home2)["apartment"] and
          not db.home_of(c.conn, other["id"], home2)["complex"])
    bad, error = housing.register(c.conn, "baduser", "Борис", "bad@test.ru", "pass12300", "pass12300", dict(flat, apartment=""))
    check("квартира обязательна, неполной регистрации нет", bad is None and db.find_user(c.conn, "baduser") is None)
    real_add = db.add_home
    def fail_add(*args):
        import sqlite3
        raise sqlite3.IntegrityError("fixture")
    db.add_home = fail_add
    bad, error = housing.register(c.conn, "rollback", "Борис", "rollback@test.ru", "pass12300", "pass12300", flat)
    db.add_home = real_add
    check("учётная запись откатывается при ошибке жилья", bad is None and db.find_user(c.conn, "rollback") is None)
    check("чужое жильё недоступно", housing.report(c.conn, user["id"], home2) is None)
    today = datetime.date.today()
    dates = [(today - datetime.timedelta(days=days)).isoformat() for days in (60, 30, 0)]
    check("чужой счётчик недоступен", bool(housing.save_reading(c.conn, user["id"], home2, "Холодная вода", 1, dates[0])))
    check("чужой датчик недоступен", bool(housing.save_sensor(c.conn, user["id"], home2, "газ", 25)))
    for value, date in zip((100, 110, 140), dates):
        check("сохранено накопительное показание " + str(value),
              housing.save_reading(c.conn, user["id"], home1, "Холодная вода", value, date) == "")
    report = housing.report(c.conn, user["id"], home1)
    check("расходы составляют 10 и 30 м³", [item["consumption"] for item in report["readings"]] == [None, 10, 30])
    check("выросший расход проверяется", len(report["warnings"]) == 1 and report["status"] == "внимание")
    check("повторная дата отклонена", bool(housing.save_reading(c.conn, user["id"], home1, "Холодная вода", 150, dates[-1])))
    check("будущая дата отклонена", bool(housing.save_reading(c.conn, user["id"], home1, "Газ", 1, (today + datetime.timedelta(days=1)).isoformat())))
    check("нечисловое показание отклонено", bool(housing.save_reading(c.conn, user["id"], home1, "Газ", float("nan"), dates[-1])))
    check("датчик сохранён", housing.save_sensor(c.conn, user["id"], home1, "газ", 25) == "")
    report = housing.report(c.conn, user["id"], home1)
    check("авария не скрыта за расходом", report["status"] == "авария")
    check("пустой дом не объявляется исправным", housing.report(c.conn, other["id"], home2)["status"] == "нет данных датчиков")
    attention = {"warnings": [], "sensors": [{"kind": "отопление", "status": "внимание", "service": "Теплосеть"}], "status": "внимание"}
    check("совет называет датчик в состоянии внимание", any("отопление" in line and "Теплосеть" in line for line in housing.local_advice(attention)))
    broken = {"warnings": [], "sensors": [{"kind": "газ", "status": "неисправен", "service": "Газовая служба"}], "status": "внимание"}
    check("совет называет неисправный датчик", any("газ" in line for line in housing.local_advice(broken)))
    normal = {"warnings": [], "sensors": [{"kind": "газ", "status": "норма", "service": "Газовая служба"}], "status": "норма"}
    check("при норме совет без замечаний", housing.local_advice(normal) == ["В последних введённых показаниях отклонений нет."])
    home3, error = housing.add_home(c.conn, user["id"], house)
    check("у одного пользователя несколько объектов", not error and len(db.homes_of(c.conn, user["id"])) == 2)
    check("данные разных объектов раздельны", not housing.report(c.conn, user["id"], home3)["readings"])
    facts = housing.ai_facts(report)
    encoded = json.dumps(facts, ensure_ascii=False)
    check("ИИ получает показания без адреса и квартиры", flat["address"] not in encoded and "apartment" not in encoded and facts["состояние"] == "авария")
    good = json.dumps({"status": "авария", "summary": "Показание газа аварийное.", "actions": ["Обратитесь в газовую службу."]}, ensure_ascii=False)
    check("аварийный ответ ИИ не подменяет местные правила", bool(ai_api.check_home_analysis(good, "авария")[1]))
    check("подмена аварии нормой отклонена", bool(ai_api.check_home_analysis(good, "норма")[1]))
    check("сломанный ответ отклонён", bool(ai_api.check_home_analysis("<html>", "норма")[1]))
    long_answer = json.dumps({"status": "авария", "summary": "Слово " * 50, "actions": ["Позвоните в службу."]})
    check("длинное объяснение отклонено", bool(ai_api.check_home_analysis(long_answer, "авария")[1]))
    many_actions = json.dumps({"status": "авария", "summary": "Газ вне нормы.", "actions": ["Действие."] * 4})
    check("больше трёх шагов отклонено", bool(ai_api.check_home_analysis(many_actions, "авария")[1]))
    long_action = json.dumps({"status": "авария", "summary": "Газ вне нормы.", "actions": ["Слово " * 25]})
    check("длинный шаг отклонён", bool(ai_api.check_home_analysis(long_action, "авария")[1]))

    c.login_field.setText("resident1")
    c.password_field.setText("pass12300")
    c.on_login()
    c.app.processEvents()
    check("житель сразу видит жильё", c.content.currentWidget() is c.holders["жильё"])
    check("житель не видит данные экспертной системы", c.nav.count() == 2)
    check("в выборе только своё жильё", r.home_box.count() == 2 and r.home_box.findData(home2) == -1)
    top_left = r.ai_button.mapTo(c.window, r.ai_button.rect().topLeft())
    check("кнопка DeepSeek видна сразу без прокрутки", r.ai_button.isVisibleTo(c.window) and
          0 <= top_left.y() < c.window.height() - r.ai_button.height())
    housing.save_sensor(c.conn,user["id"],home1,"газ",2)
    r.refresh()
    os.environ.pop("ZHK_DEEPSEEK_API_KEY", None)
    with patch.object(ai_api, "get_api_key", return_value=""):
        r.on_analyze()
    check("без ключа видна инструкция", "ключ" in r.message.text())
    r.ai_key.setText("fixture-only")
    c.on_logout()
    check("ключ и данные очищены при выходе", not r.ai_key.text() and r.current_report is None and r.reading_table.rowCount() == 0)
    c.conn.close()
    reopened = db.connect(database)
    check("сохранение жилья после повторного подключения", len(db.homes_of(reopened, user["id"])) == 2)
    reopened.close()
    c.window.close()
print("Итого: верно " + str(passed) + ", ошибок 0")
