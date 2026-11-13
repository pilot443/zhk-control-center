import os
import sys
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase, QFont, QPen, QColor, QPainter, QBrush
from PySide6.QtCharts import QChart, QChartView, QLineSeries, QValueAxis
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QLineEdit,
                               QPushButton, QStackedWidget, QListWidget, QListWidgetItem, QTableWidget,
                               QTableWidgetItem, QHeaderView, QAbstractItemView,
                               QComboBox, QTextBrowser, QProgressBar, QFrame, QMessageBox, QFileDialog, QScrollArea, QSizePolicy)
import auth
import db
import advisor
import experts
import checks
import data
import ai

HERE = os.path.dirname(os.path.abspath(__file__))

COLORS = {
    "CANVAS": "#F3F4EF", "SURFACE": "#FFFFFF", "SURFACE_2": "#EEEFE9", "BORDER": "#E5E6DF",
    "BORDER_STRONG": "#C9CBC2", "TEXT": "#101211", "MUTED": "#5F6259", "FAINT": "#9B9E93",
    "ACCENT": "#B8443F", "ACCENT_HOVER": "#9F3935", "ACCENT_PRESSED": "#8A2F2B", "ACCENT_CONTAINER": "#F6EAE9",
    "WARN_TEXT": "#8A6100", "WARN_BG": "#FBF1D0", "GREEN": "#3F7A3A", "GREEN_BG": "#E4F0E2",
    "CHEVRON": os.path.join(HERE, "значки", "chevron-down.svg").replace("\\", "/"),
}

STYLE = """
QWidget { font-family: "Onest", "Segoe UI"; font-size: 14px; color: %(TEXT)s; }
QWidget#page { background: %(CANVAS)s; }
QScrollArea#scroll { background: %(CANVAS)s; border: none; }
QScrollArea#scroll > QWidget > QWidget { background: %(CANVAS)s; }
QFrame#card { background: %(SURFACE)s; border: 1px solid %(BORDER)s; border-radius: 20px; }
QFrame#sidebar { background: %(SURFACE)s; border-right: 1px solid %(BORDER)s; }
QLabel { background: transparent; border: none; }
QLabel#h1 { font-family: "Onest SemiBold"; font-size: 28px; }
QLabel#h2 { font-family: "Onest SemiBold"; font-size: 17px; }
QLabel#cardtitle { font-family: "Onest SemiBold"; font-size: 15px; }
QLabel#muted { color: %(MUTED)s; font-size: 13px; }
QLabel#small { color: %(MUTED)s; font-family: "Onest Medium"; font-size: 12px; }
QLabel#msg { color: %(ACCENT)s; font-size: 12px; }
QLabel#msg[good="true"] { color: %(GREEN)s; }
QLabel#warn { color: %(WARN_TEXT)s; background: %(WARN_BG)s; border-radius: 12px; padding: 10px 14px; font-size: 13px; }
QLabel#logo { background: %(ACCENT)s; color: #FFFFFF; border-radius: 8px; font-family: "Onest SemiBold"; font-size: 12px; }
QLabel#chip { background: %(SURFACE_2)s; color: %(MUTED)s; border-radius: 10px; padding: 2px 10px; font-family: "Onest SemiBold"; font-size: 12px; }
QLabel#chip[level="4"] { background: %(ACCENT_CONTAINER)s; color: %(ACCENT)s; }
QLabel#chip[level="3"] { background: %(WARN_BG)s; color: %(WARN_TEXT)s; }
QLabel#chip[level="ok"] { background: %(GREEN_BG)s; color: %(GREEN)s; }
QLineEdit { background: %(SURFACE)s; border: 1px solid %(BORDER_STRONG)s; border-radius: 12px; padding: 0 14px; min-height: 42px; }
QLineEdit:focus { border: 2px solid %(ACCENT)s; }
QPushButton { background: %(SURFACE)s; border: 1px solid %(BORDER_STRONG)s; border-radius: 14px; min-height: 42px; padding: 0 20px; font-family: "Onest SemiBold"; }
QPushButton:hover { background: %(SURFACE_2)s; }
QPushButton:disabled { color: %(FAINT)s; background: %(SURFACE_2)s; border: 1px solid %(BORDER)s; }
QPushButton#primary { background: %(ACCENT)s; color: #FFFFFF; border: none; }
QPushButton#primary:hover { background: %(ACCENT_HOVER)s; }
QPushButton#primary:pressed { background: %(ACCENT_PRESSED)s; }
QPushButton#soft { background: %(ACCENT_CONTAINER)s; color: %(ACCENT)s; border: none; }
QPushButton#soft:hover { background: #EFD9D7; }
QPushButton#ghost { background: transparent; border: none; color: %(MUTED)s; }
QListWidget#nav { background: transparent; border: none; outline: 0; }
QListWidget#nav::item { height: 40px; padding-left: 14px; border-radius: 12px; margin-bottom: 4px; }
QListWidget#nav::item:hover { background: %(SURFACE_2)s; }
QListWidget#nav::item:selected { background: %(ACCENT_CONTAINER)s; color: %(ACCENT)s; }
QTableWidget { background: %(SURFACE)s; border: none; outline: 0; selection-background-color: %(CANVAS)s; selection-color: %(TEXT)s; }
QTableWidget::item { padding: 0 8px; border-bottom: 1px solid %(BORDER)s; }
QTableWidget::item:selected { background: %(CANVAS)s; color: %(TEXT)s; }
QHeaderView::section { background: %(SURFACE)s; color: %(MUTED)s; border: none; border-bottom: 1px solid %(BORDER)s; padding: 10px 8px; font-family: "Onest Medium"; font-size: 12px; }
QComboBox { background: %(SURFACE)s; border: 1px solid %(BORDER_STRONG)s; border-radius: 10px; padding: 2px 8px; min-height: 32px; }
QComboBox::drop-down { border: none; width: 28px; }
QComboBox::down-arrow { image: url("%(CHEVRON)s"); width: 12px; height: 12px; }
QComboBox QAbstractItemView { background: %(SURFACE)s; selection-background-color: %(ACCENT_CONTAINER)s; selection-color: %(ACCENT)s; border: 1px solid %(BORDER)s; }
QTextBrowser { background: %(SURFACE)s; border: none; }
QProgressBar#bar { background: %(SURFACE_2)s; border: none; border-radius: 6px; min-height: 12px; max-height: 12px; }
QProgressBar#bar::chunk { background: %(ACCENT)s; border-radius: 6px; }
"""

