import os
import sys
import tempfile

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtWidgets import QToolButton

import db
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


def login(name, password):
    c.login_field.setText(name)
    c.password_field.setText(password)
    c.on_login()
    c.app.processEvents()


def nav_titles():
    titles = []
    for row in range(c.nav.count()):
        titles.append(c.nav.item(row).text())
    return titles


def shown(widget):
    return widget.isVisibleTo(c.window)


folder = tempfile.mkdtemp(prefix="cab_")
storage.FOLDER = folder
storage.FILE = os.path.join(folder, "center.db")
window = c.start(os.path.join(folder, "test.db"), demo=True)
window.show()
c.ask = lambda title, text: True

print("Вход и регистрация")
check("при запуске видно окно входа", c.outer.currentIndex(), 0)
login("", "")
check("пустой вход", c.login_error.text(), "Введите логин и пароль.")
login("expert1", "wrong111")
check("неверный пароль", c.login_error.text(), "Неверный логин или пароль.")
check("после ошибки остались во входе", c.outer.currentIndex(), 0)
c.go_register()
c.reg_login.setText("newuser")
c.reg_name.setText("Новый эксперт")
c.reg_email.setText("new@mail.ru")
c.reg_pass.setText("pass123")
c.reg_pass2.setText("pass124")
c.reg_home_fields["complex"].setText("ЖК Тестовый")
c.reg_home_fields["address"].setText("Алматы, улица Тестовая, 1")
c.reg_home_fields["apartment"].setText("17")
c.on_register()
check("регистрация: пароли не совпали", c.reg_error.text(), "Пароли не совпадают.")
c.reg_pass2.setText("pass123")
c.on_register()
check("регистрация прошла, снова окно входа", c.outer.currentIndex(), 0)
check("сообщение об успехе", c.login_info.text(), "Аккаунт создан. Введите пароль и войдите.")
check("логин подставился", c.login_field.text(), "newuser")

print()
print("Эксперт")
check("регистрация создала жителя", db.find_user(c.conn, "newuser")["role"], "житель")
check("жильё сохранено", len(db.homes_of(c.conn, db.find_user(c.conn, "newuser")["id"])), 1)
db.set_role(c.conn, db.find_user(c.conn, "newuser")["id"], "эксперт")
login("newuser", "pass123")
check("вошли в кабинет", c.outer.currentIndex(), 2)
check("у нового пользователя роль эксперт", c.user["role"], "эксперт")
check("разделы эксперта", nav_titles(), ["Мой кабинет", "Оценки экспертов", "Критерии и веса", "Результаты", "Прогноз датчиков"])
check("имя в меню слева", c.side_name.text(), "Новый эксперт")
c.go_page("оценки")
check("форма оценок показана", shown(c.score_cards[0]), True)
check("таблица хода оценки скрыта", shown(c.score_cards[1]), False)
check("ячеек для оценок 5 объектов × 4 критерия", len(c.score_boxes), 20)
c.score_boxes[(1, 1)].setCurrentIndex(7)
c.on_save_scores()
check("оценка сохранена в базе", db.scores_of_expert(c.conn, c.user["id"]), {(1, 1): 7})
check("сообщение о сохранении", c.score_msg.text(), "Сохранено оценок: 1 из 20.")
c.score_boxes[(1, 1)].setCurrentIndex(0)
c.on_save_scores()
check("«не задано» стирает оценку", db.scores_of_expert(c.conn, c.user["id"]), {})
c.go_page("результаты")
check("эксперт не видит кнопку «Рассчитать»", shown(c.res_calc_button), False)
check("до расчёта кнопка CSV недоступна", c.res_csv_button.isEnabled(), False)
c.go_page("кабинет")
c.cab_name.setText("Н")
c.on_save_profile()
check("профиль: короткое имя", c.cab_msg.text(), "Имя не короче двух знаков.")
c.cab_name.setText("Эксперт Новый")
c.cab_email.setText("new2@mail.ru")
c.on_save_profile()
check("профиль сохранён", c.cab_msg.text(), "Профиль сохранён.")
check("новое имя в меню слева", c.side_name.text(), "Эксперт Новый")
c.pw_old.setText("wrong111")
c.pw_new.setText("fresh456")
c.pw_new2.setText("fresh456")
c.on_change_password()
check("пароль: старый неверный", c.pw_msg.text(), "Старый пароль неверный.")
c.pw_old.setText("pass123")
c.on_change_password()
check("пароль изменён", c.pw_msg.text(), "Пароль изменён.")
c.on_logout()
check("после выхода окно входа", c.outer.currentIndex(), 0)
login("newuser", "pass123")
check("старый пароль больше не работает", c.outer.currentIndex(), 0)
login("newuser", "fresh456")
check("новый пароль работает", c.outer.currentIndex(), 2)
c.on_logout()

