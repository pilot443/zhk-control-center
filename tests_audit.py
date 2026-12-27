import copy
import datetime as dt
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import advisor
import ai
import ai_api
import auth
import center
import channel
import data
import db
import housing
import journal
import storage

passed = 0


def check(name, condition):
    global passed
    assert condition, name
    passed += 1
    print("ОК " + name)


objects = data.start_objects()
tickets = data.start_tickets()
production = advisor.open_database(":memory:",objects)
check("A13 обычная база не получает учебные аккаунты", db.count_users(production) == 0)
check("A13 известный пароль admin не открывает новую базу", auth.login_user(production,"admin","admin123")[0] is None)
owner,error = auth.bootstrap_admin(production,"owner","Владелец","owner@test.local","owner123","owner123")
check("A13 первый владелец создаётся со своим паролем", not error and owner["role"] == auth.ADMIN)
check("A13 повторный захват роли владельца запрещён",
      auth.bootstrap_admin(production,"intruder","Другой","other@test.local","other123","other123")[0] is None)
production.close()
legacy_accounts = advisor.open_database(":memory:",objects,demo=True)
legacy_admin = db.find_user(legacy_accounts,"admin")
auth.require_demo_password_change(legacy_accounts)
check("A13 прежний учебный пароль требует замены до доступа в центр",
      not auth.allowed(legacy_accounts,legacy_admin["id"],"центр"))
assert not auth.change_password(legacy_accounts,legacy_admin["id"],"admin123","fixture456","fixture456")
check("A13 смена пароля возвращает доступ прежнему аккаунту",
      auth.allowed(legacy_accounts,legacy_admin["id"],"центр"))
legacy_accounts.close()