NAMES = {"кабинет": "Мой кабинет", "оценки": "Оценки экспертов", "критерии": "Критерии и веса",
         "результаты": "Результаты", "прогноз": "Прогноз датчиков", "история": "История", "пользователи": "Пользователи"}

app = None
window = None
conn = None
user = None
outer = None
content = None
nav = None
pages = {}
holders = {}
fillers = {}
current_view = None
score_boxes = {}
forecast_objects = []
fc_items = []
weight_boxes = []
role_boxes = []


def make_label(text, name="", wrap=True):
    lab = QLabel(text)
    if name != "":
        lab.setObjectName(name)
    lab.setWordWrap(wrap)
    if name == "msg":
        lab.setVisible(False)
    return lab


def make_button(text, kind, handler):
    button = QPushButton(text)
    if kind != "":
        button.setObjectName(kind)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.clicked.connect(handler)
    return button


def make_card():
    card = QFrame()
    card.setObjectName("card")
    card.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
    lay = QVBoxLayout(card)
    lay.setContentsMargins(24, 24, 24, 24)
    lay.setSpacing(12)
    return card, lay


def make_field(placeholder, password=False):
    field = QLineEdit()
    field.setPlaceholderText(placeholder)
    if password:
        field.setEchoMode(QLineEdit.EchoMode.Password)
    return field


def with_caption(caption, widget):
    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(6)
    lay.addWidget(make_label(caption, "small"))
    lay.addWidget(widget)
    return box


def make_page(title, subtitle):
    page = QWidget()
    page.setObjectName("page")
    lay = QVBoxLayout(page)
    lay.setContentsMargins(40, 32, 40, 32)
    lay.setSpacing(20)
    head = QHBoxLayout()
    titles = QVBoxLayout()
    titles.setSpacing(4)
    titles.addWidget(make_label(title, "h1"))
    titles.addWidget(make_label(subtitle, "muted"))
    head.addLayout(titles, 1)
    lay.addLayout(head)
    return page, lay, head


def scrolled(page):
    area = QScrollArea()
    area.setObjectName("scroll")
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setWidget(page)
    return area


def make_table(headers, widths):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(52)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setShowGrid(False)
    table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    table.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    for i in range(len(widths)):
        if widths[i] > 0:
            table.horizontalHeader().setSectionResizeMode(i, QHeaderView.ResizeMode.Fixed)
            table.setColumnWidth(i, widths[i])
        else:
            table.horizontalHeader().setSectionResizeMode(i, QHeaderView.ResizeMode.Stretch)
    return table


def put_text(table, row, col, text):
    item = QTableWidgetItem(text)
    item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
    table.setItem(row, col, item)


def put_widget(table, row, col, widget):
    holder = QWidget()
    lay = QHBoxLayout(holder)
    lay.setContentsMargins(8, 6, 8, 6)
    lay.addWidget(widget)
    table.setCellWidget(row, col, holder)


def put_chip(table, row, col, text, level):
    chip = QLabel(text)
    chip.setObjectName("chip")
    chip.setProperty("level", str(level))
    holder = QWidget()
    lay = QHBoxLayout(holder)
    lay.setContentsMargins(8, 0, 8, 0)
    lay.addWidget(chip, 0, Qt.AlignmentFlag.AlignVCenter)
    lay.addStretch()
    table.setCellWidget(row, col, holder)


def make_chip(text, level):
    chip = QLabel(text)
    chip.setObjectName("chip")
    chip.setProperty("level", str(level))
    return chip


def set_message(label, text, good=False):
    label.setProperty("good", "true" if good else "false")
    label.style().unpolish(label)
    label.style().polish(label)
    label.setText(text)
    label.setVisible(text != "")


def fit_table(table, rows):
    table.setRowCount(rows)
    table.setFixedHeight(40 + 52 * rows + 4)


def fmt(value, digits=1):
    return str(round(value, digits)).replace(".", ",")


def ask(title, text):
    box = QMessageBox(window)
    box.setWindowTitle(title)
    box.setText(text)
    yes = box.addButton("Да", QMessageBox.ButtonRole.AcceptRole)
    box.addButton("Нет", QMessageBox.ButtonRole.RejectRole)
    box.exec()
    return box.clickedButton() == yes


def build_login():
    global login_field, password_field, login_error, login_info
    page = QWidget()
    page.setObjectName("page")
    lay = QVBoxLayout(page)
    lay.addStretch()
    row = QHBoxLayout()
    row.addStretch()
    card, box = make_card()
    card.setFixedWidth(440)
    box.setSpacing(14)
    logo = QLabel("ЖК")
    logo.setObjectName("logo")
    logo.setFixedSize(32, 32)
    logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
    box.addWidget(logo)
    box.addWidget(make_label("Вход в кабинет", "h2"))
    box.addWidget(make_label("Экспертная оценка объектов ЖК. Войдите или создайте аккаунт эксперта.", "muted"))
    login_field = make_field("Логин")
    password_field = make_field("Пароль", True)
    password_field.returnPressed.connect(on_login)
    login_field.returnPressed.connect(on_login)
    box.addWidget(with_caption("Логин", login_field))
    box.addWidget(with_caption("Пароль", password_field))
    login_error = make_label("", "msg")
    login_info = make_label("", "msg")
    box.addWidget(login_error)
    box.addWidget(login_info)
    box.addWidget(make_button("Войти", "primary", on_login))
    box.addWidget(make_button("Создать аккаунт", "", go_register))
    box.addWidget(make_label("Учебные аккаунты для проверки перечислены в файле README-кабинет.txt.", "muted"))
    row.addWidget(card)
    row.addStretch()
    lay.addLayout(row)
    lay.addStretch()
    return page