print()
print("Диспетчер без оценок")
login("dispatcher", "disp123")
check("разделы диспетчера", nav_titles(), ["Мой кабинет", "Оценки экспертов", "Критерии и веса", "Результаты", "Прогноз датчиков", "История"])
c.go_page("оценки")
check("диспетчер видит ход оценки, а не форму", (shown(c.score_cards[0]), shown(c.score_cards[1])), (False, True))
check("в ходе оценки четыре эксперта", c.progress_table.rowCount(), 4)
c.go_page("результаты")
check("диспетчер видит кнопку «Рассчитать»", shown(c.res_calc_button), True)
c.on_calculate()
check("без оценок расчёт не идёт", c.res_msg.text().startswith("Нужно не меньше 3 экспертов"), True)
c.on_logout()

print()
print("Администратор")
login("admin", "admin123")
check("разделы администратора", len(nav_titles()), 7)
check("есть раздел «Пользователи»", "Пользователи" in nav_titles(), True)
c.go_page("пользователи")
check("в таблице шесть пользователей", c.users_table.rowCount(), 6)
c.on_fill_demo()
check("учебные оценки записаны", c.tools_msg.text().startswith("Записано учебных оценок: 60"), True)
c.go_page("оценки")
check("администратор видит ход оценки", shown(c.score_cards[1]), True)
check("первые три эксперта готовы", c.progress_table.rowCount(), 4)
c.go_page("пользователи")
for user_id, old_role, box in c.role_boxes:
    if old_role == "администратор":
        box.setCurrentText("эксперт")
c.on_save_roles()
check("последнего администратора не убрать", c.users_msg.text(), "Нельзя убрать последнего администратора.")
for user_id, old_role, box in c.role_boxes:
    if old_role == "эксперт" and db.get_user(c.conn, user_id)["login"] == "newuser":
        box.setCurrentText("диспетчер")
c.on_save_roles()
check("роль новому пользователю назначена", db.find_user(c.conn, "newuser")["role"], "диспетчер")
check("сообщение о ролях", c.users_msg.text(), "Роли сохранены, изменено: 1.")
c.on_logout()

print()
print("Расчёт и результаты")
login("dispatcher", "disp123")
c.go_page("результаты")
c.on_calculate()
check("расчёт выполнен", c.res_msg.text(), "Расчёт выполнен и записан в историю.")
check("пользователь видит результат проверки", c.res_check.text().startswith("Проверено:"), True)
calc_id = c.current_calc_id()
c.conn.execute("UPDATE results SET score = 1 WHERE calc_id = ? AND place = 1", (calc_id,))
check("подменённый результат скрыт", c.show_calculation(calc_id), False)
check("ошибка видна, CSV недоступен", ("не прошёл проверку" in c.res_check.text(), c.res_csv_button.isEnabled()), (True, False))
c.conn.rollback()
c.show_calculation(calc_id)
check("в таблице пять объектов", c.res_table.rowCount(), 5)
check("первый в очереди работ", c.res_table.item(0, 1).text(), "ЖК Зелёный двор")
check("его балл", c.res_table.item(0, 2).text(), "6,13 из 10")
check("предупреждение о демо-оценках видно", shown(c.res_note), True)
check("кнопка CSV доступна", c.res_csv_button.isEnabled(), True)
check("в объяснении есть правило R2", "R2." in c.res_text.toPlainText(), True)
c.res_table.selectRow(4)
c.show_explanation(4)
check("объяснение для БЦ Восток", "БЦ Восток" in c.res_text.toPlainText(), True)
csv_path = os.path.join(folder, "результаты.csv")
c.QFileDialog.getSaveFileName = lambda *args: (csv_path, "")
c.on_save_csv()
lines = open(csv_path, encoding="utf-8-sig").read().splitlines()
check("в CSV шапка и пять строк", len(lines), 6)
check("шапка CSV", lines[0], "Очередь работ;Объект;Балл экспертов;Место по баллу;Рекомендация")
check("первая строка CSV", lines[1].startswith("1;ЖК Зелёный двор;6,13;1;На этой неделе"), True)
c.on_logout()

print()
print("Веса, повторный расчёт и история")
login("admin", "admin123")
c.go_page("критерии")
check("четыре критерия с полями веса", len(c.weight_boxes), 4)
c.weight_boxes[0][1].setText("abc")
c.on_save_weights()
check("вес не число", c.crit_msg.text(), "Вес это положительное число, например 35.")
for i in range(4):
    c.weight_boxes[i][1].setText(["5", "5", "5", "85"][i])
c.on_save_weights()
check("веса приведены к единице", round(sum(x["weight"] for x in db.list_criteria(c.conn)), 4), 1)
check("простота ремонта получила 85 %", round(db.list_criteria(c.conn)[3]["weight"], 2), 0.85)
c.on_logout()
login("dispatcher", "disp123")
c.go_page("результаты")
c.on_calculate()
best = ""
best_score = ""
for r in range(c.res_table.rowCount()):
    if c.res_table.item(r, 5).text() == "1":
        best = c.res_table.item(r, 1).text()
        best_score = c.res_table.item(r, 2).text()