with tempfile.TemporaryDirectory(prefix="audit-regression-") as folder:
    path = str(Path(folder)/"app.db")
    storage.FOLDER = folder
    storage.FILE = path
    journal.FILE = str(Path(folder)/"journal.txt")
    channel.FOLDER = str(Path(folder)/"exchange")
    for attr,name in (("INBOX","inbox.txt"),("COMMANDS","commands.txt"),
                      ("CENTER_PULSE","center.txt"),("EMULATOR_PULSE","emulator.txt")):
        setattr(channel,attr,str(Path(channel.FOLDER)/name))
    import cabinet_app as c
    import resident_ui as r
    import center_app as ce
    from PySide6.QtWidgets import QPushButton,QTableWidget,QPlainTextEdit,QComboBox
    c.start(path,demo=True)
    c.window.show()
    c.app.processEvents()
    conn = c.conn
    admin = dict(db.find_user(conn,"admin"))
    dispatcher = dict(db.find_user(conn,"dispatcher"))
    db.save_center(conn,objects,tickets,1)
    resident,error = housing.register(conn,"resident","Житель","resident@test.local","pass12300","pass12300",
                 {"kind":"Квартира","complex":"ЖК Проверка","address":"Тестовый город, улица 1","apartment":"5"})
    check("житель создан",not error)
    uid = resident["id"]
    home = db.homes_of(conn,uid)[0]["id"]
    other,error = housing.register(conn,"otheruser","Сосед","other@test.local","pass12300","pass12300",
                                  {"kind":"Частный дом","address":"Тестовая улица, дом 2"})
    other_id = other["id"]
    check("A07 чужие заявки не читаются",not housing.requests_of(conn,other_id,home))

    bad = json.dumps({"status":"авария","summary":"Газ в норме, всё безопасно.","actions":["Оставайтесь дома."]},ensure_ascii=False)
    check("A01 противоречащий аварии текст отклонён", bool(ai_api.check_home_analysis(bad,"авария")[1]))
    with patch.object(ai_api,"post_json") as post:
        reply,error = ai_api.request_home_analysis(None,{"состояние":"авария"},"fixture")
        check("A01 при аварии запрос в DeepSeek не отправляется",reply is None and bool(error) and not post.called)

    housing.save_sensor(conn,uid,home,"газ",2)
    conn.execute("UPDATE home_sensors SET updated='2020-01-01 00:00:00' WHERE home_id=?",(home,))
    conn.commit()
    view = housing.report(conn,uid,home)
    check("A02 старое нормальное значение больше не означает норму",view["status"] == "внимание")
    check("A02 просрочка указана явно",view["sensors"][0]["stale"] and "устарело" in view["warnings"][0])
    housing.save_sensor(conn,uid,home,"газ",25)
    conn.execute("UPDATE home_sensors SET updated='2020-01-01 00:00:00' WHERE home_id=?",(home,))
    conn.commit()
    view = housing.report(conn,uid,home)
    check("A02 старая авария не превращается в норму",view["status"] == "авария" and view["sensors"][0]["stale"])

    obj = copy.deepcopy(objects[0])
    obj["sensors"] = {"газ":2}
    obj["history"] = {"газ":[2]*6}
    center.handle_event("датчик;1;газ;110",[obj],[])
    check("A03 неисправный текущий датчик останавливает старый прогноз",not ai.forecast_object(obj)[0]["ok"])
    obj["sensors"]["газ"] = 3
    check("A03 несовпадение с историей останавливает прогноз",not ai.forecast_object(obj)[0]["ok"])
    obj["sensors"]["газ"] = 2
    obj["history"]["газ"] = [2]*data.STUCK_COUNT
    check("A03 зависший датчик не получает спокойный прогноз",not ai.forecast_object(obj)[0]["ok"])
    valid = ai.demo_object(objects[1])
    check("A03 согласованный тренд по-прежнему работает",ai.object_risk(valid)[0] == 3)

    today = dt.date.today()
    day = lambda ago: (today-dt.timedelta(days=ago)).isoformat()
    old_meter = db.meter_of(conn,uid,home,"Холодная вода")["id"]
    check("A04 старая история начата",not housing.save_reading(conn,uid,home,"Холодная вода",500,day(30),old_meter))
    new_meter,error = housing.add_meter(conn,uid,home,"Холодная вода","Новый прибор","SN-2",old_meter)
    check("A04 замена создаёт отдельный прибор",not error and new_meter != old_meter)
    check("A04 новый прибор принимает ноль",not housing.save_reading(conn,uid,home,"Холодная вода",0,day(20),new_meter))
    check("A04 старый прибор закрыт для новых показаний",bool(housing.save_reading(conn,uid,home,"Холодная вода",501,day(0),old_meter)))
    check("A04 следующий расход нового прибора сохранён",not housing.save_reading(conn,uid,home,"Холодная вода",5,day(10),new_meter))
    readings = housing.report(conn,uid,home)["readings"]
    check("A04 история сохранена, расход между приборами не вычитается",
          [x["consumption"] for x in readings] == [None,None,5])
    extra,error = housing.add_meter(conn,uid,home,"Холодная вода","Второй прибор")
    check("A04 несколько действующих приборов одного ресурса",not error and extra != new_meter)
    check("A04 чужой прибор недоступен",bool(housing.save_reading(conn,other_id,home,"Холодная вода",7,day(0),new_meter)))

    for ago,value in ((60,100),(30,100),(0,140)):
        assert not housing.save_reading(conn,uid,home,"Электричество",value,day(ago))
    view = housing.report(conn,uid,home)
    check("A05 рост после нуля отмечается",any("после периода без расхода" in x for x in view["warnings"]))

    before = len(db.sensor_history(conn,uid,home))
    for value in (0,25,0):
        assert not housing.save_sensor(conn,uid,home,"газ",value)
    history = db.sensor_history(conn,uid,home)
    check("A06 все три измерения сохранены",len(history) == before+3 and [x["value"] for x in history[:3]] == [0,25,0])
    check("A06 актуальное значение отдельно от истории",housing.report(conn,uid,home)["sensors"][0]["value"] == 0)
    check("A06 история чужого жилья недоступна",not db.sensor_history(conn,other_id,home))
    requests = housing.requests_of(conn,uid,home)
    check("A07 повтор аварии не плодит активные заявки",len([x for x in requests if x["source"]=="датчик"]) == 1)
    check("A07 диспетчер видит заявку жителя",any(x["home_id"]==home for x in housing.staff_requests(conn,dispatcher["id"])))
    check("A07 житель не получает общую очередь",not housing.staff_requests(conn,uid))
    check("A07 ручная заявка отправляется",not housing.create_request(conn,uid,home,"отопление","Холодные батареи с утра"))
    check("A07 нельзя отправить заявку за соседа",bool(housing.create_request(conn,other_id,home,"газ","Чужая квартира")))
    request = housing.requests_of(conn,uid,home)[0]
    check("A07 закрытие без объяснения запрещено",bool(housing.respond_request(conn,dispatcher["id"],request["id"],"решено","")))
    check("A07 ответ и статус сохраняются",not housing.respond_request(conn,dispatcher["id"],request["id"],"решено","Проверили отопление, подача восстановлена."))
    check("A07 житель видит ответ",housing.requests_of(conn,uid,home)[0]["response"].startswith("Проверили"))
    check("A07 житель не может отвечать от имени диспетчера",bool(housing.respond_request(conn,uid,request["id"],"решено","Подмена ответа")))
    check("A07 привязать жильё может диспетчер",not housing.link_home(conn,dispatcher["id"],home,1))
    db.save_center(conn,objects,tickets,2)
    check("A07 обычное сохранение центра сохраняет привязку",db.home_of(conn,uid,home)["object_id"] == 1)
    check("A07 чужой пользователь не меняет привязку",bool(housing.link_home(conn,uid,home,2)))

    assert not advisor.fill_demo(conn,admin["id"])[1]
    calc,error = advisor.calculate(conn,dispatcher["id"],objects,tickets)
    check("A08 новый расчёт проходит повторную проверку",not error and not advisor.verify_result(advisor.result_view(conn,calc)))
    row = db.results_of(conn,calc)[0]
    conn.execute("UPDATE results SET recommendation='Подменённый совет' WHERE calc_id=? AND alt_id=?",(calc,row["alt_id"]))
    conn.commit()
    check("A08 подмена текста рекомендации обнаруживается",bool(advisor.verify_result(advisor.result_view(conn,calc))))
    conn.execute("UPDATE results SET recommendation=? WHERE calc_id=? AND alt_id=?",(row["recommendation"],calc,row["alt_id"]))
    conn.execute("DELETE FROM calculation_inputs WHERE calc_id=?",(calc,))
    conn.commit()
    check("A08 утрата снимка не выдаётся за старый расчёт",bool(advisor.verify_result(advisor.result_view(conn,calc))))

    second,error = auth.register(conn,"secondadmin","Второй админ","second@test.local","pass12300","pass12300",auth.ADMIN)
    check("A09 администратор понижен другим администратором",not auth.change_role(conn,second,admin["id"],auth.RESIDENT))
    check("A09 устаревший объект admin не меняет роли",bool(auth.change_role(conn,admin,uid,auth.ADMIN)))
    check("A09 отозванный admin не меняет веса",bool(advisor.save_weights(conn,admin["id"],[1]*4)))
    check("A09 отозванный admin не пишет демо",bool(advisor.fill_demo(conn,admin["id"])[1]))
    check("A09 отозванный admin не запускает расчёт",bool(advisor.calculate(conn,admin["id"],objects,tickets)[1]))
    check("A09 роль жителя не повысилась",db.get_user(conn,uid)["role"] == auth.RESIDENT)
    auth.change_role(conn,second,admin["id"],auth.ADMIN)

    weights = [x["weight"] for x in db.list_criteria(conn)]
    check("A14 переполнение весов отклонено",bool(advisor.save_weights(conn,admin["id"],[1e308]*4)))
    check("A14 ошибочный ввод не меняет базу",[x["weight"] for x in db.list_criteria(conn)] == weights)
    check("A14 корректные веса сохраняются",not advisor.save_weights(conn,admin["id"],[35,25,25,15]))
    c.user = admin
    for criterion in db.list_criteria(conn):
        db.set_weight(conn,criterion["id"],0)
    c.fill_criteria()
    check("A14 старые нулевые веса не обрушивают форму","повреждены" in c.crit_msg.text())
    advisor.save_weights(conn,admin["id"],[35,25,25,15])

    def login(login,password):
        c.login_field.setText(login)
        c.password_field.setText(password)
        c.on_login()
        c.app.processEvents()

    c.user = None
    check("A11 центр без входа не открывается",ce.start() is None)
    check("A11 центр не открывается жителю",ce.start(conn,uid) is None)
    login("resident","pass12300")
    housing.save_sensor(conn,uid,home,"газ",25)
    r.refresh()
    with patch.object(ai_api,"request_home_analysis") as call:
        r.on_analyze()
        check("A01 аварийная кнопка не запускает ИИ",not call.called and not r.ai_button.isEnabled())
    reply = SimpleNamespace(deleteLater=lambda:None,abort=lambda:None)
    r.pending = reply
    r.request_status = "авария"
    r.request_facts = housing.ai_facts(r.current_report)
    with patch.object(ai_api,"read_explanation",return_value=(bad,"")):
        r.on_finished(reply)
    check("A01 UI сохраняет аварийное предупреждение","аварийное" in r.ai_output.toPlainText() and "всё безопасно" not in r.ai_output.toPlainText())
    check("A01 UI не маркирует плохой совет как проверенный","Ответ проверен" not in r.message.text())

    housing.save_sensor(conn,uid,home,"газ",2)
    r.refresh()
    r.pending = reply
    r.request_status = r.current_report["status"]
    r.request_facts = housing.ai_facts(r.current_report)
    status_before = r.request_status
    external = db.connect(path)
    housing.save_sensor(external,uid,home,"газ",25)
    external.close()
    normal_answer = json.dumps({"status":status_before,"summary":"Проверьте расход воды.","actions":["Сравните показания."]},ensure_ascii=False)
    with patch.object(ai_api,"read_explanation",return_value=(normal_answer,"")):
        r.on_finished(reply)
    check("A01 устаревший ответ при изменении показаний отброшен","изменились" in r.message.text() and "аварийное" in r.ai_output.toPlainText())
    c.on_logout()

    login("dispatcher","disp123")
    c.on_open_center()
    check("A11 диспетчер открывает центр после входа",ce.window is not None)
    ce.poll_timer.stop()
    page = ce.pages["Заявки жителей"]
    page.refresh_requests(False)
    table = page.findChild(QTableWidget)
    check("A07 заявка отображается в настоящем окне центра",table.rowCount() >= 2)
    target = next(i for i in range(table.rowCount()) if table.item(i,0).text() == str(requests[0]["id"]))
    table.selectRow(target)
    editors = page.findChildren(QPlainTextEdit)
    editors[1].setPlainText("Проверили датчик на месте. Заменили неисправный прибор.")
    page.findChildren(QComboBox)[0].setCurrentText("решено")
    next(b for b in page.findChildren(QPushButton) if b.text()=="Сохранить ответ и статус").click()
    check("A07 ответ из UI доходит жителю",any("Заменили" in x["response"] for x in housing.requests_of(conn,uid,home)))
    auth.change_role(conn,second,dispatcher["id"],auth.RESIDENT)
    ce.poll()
    check("A09 центр закрывается после отзыва роли",ce.window is None)
    c.refresh_session()
    check("A09 кабинет перестраивается под новую роль",c.user["role"] == auth.RESIDENT and c.nav.count() == 2)
    c.on_logout()
    auth.change_role(conn,second,dispatcher["id"],auth.DISPATCHER)

    spoof = copy.deepcopy(objects)
    spoof[0]["name"] = "<b>AUDIT_SPOOF</b>"
    db.sync_alternatives(conn,spoof)
    calc,error = advisor.calculate(conn,dispatcher["id"],spoof,tickets)
    assert not error
    login("dispatcher","disp123")
    c.show_calculation(calc)
    index = next(i for i,x in enumerate(c.current_view["items"]) if x["result"]["alt_id"] == 1)
    c.show_explanation(index)
    check("A12 HTML названия показан буквальным текстом","<b>AUDIT_SPOOF</b>" in c.res_text.toPlainText())
    c.on_logout()
    check("SQLite целостна",conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok")
    check("SQLite внешние ключи корректны",not conn.execute("PRAGMA foreign_key_check").fetchall())
    c.session_timer.stop()
    c.window.close()
    conn.close()

    legacy = str(Path(folder)/"legacy.db")
    raw = sqlite3.connect(legacy)
    raw.executescript("""
        CREATE TABLE users(id INTEGER PRIMARY KEY,login TEXT UNIQUE,name TEXT,email TEXT,salt TEXT,hash TEXT,role TEXT,created TEXT);
        CREATE TABLE homes(id INTEGER PRIMARY KEY,user_id INTEGER REFERENCES users(id),kind TEXT,complex TEXT,address TEXT,apartment TEXT,created TEXT);
        CREATE TABLE meter_readings(id INTEGER PRIMARY KEY,home_id INTEGER REFERENCES homes(id),kind TEXT,value REAL,reading_date TEXT,UNIQUE(home_id,kind,reading_date));
        CREATE TABLE home_sensors(home_id INTEGER REFERENCES homes(id),kind TEXT,value REAL,updated TEXT,PRIMARY KEY(home_id,kind));
        INSERT INTO users VALUES (7,'legacy','Старый житель','legacy@test.local','salt','hash','житель','2020-01-01');
        INSERT INTO homes VALUES (8,7,'Частный дом','','Старый адрес, дом 3','','2020-01-01');
        INSERT INTO meter_readings VALUES (9,8,'Газ',100,'2020-01-01');
        INSERT INTO meter_readings VALUES (10,8,'Газ',105,'2020-02-01');
        INSERT INTO home_sensors VALUES (8,'газ',25,'2020-02-01 10:00:00');
    """)
    raw.close()
    migrated = db.connect(legacy)
    check("A04 миграция сохраняет старые значения и ID",[x["id"] for x in db.readings_of(migrated,7,8)] == [9,10])
    check("A04 расход после миграции тот же",housing.report(migrated,7,8)["readings"][-1]["consumption"] == 5)
    check("A06 последний старый датчик перенесён в историю",len(db.sensor_history(migrated,7,8)) == 1)
    migrated.close()
    migrated = db.connect(legacy)
    check("миграция повторяема без дублей",len(db.meters_of(migrated,7,8)) == 4 and len(db.sensor_history(migrated,7,8)) == 1)
    check("миграция не нарушила ключи",not migrated.execute("PRAGMA foreign_key_check").fetchall())
    migrated.close()

    runner = """
import checks,storage,runpy,sys
storage.FOLDER=sys.argv[1]
storage.FILE=sys.argv[1]+"/exit.db"
original=checks.safe_cell
checks.safe_cell=lambda v: v if v=="=1+1" else original(v)
runpy.run_path("tests.py",run_name="__main__")
"""
    run = subprocess.run([sys.executable,"-B","-X","utf8","-",folder],input=runner,
                         cwd=Path(__file__).parent,encoding="utf-8",capture_output=True,timeout=30)
    check("A10 реальная ошибка даёт ненулевой exit code",run.returncode == 1 and "ошибок 1" in run.stdout)

print("Итого: верно " + str(passed) + ", ошибок 0")