def build_register():
    global reg_login, reg_name, reg_email, reg_pass, reg_pass2, reg_error
    page = QWidget()
    page.setObjectName("page")
    lay = QVBoxLayout(page)
    lay.addStretch()
    row = QHBoxLayout()
    row.addStretch()
    card, box = make_card()
    card.setFixedWidth(440)
    box.setSpacing(12)
    box.addWidget(make_label("Регистрация", "h2"))
    box.addWidget(make_label("Новый пользователь получает роль «эксперт». Роль диспетчера или администратора назначает администратор.", "muted"))
    reg_login = make_field("Латинские буквы и цифры")
    reg_name = make_field("Как к вам обращаться")
    reg_email = make_field("имя@сайт.ру")
    reg_pass = make_field("Не короче 6 знаков, буквы и цифры", True)
    reg_pass2 = make_field("Повторите пароль", True)
    box.addWidget(with_caption("Логин", reg_login))
    box.addWidget(with_caption("Имя", reg_name))
    box.addWidget(with_caption("Почта", reg_email))
    box.addWidget(with_caption("Пароль", reg_pass))
    box.addWidget(with_caption("Повторите пароль", reg_pass2))
    reg_error = make_label("", "msg")
    box.addWidget(reg_error)
    box.addWidget(make_button("Создать аккаунт", "primary", on_register))
    box.addWidget(make_button("Назад ко входу", "ghost", go_login))
    row.addWidget(card)
    row.addStretch()
    lay.addLayout(row)
    lay.addStretch()
    return page


def go_login():
    set_message(login_error, "")
    outer.setCurrentIndex(0)


def go_register():
    set_message(reg_error, "")
    outer.setCurrentIndex(1)


def on_login():
    global user
    row, error = auth.login_user(conn, login_field.text(), password_field.text())
    if row is None:
        set_message(login_error, error)
        set_message(login_info, "")
        return
    user = dict(row)
    password_field.setText("")
    set_message(login_error, "")
    set_message(login_info, "")
    start_shell()


def on_register():
    row, error = auth.register(conn, reg_login.text(), reg_name.text(), reg_email.text(), reg_pass.text(), reg_pass2.text())
    if row is None:
        set_message(reg_error, error)
        return
    login_field.setText(row["login"])
    password_field.setText("")
    for field in [reg_login, reg_name, reg_email, reg_pass, reg_pass2]:
        field.setText("")
    go_login()
    set_message(login_info, "Аккаунт создан. Введите пароль и войдите.", True)


def on_logout():
    global user, current_view
    user = None
    current_view = None
    set_message(login_info, "")
    outer.setCurrentIndex(0)


def build_shell():
    global nav, content, side_name, side_role_box
    shell = QWidget()
    lay = QHBoxLayout(shell)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(0)
    side = QFrame()
    side.setObjectName("sidebar")
    side.setFixedWidth(248)
    sl = QVBoxLayout(side)
    sl.setContentsMargins(20, 28, 20, 24)
    sl.setSpacing(0)
    brand = QHBoxLayout()
    logo = QLabel("ЖК")
    logo.setObjectName("logo")
    logo.setFixedSize(32, 32)
    logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
    brand.addWidget(logo)
    names = QVBoxLayout()
    names.setSpacing(0)
    names.addWidget(make_label("Кабинет", "h2", False))
    names.addWidget(make_label("Экспертная оценка", "muted", False))
    brand.addLayout(names)
    brand.addStretch()
    sl.addLayout(brand)
    sl.addSpacing(24)
    nav = QListWidget()
    nav.setObjectName("nav")
    nav.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    nav.currentRowChanged.connect(on_nav)
    sl.addWidget(nav, 1)
    side_name = make_label("", "cardtitle")
    sl.addWidget(side_name)
    side_role_box = QHBoxLayout()
    side_role_box.setContentsMargins(0, 6, 0, 12)
    sl.addLayout(side_role_box)
    sl.addWidget(make_button("Выйти", "", on_logout))
    lay.addWidget(side)
    content = QStackedWidget()
    lay.addWidget(content, 1)
    pages["кабинет"] = build_cabinet()
    pages["оценки"] = build_scores()
    pages["критерии"] = build_criteria()
    pages["результаты"] = build_results()
    pages["прогноз"] = build_forecast()
    pages["история"] = build_history()
    pages["пользователи"] = build_users()
    for key in pages:
        holders[key] = scrolled(pages[key])
        content.addWidget(holders[key])
    fillers["кабинет"] = fill_cabinet
    fillers["оценки"] = fill_scores
    fillers["критерии"] = fill_criteria
    fillers["результаты"] = fill_results
    fillers["прогноз"] = fill_forecast
    fillers["история"] = fill_history
    fillers["пользователи"] = fill_users
    return shell


def start_shell():
    side_name.setText(user["name"])
    clear_layout(side_role_box)
    side_role_box.addWidget(make_chip(user["role"], "4" if user["role"] == auth.ADMIN else "0"))
    side_role_box.addStretch()
    nav.blockSignals(True)
    nav.clear()
    for key in auth.PAGES[user["role"]]:
        item = QListWidgetItem(NAMES[key])
        item.setData(Qt.ItemDataRole.UserRole, key)
        nav.addItem(item)
    nav.blockSignals(False)
    outer.setCurrentIndex(2)
    nav.setCurrentRow(0)
    on_nav(0)


def go_page(key):
    for row in range(nav.count()):
        if nav.item(row).data(Qt.ItemDataRole.UserRole) == key:
            nav.setCurrentRow(row)
            return


def on_nav(row):
    if row < 0 or user is None:
        return
    key = nav.item(row).data(Qt.ItemDataRole.UserRole)
    content.setCurrentWidget(holders[key])
    fillers[key]()