check("после смены весов лучший по баллу БЦ Восток", best, "БЦ Восток")
check("его новый балл", best_score, "7,25 из 10")
check("но очередь работ прежняя: правило R2 выше балла", c.res_table.item(0, 1).text(), "ЖК Зелёный двор")
c.go_page("история")
check("в истории два расчёта", c.hist_table.rowCount(), 2)
check("новый расчёт сверху", c.hist_table.item(0, 0).text(), "2")
c.hist_table.selectRow(1)
c.on_history_open()
c.app.processEvents()
check("открыли старый расчёт", c.current_view["calc"]["id"], 1)
check("страница результатов показывает его", c.res_table.item(0, 1).text(), "ЖК Зелёный двор")
c.on_logout()
check("после выхода показ расчёта сброшен", c.current_view, None)

print()
print("Прогноз датчиков (ИИ)")
login("dispatcher", "disp123")
c.go_page("прогноз")
check("в списке пять объектов", c.fc_object_box.count(), 5)
check("по умолчанию показания центра", c.fc_source_box.currentText(), "Показания центра")
check("у объекта без истории четыре датчика в таблице", c.fc_table.rowCount(), 4)
check("у них нет данных", c.fc_table.item(0, 1).text(), "нет")
check("сообщение про мало показаний", c.fc_msg.text().startswith("По этому объекту пока мало показаний"), True)
check("без прогноза кнопка DeepSeek недоступна", c.fc_api_button.isEnabled(), False)
c.fc_object_box.setCurrentIndex(1)
c.fc_source_box.setCurrentIndex(1)
c.on_forecast()
c.app.processEvents()
names = []
for r in range(c.fc_table.rowCount()):
    names.append(c.fc_table.item(r, 0).text())
check("датчики без «да или нет»", names, ["отопление", "горячая вода", "газ", "электричество"])
check("сообщение про мало данных пропало", c.fc_msg.text(), "")
check("горячая вода: последнее показание", c.fc_table.item(1, 1).text(), "56,1 °C")
check("горячая вода: наклон", c.fc_table.item(1, 2).text(), "-0,9 °C")
check("горячая вода: до границы нормы", c.fc_table.item(1, 3).text(), "уже вышло")
check("горячая вода: до границы аварии", c.fc_table.item(1, 4).text(), "через 7 показ.")
check("у ровного датчика наклон 0", c.fc_table.item(0, 2).text(), "0,0 °C")
check("выбрана самая опасная строка", c.fc_table.currentRow(), 1)
check("в объяснении есть совет", "Что делать:" in c.fc_text.text(), True)
check("в объяснении названа служба", "Сантехническая бригада" in c.fc_text.text(), True)
check("проверенный прогноз доступен для пояснения", c.fc_api_button.isEnabled(), True)
check("на графике четыре линии: показания, тренд, граница нормы и аварии", len(c.fc_chart.series()), 4)
c.fc_table.selectRow(0)
c.show_forecast(0)
check("у колеблющегося датчика на графике показания и тренд", len(c.fc_chart.series()), 2)
check("в тексте про ненадёжный тренд", "ненадёжен" in c.fc_text.text(), True)
c.fc_object_box.setCurrentIndex(2)
c.on_forecast()
check("Солнечный: электричество средний риск", c.fc_items[3]["risk"], "средний")
c.on_logout()
login("expert1", "expert1")
c.go_page("прогноз")
check("эксперт тоже видит прогноз", c.content.currentWidget() is c.holders["прогноз"], True)
c.on_logout()

print()
print("Глазик у пароля")
eyes = 0
for field in [c.password_field, c.reg_pass, c.reg_pass2, c.pw_old, c.pw_new, c.pw_new2, c.resident_ui.ai_key]:
    eyes += len(field.findChildren(QToolButton, "eye"))
check("глазик есть у всех семи полей", eyes, 7)
check("у обычного поля глазика нет", len(c.login_field.findChildren(QToolButton, "eye")), 0)
eye = c.password_field.findChildren(QToolButton, "eye")[0]
c.password_field.setText("secret123")
check("пароль скрыт", c.password_field.echoMode().name, "Password")
eye.click()
check("глазик показал пароль", c.password_field.echoMode().name, "Normal")
eye.click()
check("второе нажатие скрыло пароль", c.password_field.echoMode().name, "Password")
eye.click()
c.password_field.setText("")
check("после очистки поле снова скрыто", c.password_field.echoMode().name, "Password")
login("expert1", "expert1")
c.pw_old.setText("abc123")
c.on_logout()
check("при выходе поле старого пароля очищено", c.pw_old.text(), "")

print()
print("Итого: верно " + str(passed) + ", ошибок " + str(failed))

if failed:
    raise SystemExit(1)