def build_cabinet():
    global cab_login, cab_created, cab_role_row, cab_name, cab_email, cab_msg, pw_old, pw_new, pw_new2, pw_msg, cab_rights
    page, lay, head = make_page("Мой кабинет", "Ваши данные, пароль и то, что доступно вашей роли.")
    cols = QHBoxLayout()
    cols.setSpacing(24)
    left, ll = make_card()
    ll.addWidget(make_label("Профиль", "cardtitle"))
    info = QGridLayout()
    info.setHorizontalSpacing(24)
    info.addWidget(make_label("Логин", "small"), 0, 0)
    info.addWidget(make_label("Роль", "small"), 0, 1)
    info.addWidget(make_label("Зарегистрирован", "small"), 0, 2)
    cab_login = make_label("", "", False)
    cab_created = make_label("", "", False)
    cab_role_row = QHBoxLayout()
    cab_role_row.setContentsMargins(0, 0, 0, 0)
    info.addWidget(cab_login, 1, 0)
    info.addLayout(cab_role_row, 1, 1)
    info.addWidget(cab_created, 1, 2)
    ll.addLayout(info)
    cab_name = make_field("Имя")
    cab_email = make_field("имя@сайт.ру")
    ll.addWidget(with_caption("Имя", cab_name))
    ll.addWidget(with_caption("Почта", cab_email))
    cab_msg = make_label("", "msg")
    ll.addWidget(cab_msg)
    row = QHBoxLayout()
    row.addWidget(make_button("Сохранить профиль", "primary", on_save_profile))
    row.addStretch()
    ll.addLayout(row)
    ll.addStretch()
    right, rl = make_card()
    rl.addWidget(make_label("Смена пароля", "cardtitle"))
    pw_old = make_field("Старый пароль", True)
    pw_new = make_field("Не короче 6 знаков, буквы и цифры", True)
    pw_new2 = make_field("Повторите новый пароль", True)
    rl.addWidget(with_caption("Старый пароль", pw_old))
    rl.addWidget(with_caption("Новый пароль", pw_new))
    rl.addWidget(with_caption("Повторите новый пароль", pw_new2))
    pw_msg = make_label("", "msg")
    rl.addWidget(pw_msg)
    row = QHBoxLayout()
    row.addWidget(make_button("Сменить пароль", "", on_change_password))
    row.addStretch()
    rl.addLayout(row)
    rl.addStretch()
    cols.addWidget(left, 1)
    cols.addWidget(right, 1)
    lay.addLayout(cols)
    rights, rg = make_card()
    rg.addWidget(make_label("Что доступно вашей роли", "cardtitle"))
    cab_rights = make_label("", "")
    rg.addWidget(cab_rights)
    lay.addWidget(rights)
    lay.addStretch()
    return page


def fill_cabinet():
    global user
    user = dict(db.get_user(conn, user["id"]))
    cab_login.setText(user["login"])
    cab_created.setText(user["created"][:10])
    clear_layout(cab_role_row)
    cab_role_row.addWidget(make_chip(user["role"], "4" if user["role"] == auth.ADMIN else "0"))
    cab_role_row.addStretch()
    cab_name.setText(user["name"])
    cab_email.setText(user["email"])
    cab_rights.setText(auth.ROLE_TEXT[user["role"]])
    side_name.setText(user["name"])
    set_message(cab_msg, "")
    set_message(pw_msg, "")


def on_save_profile():
    error = auth.save_profile(conn, user["id"], cab_name.text(), cab_email.text())
    if error != "":
        set_message(cab_msg, error)
        return
    fill_cabinet()
    set_message(cab_msg, "Профиль сохранён.", True)


def on_change_password():
    error = auth.change_password(conn, user["id"], pw_old.text(), pw_new.text(), pw_new2.text())
    if error != "":
        set_message(pw_msg, error)
        return
    pw_old.setText("")
    pw_new.setText("")
    pw_new2.setText("")
    set_message(pw_msg, "Пароль изменён.", True)


def build_scores():
    global score_cards, score_card_layout, score_table_holder, score_info, score_msg, score_save_row, progress_card, progress_table, legend_label
    page, lay, head = make_page("Оценки экспертов", "Каждый эксперт ставит объектам баллы от 1 до 10 по четырём критериям. Чем выше балл, тем важнее заняться объектом.")
    score_card, score_card_layout = make_card()
    score_info = make_label("", "muted")
    score_card_layout.addWidget(score_info)
    score_table_holder = QVBoxLayout()
    score_card_layout.addLayout(score_table_holder)
    score_msg = make_label("", "msg")
    score_card_layout.addWidget(score_msg)
    score_save_row = QHBoxLayout()
    score_save_row.addWidget(make_button("Сохранить оценки", "primary", on_save_scores))
    score_save_row.addStretch()
    score_card_layout.addLayout(score_save_row)
    lay.addWidget(score_card)
    progress_card, pl = make_card()
    pl.addWidget(make_label("Ход оценки", "cardtitle"))
    progress_table = make_table(["Эксперт", "Заполнено", "Статус"], [0, 160, 200])
    pl.addWidget(progress_table)
    lay.addWidget(progress_card)
    legend_card, gl = make_card()
    gl.addWidget(make_label("Что значат критерии", "cardtitle"))
    legend_label = make_label("", "")
    gl.addWidget(legend_label)
    lay.addWidget(legend_card)
    lay.addStretch()
    score_cards = [score_card, progress_card]
    return page


def clear_layout(layout):
    while layout.count() > 0:
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()


def fill_scores():
    global score_boxes
    advisor.refresh_alternatives(conn)
    alts = db.list_alternatives(conn)
    criteria = db.list_criteria(conn)
    legend = ""
    for crit in criteria:
        legend = legend + "<b>" + crit["name"] + ".</b> " + crit["hint"] + "<br>"
    legend_label.setText(legend)
    set_message(score_msg, "")
    clear_layout(score_table_holder)
    score_boxes = {}
    is_expert = auth.can(user["role"], "оценивать")
    score_cards[0].setVisible(is_expert)
    score_cards[1].setVisible(not is_expert)
    if is_expert:
        own = db.scores_of_expert(conn, user["id"])
        headers = ["Объект"]
        widths = [0]
        for crit in criteria:
            headers.append(crit["name"])
            widths.append(150)
        table = make_table(headers, widths)
        table.setRowCount(len(alts))
        table.setFixedHeight(40 + 52 * len(alts) + 4)
        for r in range(len(alts)):
            put_text(table, r, 0, alts[r]["name"])
            for c in range(len(criteria)):
                box = QComboBox()
                box.addItem("не задано")
                for number in range(experts.SCALE_MIN, experts.SCALE_MAX + 1):
                    box.addItem(str(number))
                box.setCurrentIndex(own.get((alts[r]["id"], criteria[c]["id"]), 0))
                put_widget(table, r, c + 1, box)
                score_boxes[(alts[r]["id"], criteria[c]["id"])] = box
        score_table_holder.addWidget(table)
        score_info.setText("Вы вошли как эксперт. Заполнено " + str(len(own)) + " из " + str(len(alts) * len(criteria)) + ". «Не задано» значит, что оценки пока нет.")
    else:
        rows = advisor.progress(conn)
        fit_table(progress_table, len(rows))
        for r in range(len(rows)):
            put_text(progress_table, r, 0, rows[r]["name"])
            put_text(progress_table, r, 1, str(rows[r]["done"]) + " из " + str(rows[r]["need"]))
            put_chip(progress_table, r, 2, rows[r]["status"], "ok" if rows[r]["status"] == "готов" else "3" if rows[r]["status"] == "не закончил" else "0")


def on_save_scores():
    values = {}
    for key in score_boxes:
        values[key] = score_boxes[key].currentIndex()
    saved = advisor.save_expert_scores(conn, user["id"], values)
    set_message(score_msg, "Сохранено оценок: " + str(saved) + " из " + str(len(values)) + ".", True)
    score_info.setText("Вы вошли как эксперт. Заполнено " + str(saved) + " из " + str(len(values)) + ". «Не задано» значит, что оценки пока нет.")


def build_criteria():
    global crit_table, crit_msg, crit_save
    page, lay, head = make_page("Критерии и веса", "По каким критериям эксперты оценивают объекты и насколько каждый критерий важен.")
    card, cl = make_card()
    crit_table = make_table(["Критерий", "Что оценивать", "Вес"], [200, 0, 160])
    cl.addWidget(crit_table)
    crit_msg = make_label("", "msg")
    cl.addWidget(crit_msg)
    row = QHBoxLayout()
    crit_save = make_button("Сохранить веса", "primary", on_save_weights)
    row.addWidget(crit_save)
    row.addStretch()
    cl.addLayout(row)
    lay.addWidget(card)
    lay.addWidget(make_label("Балл объекта это сумма средних оценок экспертов, умноженных на веса. Веса может менять только администратор, сумма сама приводится к 100 %.", "muted"))
    lay.addStretch()
    return page


def fill_criteria():
    global weight_boxes
    criteria = db.list_criteria(conn)
    total = 0
    for crit in criteria:
        total = total + crit["weight"]
    fit_table(crit_table, len(criteria))
    crit_table.verticalHeader().setDefaultSectionSize(64)
    crit_table.setFixedHeight(40 + 64 * len(criteria) + 4)
    weight_boxes = []
    can_edit = auth.can(user["role"], "веса")
    for r in range(len(criteria)):
        put_text(crit_table, r, 0, criteria[r]["name"])
        put_text(crit_table, r, 1, criteria[r]["hint"])
        percent = criteria[r]["weight"] / total * 100
        if can_edit:
            box = QLineEdit(fmt(percent))
            put_widget(crit_table, r, 2, box)
            weight_boxes.append((criteria[r]["id"], box))
        else:
            put_text(crit_table, r, 2, fmt(percent) + " %")
    crit_save.setVisible(can_edit)
    set_message(crit_msg, "")


def on_save_weights():
    values = []
    for crit_id, box in weight_boxes:
        if not checks.is_number(box.text()) or checks.to_number(box.text()) <= 0:
            set_message(crit_msg, "Вес это положительное число, например 35.")
            return
        values.append(checks.to_number(box.text()))
    total = sum(values)
    for i in range(len(weight_boxes)):
        db.set_weight(conn, weight_boxes[i][0], values[i] / total)
    fill_criteria()
    set_message(crit_msg, "Веса сохранены, сумма приведена к 100 %. Новые веса действуют со следующего расчёта.", True)


def build_results():
    global res_calc_button, res_csv_button, res_info, res_note, res_table, res_text, res_msg
    page, lay, head = make_page("Результаты и рекомендации", "Балл экспертов, очередь работ и объяснение: какие критерии и правила привели к выводу.")
    res_calc_button = make_button("Рассчитать", "primary", on_calculate)
    res_csv_button = make_button("Сохранить в CSV", "", on_save_csv)
    head.addWidget(res_csv_button)
    head.addWidget(res_calc_button)
    res_msg = make_label("", "msg")
    lay.addWidget(res_msg)
    res_info = make_label("", "muted")
    lay.addWidget(res_info)
    res_note = make_label("", "warn")
    lay.addWidget(res_note)
    card, cl = make_card()
    res_table = make_table(["Очередь работ", "Объект", "Балл экспертов", "Шкала", "Рекомендация", "Место по баллу"], [135, 0, 120, 120, 170, 125])
    res_table.currentCellChanged.connect(on_result_row)
    cl.addWidget(res_table)
    lay.addWidget(card)
    text_card, tl = make_card()
    tl.addWidget(make_label("Почему так", "cardtitle"))
    res_text = QTextBrowser()
    res_text.setMinimumHeight(380)
    tl.addWidget(res_text)
    text_card.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
    lay.addWidget(text_card, 1)
    return page


def fill_results():
    can_count = auth.can(user["role"], "считать")
    res_calc_button.setVisible(can_count)
    set_message(res_msg, "")
    calc_id = current_calc_id()
    if calc_id == 0:
        show_calculation(0)
    else:
        show_calculation(calc_id)


def current_calc_id():
    if current_view is not None:
        return current_view["calc"]["id"]
    return db.last_calculation_id(conn)


def on_calculate():
    advisor.refresh_alternatives(conn)
    calc_id, error = advisor.calculate(conn, user["id"])
    if error != "":
        set_message(res_msg, error)
        return
    show_calculation(calc_id)
    set_message(res_msg, "Расчёт выполнен и записан в историю.", True)


def show_calculation(calc_id):
    global current_view
    res_table.blockSignals(True)
    res_table.setRowCount(0)
    res_table.blockSignals(False)
    res_text.setHtml("")
    if calc_id == 0:
        current_view = None
        res_csv_button.setEnabled(False)
        res_note.setVisible(False)
        if auth.can(user["role"], "считать"):
            res_info.setText("Расчёта пока нет. Когда три эксперта заполнят оценки, нажмите «Рассчитать».")
        else:
            res_info.setText("Расчёта пока нет. Его запускает диспетчер или администратор, когда три эксперта закончат оценки.")
        return
    current_view = advisor.result_view(conn, calc_id)
    calc = current_view["calc"]
    items = current_view["items"]
    res_csv_button.setEnabled(True)
    w = calc["concordance"]
    if w is None:
        agree = "согласованность не определить"
    else:
        agree = "согласованность экспертов W = " + fmt(w, 2) + " (" + experts.concordance_word(w) + ")"
    res_info.setText("Расчёт № " + str(calc["id"]) + " от " + calc["created"] + ". Посчитал: " + calc["author"] + ". Экспертов: " + str(calc["experts"]) + ", " + agree + ".")
    res_note.setVisible(calc["note"] != "")
    res_note.setText("Внимание: " + calc["note"] + ".")
    res_table.blockSignals(True)
    res_table.setRowCount(len(items))
    for r in range(len(items)):
        res = items[r]["result"]
        put_text(res_table, r, 0, str(res["place"]))
        put_text(res_table, r, 1, res["alt_name"])
        put_text(res_table, r, 2, fmt(res["score"], 2) + " из 10")
        bar = QProgressBar()
        bar.setObjectName("bar")
        bar.setRange(0, 100)
        bar.setValue(int(res["score"] * 10))
        bar.setTextVisible(False)
        put_widget(res_table, r, 3, bar)
        label = res["recommendation"].split(":")[0]
        put_chip(res_table, r, 4, label, str(res["level"]))
        put_text(res_table, r, 5, str(res["rank"]))
    res_table.blockSignals(False)
    fit_table(res_table, len(items))
    res_table.selectRow(0)
    show_explanation(0)


def on_result_row(row, col, prev_row, prev_col):
    if row >= 0:
        show_explanation(row)


def show_explanation(row):
    if current_view is None or row < 0 or row >= len(current_view["items"]):
        return
    item = current_view["items"][row]
    res = item["result"]
    html = "<h3>" + res["alt_name"] + "</h3>"
    html = html + "<p>Балл экспертов <b>" + fmt(res["score"], 2) + " из 10</b>, место по баллу " + str(res["rank"]) + " из " + str(len(current_view["items"])) + ". Место в очереди работ: " + str(res["place"]) + ".</p>"
    html = html + "<p><b>Как получился балл.</b> Средняя оценка трёх экспертов по критерию умножается на вес критерия.</p>"
    html = html + "<table cellspacing='0' cellpadding='6'><tr><th align='left'>Критерий</th><th align='left'>Средняя оценка</th><th align='left'>Вес</th><th align='left'>Вклад в балл</th><th align='left'>Разброс экспертов</th></tr>"
    total_weight = 0
    for part in item["parts"]:
        total_weight = total_weight + part["weight"]
    for part in item["parts"]:
        share = part["weight"] / total_weight
        html = html + "<tr><td>" + part["crit_name"] + "</td><td>" + fmt(part["average"], 2) + "</td><td>" + fmt(share * 100, 0) + " %</td><td>" + fmt(part["average"] * share, 2) + "</td><td>" + str(part["spread"]) + "</td></tr>"
    html = html + "</table>"
    html = html + "<p><b>Какие правила сработали.</b></p>"
    for rule in item["fired"]:
        html = html + "<p>" + rule["code"] + ". <b>ЕСЛИ</b> " + rule["if_text"] + ", <b>ТО</b> " + rule["then_text"] + ".</p>"
    html = html + "<p><b>Рекомендация:</b> " + res["recommendation"] + ".</p>"
    res_text.setHtml(html)


def on_save_csv():
    if current_view is None:
        return
    path, chosen = QFileDialog.getSaveFileName(window, "Сохранить результаты", "результаты-расчёт-" + str(current_view["calc"]["id"]) + ".csv", "Таблица CSV (*.csv)")
    if path == "":
        return
    f = open(path, "w", encoding="utf-8-sig")
    f.write("Очередь работ;Объект;Балл экспертов;Место по баллу;Рекомендация\n")
    for item in current_view["items"]:
        res = item["result"]
        f.write(str(res["place"]) + ";" + checks.safe_cell(res["alt_name"]) + ";" + fmt(res["score"], 2) + ";" + str(res["rank"]) + ";" + checks.safe_cell(res["recommendation"]) + "\n")
    f.close()
    set_message(res_msg, "Результаты сохранены в файл " + path, True)


def build_forecast():
    global fc_object_box, fc_source_box, fc_msg, fc_table, fc_chart, fc_chart_view, fc_text
    page, lay, head = make_page("Прогноз датчиков", "Простая модель ИИ ищет тренд в последних показаниях датчика и предупреждает, что показание выйдет за норму, раньше чем это случится.")
    controls, cl = make_card()
    row = QHBoxLayout()
    row.setSpacing(16)
    fc_object_box = QComboBox()
    fc_object_box.setMinimumWidth(260)
    fc_source_box = QComboBox()
    fc_source_box.addItems(["Показания центра", "Учебные показания (демо)"])
    fc_source_box.setMinimumWidth(260)
    row.addWidget(with_caption("Объект", fc_object_box))
    row.addWidget(with_caption("Откуда показания", fc_source_box))
    run = make_button("Построить прогноз", "primary", on_forecast)
    row.addWidget(run, 0, Qt.AlignmentFlag.AlignBottom)
    row.addStretch()
    cl.addLayout(row)
    fc_msg = make_label("", "msg")
    cl.addWidget(fc_msg)
    lay.addWidget(controls)
    table_card, tl = make_card()
    fc_table = make_table(["Датчик", "Сейчас", "За показание", "До границы нормы", "До границы аварии", "Риск", "Надёжность"], [130, 90, 110, 140, 150, 110, 0])
    fc_table.currentCellChanged.connect(on_forecast_row)
    tl.addWidget(fc_table)
    lay.addWidget(table_card)
    detail, dl = make_card()
    dl.addWidget(make_label("Почему так", "cardtitle"))
    fc_chart = QChart()
    fc_chart.setBackgroundRoundness(0)
    fc_chart.legend().setAlignment(Qt.AlignmentFlag.AlignBottom)
    fc_chart_view = QChartView(fc_chart)
    fc_chart_view.setRenderHint(QPainter.RenderHint.Antialiasing)
    fc_chart_view.setFrameShape(QFrame.Shape.NoFrame)
    fc_chart_view.setBackgroundBrush(QBrush(QColor(COLORS["SURFACE"])))
    fc_chart.setBackgroundBrush(QBrush(QColor(COLORS["SURFACE"])))
    fc_chart.setBackgroundPen(QPen(QColor(COLORS["SURFACE"])))
    fc_chart_view.setMinimumHeight(300)
    dl.addWidget(fc_chart_view)
    fc_text = make_label("", "")
    dl.addWidget(fc_text)
    dl.addWidget(make_label("Как это работает и чего модель не умеет. " + ai.LIMITS_TEXT, "muted"))
    lay.addWidget(detail)
    lay.addStretch()
    return page


def fill_forecast():
    global forecast_objects
    objects, tickets = advisor.read_center()
    forecast_objects = objects
    keep = fc_object_box.currentIndex()
    fc_object_box.blockSignals(True)
    fc_object_box.clear()
    for obj in objects:
        fc_object_box.addItem(obj["name"])
    if keep >= 0 and keep < len(objects):
        fc_object_box.setCurrentIndex(keep)
    fc_object_box.blockSignals(False)
    on_forecast()


def steps_cell(item, steps):
    if not item["ok"] or item["r2"] is None or steps is None:
        return "нет"
    if steps == 0:
        return "уже вышло"
    if steps > 99:
        return "очень нескоро"
    return "через " + str(int(steps) + 1) + " показ."


def on_forecast():
    global fc_items
    fc_items = []
    index = fc_object_box.currentIndex()
    if index < 0 or index >= len(forecast_objects):
        return
    obj = forecast_objects[index]
    if fc_source_box.currentIndex() == 1:
        obj = ai.demo_object(obj)
    fc_items = ai.forecast_object(obj)
    fc_table.blockSignals(True)
    fc_table.setRowCount(0)
    fit_table(fc_table, len(fc_items))
    best = 0
    best_level = -1
    ready = 0
    for r in range(len(fc_items)):
        item = fc_items[r]
        unit = data.UNITS[item["kind"]]
        put_text(fc_table, r, 0, item["kind"])
        if item["ok"]:
            ready += 1
            put_text(fc_table, r, 1, str(round(item["current"], 1)) + unit)
            sign = ""
            if item["slope"] >= 0.005:
                sign = "+"
            elif item["slope"] <= -0.005:
                sign = "-"
            put_text(fc_table, r, 2, sign + ai.num(abs(item["slope"]), 2) + unit)
        else:
            put_text(fc_table, r, 1, "нет")
            put_text(fc_table, r, 2, "нет")
        put_text(fc_table, r, 3, steps_cell(item, item["to_warning"]))
        put_text(fc_table, r, 4, steps_cell(item, item["to_alarm"]))
        chip_level = {3: "4", 2: "3", 1: "0", 0: "0"}[item["level"]]
        put_chip(fc_table, r, 5, item["risk"], chip_level)
        if item["trust"] != "":
            put_text(fc_table, r, 6, item["trust"])
        else:
            put_text(fc_table, r, 6, "нет")
        if item["level"] > best_level:
            best_level = item["level"]
            best = r
    fc_table.blockSignals(False)
    if ready == 0:
        set_message(fc_msg, "По этому объекту пока мало показаний (нужно не меньше " + str(ai.MIN_POINTS) + "). Запустите эмулятор в автоматическом режиме или выберите «Учебные показания».")
    else:
        set_message(fc_msg, "")
    if len(fc_items) > 0:
        fc_table.selectRow(best)
        show_forecast(best)


def on_forecast_row(row, col, prev_row, prev_col):
    if row >= 0:
        show_forecast(row)


def show_forecast(row):
    if row < 0 or row >= len(fc_items):
        return
    item = fc_items[row]
    text = "<b>" + item["kind"].capitalize() + ".</b> " + item["text"]
    if item["advice"] != "":
        text = text + "<br><b>Что делать:</b> " + item["advice"]
    fc_text.setText(text)
    draw_forecast_chart(item)


def draw_forecast_chart(item):
    fc_chart.removeAllSeries()
    for axis in fc_chart.axes():
        fc_chart.removeAxis(axis)
    values = item["values"]
    n = len(values)
    if n == 0:
        return
    series_list = []
    history = QLineSeries()
    history.setName("Показания")
    pen = QPen(QColor(COLORS["TEXT"]))
    pen.setWidth(3)
    history.setPen(pen)
    for i in range(n):
        history.append(i + 1, values[i])
    series_list.append(history)
    last_x = n + ai.HORIZON
    low = min(values)
    high = max(values)
    has_trend = item["ok"] and item["r2"] is not None
    if has_trend:
        trend = QLineSeries()
        trend.setName("Тренд и прогноз на " + str(ai.HORIZON) + " показаний")
        pen = QPen(QColor(COLORS["ACCENT"]))
        pen.setWidth(2)
        pen.setStyle(Qt.PenStyle.DashLine)
        trend.setPen(pen)
        for x in range(1, last_x + 1):
            trend.append(x, item["intercept"] + item["slope"] * (x - 1))
        series_list.append(trend)
        end_value = item["intercept"] + item["slope"] * (last_x - 1)
        low = min(low, end_value)
        high = max(high, end_value)
    span = high - low
    if span == 0:
        span = 1
    limits = []
    if has_trend and item["r2"] >= ai.R2_WEAK:
        limits = [(item["warning_limit"], "Граница нормы", COLORS["WARN_TEXT"], Qt.PenStyle.DashLine),
                  (item["alarm_limit"], "Граница аварии", COLORS["ACCENT"], Qt.PenStyle.SolidLine)]
    shown = []
    for value, name, color, style in limits:
        if value is not None and value >= low - span and value <= high + span:
            shown.append((value, name, color, style))
    for value, name, color, style in shown:
        low = min(low, value)
        high = max(high, value)
        line = QLineSeries()
        line.setName(name)
        pen = QPen(QColor(color))
        pen.setWidth(2)
        pen.setStyle(style)
        line.setPen(pen)
        line.append(1, value)
        line.append(last_x, value)
        series_list.append(line)
    pad = (high - low) * 0.08
    if pad == 0:
        pad = 1
    axis_x = QValueAxis()
    axis_x.setRange(1, last_x)
    axis_x.setLabelFormat("%d")
    axis_x.setTitleText("Номер показания (справа прогноз)")
    axis_y = QValueAxis()
    axis_y.setRange(low - pad, high + pad)
    axis_y.setLabelFormat("%.1f")
    fc_chart.addAxis(axis_x, Qt.AlignmentFlag.AlignBottom)
    fc_chart.addAxis(axis_y, Qt.AlignmentFlag.AlignLeft)
    for series in series_list:
        fc_chart.addSeries(series)
        series.attachAxis(axis_x)
        series.attachAxis(axis_y)


def build_history():
    global hist_table, hist_msg
    page, lay, head = make_page("История расчётов", "Все прошлые расчёты. Выберите строку и откройте результаты.")
    head.addWidget(make_button("Открыть выбранный", "primary", on_history_open))
    card, cl = make_card()
    hist_table = make_table(["№", "Дата", "Кто посчитал", "Экспертов", "Согласованность", "Первый в очереди", "Заметка"], [50, 150, 120, 100, 140, 170, 0])
    hist_table.cellDoubleClicked.connect(on_history_double)
    cl.addWidget(hist_table)
    lay.addWidget(card)
    hist_msg = make_label("", "msg")
    lay.addWidget(hist_msg)
    lay.addStretch()
    return page


def fill_history():
    rows = db.list_calculations(conn)
    hist_table.setRowCount(len(rows))
    hist_table.setFixedHeight(40 + 52 * max(len(rows), 1) + 4)
    for r in range(len(rows)):
        calc = rows[r]
        results = db.results_of(conn, calc["id"])
        first = ""
        if len(results) > 0:
            first = results[0]["alt_name"]
        w = calc["concordance"]
        word = "не определить"
        if w is not None:
            word = fmt(w, 2) + " (" + experts.concordance_word(w) + ")"
        put_text(hist_table, r, 0, str(calc["id"]))
        put_text(hist_table, r, 1, calc["created"])
        put_text(hist_table, r, 2, calc["author"])
        put_text(hist_table, r, 3, str(calc["experts"]))
        put_text(hist_table, r, 4, word)
        put_text(hist_table, r, 5, first)
        note = calc["note"]
        if "демо" in note:
            note = "есть демо-оценки"
        put_text(hist_table, r, 6, note)
    set_message(hist_msg, "" if len(rows) > 0 else "Расчётов ещё не было.")


def open_calc_from_row(row):
    global current_view
    if row < 0:
        set_message(hist_msg, "Сначала выберите строку.")
        return
    calc_id = int(hist_table.item(row, 0).text())
    current_view = advisor.result_view(conn, calc_id)
    go_page("результаты")


def on_history_open():
    open_calc_from_row(hist_table.currentRow())


def on_history_double(row, col):
    open_calc_from_row(row)


def build_users():
    global users_table, users_msg, tools_msg
    page, lay, head = make_page("Пользователи", "Роли пользователей и служебные действия администратора.")
    head.addWidget(make_button("Сохранить роли", "primary", on_save_roles))
    card, cl = make_card()
    users_table = make_table(["Логин", "Имя", "Почта", "Роль", "Создан"], [150, 200, 0, 190, 130])
    cl.addWidget(users_table)
    users_msg = make_label("", "msg")
    cl.addWidget(users_msg)
    lay.addWidget(card)
    tools, tl = make_card()
    tl.addWidget(make_label("Служебное", "cardtitle"))
    tl.addWidget(make_label("Учебные оценки нужны, чтобы показать работу модуля без живых экспертов: они записываются трём экспертам и в расчёте помечаются как демо. Настоящие оценки эксперты ставят сами, это перезаписывает демо.", "muted"))
    row = QHBoxLayout()
    row.addWidget(make_button("Заполнить учебными оценками", "", on_fill_demo))
    row.addWidget(make_button("Очистить все оценки", "soft", on_clear_scores))
    row.addWidget(make_button("Обновить объекты из центра", "", on_refresh_objects))
    row.addStretch()
    tl.addLayout(row)
    tools_msg = make_label("", "msg")
    tl.addWidget(tools_msg)
    lay.addWidget(tools)
    lay.addStretch()
    return page


def fill_users():
    global role_boxes
    rows = db.list_users(conn)
    users_table.setRowCount(len(rows))
    users_table.setFixedHeight(40 + 52 * len(rows) + 4)
    role_boxes = []
    for r in range(len(rows)):
        put_text(users_table, r, 0, rows[r]["login"])
        put_text(users_table, r, 1, rows[r]["name"])
        put_text(users_table, r, 2, rows[r]["email"])
        box = QComboBox()
        box.addItems(auth.ROLES)
        box.setCurrentText(rows[r]["role"])
        put_widget(users_table, r, 3, box)
        role_boxes.append((rows[r]["id"], rows[r]["role"], box))
        put_text(users_table, r, 4, rows[r]["created"][:10])
    set_message(users_msg, "")
    set_message(tools_msg, "")


def on_save_roles():
    changed = 0
    for user_id, old_role, box in role_boxes:
        if box.currentText() != old_role:
            error = auth.change_role(conn, user, user_id, box.currentText())
            if error != "":
                fill_users()
                set_message(users_msg, error)
                return
            changed += 1
    fill_users()
    set_message(users_msg, "Роли сохранены, изменено: " + str(changed) + ".", True)


def on_fill_demo():
    if not ask("Учебные оценки", "Оценки трёх экспертов будут заменены учебными. Продолжить?"):
        return
    count, error = advisor.fill_demo(conn)
    if error != "":
        set_message(tools_msg, error)
        return
    set_message(tools_msg, "Записано учебных оценок: " + str(count) + ". Теперь диспетчер может нажать «Рассчитать».", True)


def on_clear_scores():
    if not ask("Очистить оценки", "Все оценки всех экспертов будут удалены. История расчётов останется. Продолжить?"):
        return
    db.clear_scores(conn)
    set_message(tools_msg, "Оценки очищены.", True)


def on_refresh_objects():
    count = advisor.refresh_alternatives(conn)
    set_message(tools_msg, "Объектов в сравнении: " + str(count) + ".", True)


def load_fonts():
    for name in ["Onest-Regular.ttf", "Onest-Medium.ttf", "Onest-SemiBold.ttf"]:
        path = os.path.join(HERE, "шрифты", name)
        if os.path.exists(path):
            QFontDatabase.addApplicationFont(path)


def start(db_path=None):
    global app, window, conn, outer
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    load_fonts()
    base_font = QFont("Onest")
    base_font.setPixelSize(13)
    app.setFont(base_font)
    app.setStyleSheet(STYLE % COLORS)
    conn = advisor.open_database(db_path)
    window = QWidget()
    window.setObjectName("page")
    window.setWindowTitle("Кабинет и экспертная оценка · ЖК")
    window.resize(1240, 860)
    window.setMinimumSize(1020, 700)
    lay = QVBoxLayout(window)
    lay.setContentsMargins(0, 0, 0, 0)
    outer = QStackedWidget()
    outer.addWidget(build_login())
    outer.addWidget(build_register())
    outer.addWidget(build_shell())
    lay.addWidget(outer)
    return window


def main():
    start()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
