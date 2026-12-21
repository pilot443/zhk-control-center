import os
import sys
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QFontDatabase, QFont, QAction, QKeySequence, QIcon
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QFrame, QMessageBox,
                               QScrollArea, QSizePolicy, QToolButton)

HERE = os.path.dirname(os.path.abspath(__file__))
EYE = os.path.join(HERE, "значки", "eye.svg")
EYE_OFF = os.path.join(HERE, "значки", "eye-off.svg")

COLORS = {
    "CANVAS": "#F3F4EF", "SURFACE": "#FFFFFF", "SURFACE_2": "#EEEFE9", "BORDER": "#E5E6DF",
    "BORDER_STRONG": "#C9CBC2", "TEXT": "#101211", "MUTED": "#5F6259", "FAINT": "#9B9E93",
    "ACCENT": "#B8443F", "ACCENT_HOVER": "#9F3935", "ACCENT_PRESSED": "#8A2F2B", "ACCENT_CONTAINER": "#F6EAE9",
    "WARN_TEXT": "#8A6100", "WARN_BG": "#FBF1D0", "GREEN": "#3F7A3A", "GREEN_BG": "#E4F0E2", "LEMON": "#F2E14C", "DARK": "#241B18",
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
QLineEdit { background: %(SURFACE)s; border: 1px solid %(BORDER_STRONG)s; border-radius: 12px; padding: 0 14px; min-height: 42px; lineedit-password-character: 8226; }
QLineEdit:focus { border: 2px solid %(ACCENT)s; }
QToolButton#eye { background: transparent; border: none; padding: 2px; }
QPushButton { background: %(SURFACE)s; border: 1px solid %(BORDER_STRONG)s; border-radius: 14px; min-height: 42px; padding: 0 20px; font-family: "Onest SemiBold"; }
QPushButton:hover { background: %(SURFACE_2)s; }
QPushButton:disabled { color: %(FAINT)s; background: %(SURFACE_2)s; border: 1px solid %(BORDER)s; }
QPushButton#primary { background: %(ACCENT)s; color: #FFFFFF; border: none; }
QPushButton#primary:hover { background: %(ACCENT_HOVER)s; }
QPushButton#primary:pressed { background: %(ACCENT_PRESSED)s; }
QPushButton#soft { background: %(ACCENT_CONTAINER)s; color: %(ACCENT)s; border: none; }
QPushButton#soft:hover { background: #EFD9D7; }
QPushButton#ghost { background: transparent; border: none; color: %(MUTED)s; }
QPushButton#primary, QPushButton#soft, QPushButton#ghost { min-height: 44px; }
QListWidget#nav { background: transparent; border: none; outline: 0; }
QListWidget#nav::item { height: 40px; padding-left: 14px; border-radius: 12px; margin-bottom: 1px; }
QListWidget#nav::item:hover { background: %(SURFACE_2)s; }
QListWidget#nav::item:selected { background: %(ACCENT_CONTAINER)s; color: %(ACCENT)s; }
QTableWidget { background: %(SURFACE)s; border: none; outline: 0; selection-background-color: %(CANVAS)s; selection-color: %(TEXT)s; }
QTableWidget::item { padding: 0 8px; border-bottom: 1px solid %(BORDER)s; }
QTableWidget::item:selected { background: %(CANVAS)s; color: %(TEXT)s; }
QHeaderView::section { background: %(SURFACE)s; color: %(MUTED)s; border: none; border-bottom: 1px solid %(BORDER)s; padding: 10px 8px; font-family: "Onest Medium"; font-size: 12px; }
QComboBox { background: %(SURFACE)s; border: 1px solid %(BORDER_STRONG)s; border-radius: 12px; padding: 0 14px; min-height: 42px; }
QTableWidget QComboBox { min-height: 32px; padding: 2px 8px; border-radius: 10px; }
QComboBox::drop-down { border: none; width: 28px; }
QComboBox::down-arrow { image: url("%(CHEVRON)s"); width: 12px; height: 12px; }
QDateEdit { background: %(SURFACE)s; border: 1px solid %(BORDER_STRONG)s; border-radius: 12px; padding: 0 14px; min-height: 37px; }
QDateEdit::drop-down { border: none; width: 28px; }
QDateEdit::down-arrow { image: url("%(CHEVRON)s"); width: 12px; height: 12px; }
QComboBox QAbstractItemView { background: %(SURFACE)s; selection-background-color: %(ACCENT_CONTAINER)s; selection-color: %(ACCENT)s; border: 1px solid %(BORDER)s; }
QTextBrowser { background: %(SURFACE)s; border: none; }
QProgressBar#bar { background: %(SURFACE_2)s; border: none; border-radius: 6px; min-height: 12px; max-height: 12px; }
QProgressBar#bar::chunk { background: %(ACCENT)s; border-radius: 6px; }
QLabel#chip[level="fault"] { background: %(BORDER)s; color: %(TEXT)s; }
QLabel#kpi_value { font-family: "Onest SemiBold"; font-size: 32px; }
QFrame#card[alert="true"] { background: %(ACCENT)s; border: none; }
QFrame#card[alert="true"] QLabel#muted, QFrame#card[alert="true"] QLabel#small, QFrame#card[alert="true"] QLabel#kpi_value { color: #FFFFFF; }
QMenuBar { background: %(SURFACE)s; border-bottom: 1px solid %(BORDER)s; padding: 2px 8px; }
QMenuBar::item { padding: 8px 12px; border-radius: 8px; background: transparent; }
QMenuBar::item:selected { background: %(SURFACE_2)s; }
QMenu { background: %(SURFACE)s; border: 1px solid %(BORDER)s; border-radius: 12px; padding: 6px; }
QMenu::item { padding: 8px 28px 8px 16px; border-radius: 8px; }
QMenu::item:selected { background: %(ACCENT_CONTAINER)s; color: %(ACCENT)s; }
QMenu::separator { height: 1px; background: %(BORDER)s; margin: 6px 8px; }
QDialog { background: %(SURFACE)s; }
QFrame#toast { background: %(DARK)s; border-radius: 16px; }
QFrame#toast QLabel { color: #FFFFFF; }
QPushButton#lemon { background: %(LEMON)s; color: %(DARK)s; border: none; min-height: 34px; }
QPushButton#rate { background: %(SURFACE_2)s; border: 2px solid %(SURFACE_2)s; border-radius: 12px; padding: 0; }
QPushButton#rate:checked { background: %(ACCENT_CONTAINER)s; border: 2px solid %(ACCENT)s; color: %(ACCENT)s; }
QCheckBox { spacing: 8px; }
QLabel#preview { background: %(SURFACE_2)s; border-radius: 12px; color: %(MUTED)s; }
QPlainTextEdit, QListWidget#files { border: 1px solid %(BORDER)s; border-radius: 12px; padding: 6px; }
QListWidget#files::item:selected { background: %(ACCENT_CONTAINER)s; color: %(ACCENT)s; }
QLabel#status { color: %(MUTED)s; padding-right: 16px; }
QLabel#status[good="true"] { color: %(GREEN)s; }
"""


def make_label(text, name="", wrap=True):
    lab = QLabel(text)
    lab.setTextFormat(Qt.TextFormat.PlainText)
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
        add_eye(field)
    return field


def add_eye(field):
    eye = QToolButton(field)
    eye.setObjectName("eye")
    eye.setIcon(QIcon(EYE))
    eye.setIconSize(QSize(20, 20))
    eye.setToolTip("Показать пароль")
    eye.setCursor(Qt.CursorShape.PointingHandCursor)
    eye.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    lay = QHBoxLayout(field)
    lay.setContentsMargins(0, 0, 10, 0)
    lay.addStretch()
    lay.addWidget(eye)
    field.setTextMargins(0, 0, 28, 0)

    def show_password(visible):
        if visible:
            field.setEchoMode(QLineEdit.EchoMode.Normal)
            eye.setIcon(QIcon(EYE_OFF))
            eye.setToolTip("Скрыть пароль")
        else:
            field.setEchoMode(QLineEdit.EchoMode.Password)
            eye.setIcon(QIcon(EYE))
            eye.setToolTip("Показать пароль")

    def switch():
        show_password(field.echoMode() == QLineEdit.EchoMode.Password)

    def hide_when_empty(text):
        if text == "":
            show_password(False)

    eye.clicked.connect(switch)
    field.textChanged.connect(hide_when_empty)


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


def make_table(headers, widths, header=True, row_height=52):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(row_height)
    table.horizontalHeader().setVisible(header)
    table.ids = []
    table.header_labels = list(headers)
    table.sort_state = None
    table.last_rows = []
    table.last_empty = ""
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
    holder = QWidget()
    lay = QHBoxLayout(holder)
    lay.setContentsMargins(8, 0, 8, 0)
    chip = make_chip(text, level)
    chip.setParent(holder)
    chip.ensurePolished()
    chip.setMinimumWidth(chip.minimumSizeHint().width())
    header = table.horizontalHeaderItem(col)
    align = Qt.AlignmentFlag.AlignLeft
    if header is not None and header.textAlignment() & Qt.AlignmentFlag.AlignHCenter:
        align = Qt.AlignmentFlag.AlignHCenter
    lay.addWidget(chip, 0, align | Qt.AlignmentFlag.AlignVCenter)
    table.setCellWidget(row, col, holder)


def make_chip(text, level):
    chip = make_label(text, "chip", False)
    chip.setProperty("level", str(level))
    chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
    chip.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    return chip


def set_message(label, text, good=False):
    label.setProperty("good", "true" if good else "false")
    label.style().unpolish(label)
    label.style().polish(label)
    label.setText(text)
    label.setVisible(text != "")


def fit_table(table, rows):
    table.setRowCount(rows)
    head = 0
    if not table.horizontalHeader().isHidden():
        head = 40
    table.setFixedHeight(head + table.verticalHeader().defaultSectionSize() * rows + 4)


def fmt(value, digits=1):
    return str(round(value, digits)).replace(".", ",")


def ask(title, text, yes_text="Да"):
    box = QMessageBox(QApplication.activeWindow())
    box.setWindowTitle(title)
    box.setText(text)
    yes = box.addButton(yes_text, QMessageBox.ButtonRole.AcceptRole)
    box.addButton("Отмена", QMessageBox.ButtonRole.RejectRole)
    box.exec()
    return box.clickedButton() == yes


def show_message(title, text):
    box = QMessageBox(QApplication.activeWindow())
    box.setWindowTitle(title)
    box.setText(text)
    box.addButton("Понятно", QMessageBox.ButtonRole.AcceptRole)
    box.exec()


def clear_layout(layout):
    while layout.count() > 0:
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()


def load_fonts():
    for name in ["Onest-Regular.ttf", "Onest-Medium.ttf", "Onest-SemiBold.ttf"]:
        path = os.path.join(HERE, "шрифты", name)
        if os.path.exists(path):
            QFontDatabase.addApplicationFont(path)


CHIP_LEVELS = {"авария": "4", "критично": "4", "новое": "4", "внимание": "3", "есть замечания": "3", "плохо": "3",
               "в работе": "3", "на проверке": "3", "неисправен": "fault"}


def chip_level(text):
    return CHIP_LEVELS.get(text, "0")


def selected_id(table):
    row = table.currentRow()
    if row >= 0 and row < len(table.ids):
        return table.ids[row]
    return None


def sort_value(cell):
    text = cell[1] if isinstance(cell, tuple) else str(cell)
    number = ""
    for ch in text.replace(",", ".").strip():
        if ch.isdigit() or ch in ".-":
            number = number + ch
        else:
            break
    try:
        return (0, float(number), "")
    except ValueError:
        return (1, 0.0, text.casefold())


def enable_sorting(table, skip=()):
    table.sort_skip = set(skip)
    header = table.horizontalHeader()
    header.setSectionsClickable(True)
    header.setCursor(Qt.CursorShape.PointingHandCursor)
    header.sectionClicked.connect(lambda column: on_header_click(table, column))


def on_header_click(table, column):
    if column in table.sort_skip:
        return
    state = table.sort_state
    if state is None or state[0] != column:
        table.sort_state = (column, False)
    elif not state[1]:
        table.sort_state = (column, True)
    else:
        table.sort_state = None
    labels = list(table.header_labels)
    if table.sort_state is not None:
        labels[column] = labels[column] + (" ▼" if table.sort_state[1] else " ▲")
    table.setHorizontalHeaderLabels(labels)
    fill_table(table, table.last_rows, table.last_empty)


def fill_table(table, rows, empty=""):
    table.last_rows = rows
    table.last_empty = empty
    if table.sort_state is not None and len(rows) > 0:
        column, down = table.sort_state
        rows = sorted(rows, key=lambda row: sort_value(row["cells"][column]) if column < len(row["cells"]) else (1, 0.0, ""),
                      reverse=down)
    keep = selected_id(table)
    table.blockSignals(True)
    table.clearSpans()
    table.setRowCount(0)
    ids = []
    if len(rows) == 0 and empty != "":
        table.setRowCount(1)
        table.setSpan(0, 0, 1, table.columnCount())
        put_text(table, 0, 0, empty)
    else:
        table.setRowCount(len(rows))
        for r in range(len(rows)):
            ids.append(rows[r]["id"])
            for c in range(len(rows[r]["cells"])):
                cell = rows[r]["cells"][c]
                if isinstance(cell, tuple):
                    put_chip(table, r, c, cell[1], chip_level(cell[1]))
                else:
                    put_text(table, r, c, str(cell))
    table.ids = ids
    fit_table(table, table.rowCount())
    if keep in ids:
        table.selectRow(ids.index(keep))
    table.blockSignals(False)


def add_action(menu, text, shortcut, handler):
    action = QAction(text, menu)
    if shortcut != "":
        action.setShortcut(QKeySequence(shortcut))
    action.triggered.connect(handler)
    menu.addAction(action)


def make_kpi(title, note):
    card, lay = make_card()
    lay.setSpacing(4)
    lay.addWidget(make_label(title, "muted"))
    value = make_label("0", "kpi_value", False)
    lay.addWidget(value)
    note_label = make_label(note, "small")
    lay.addWidget(note_label)
    return card, value, note_label


def set_kpi(kpi, value, note, alert=False):
    card, value_label, note_label = kpi
    value_label.setText(value)
    note_label.setText(note)
    card.setProperty("alert", "true" if alert else "false")
    card.style().unpolish(card)
    card.style().polish(card)
    for label in card.findChildren(QLabel):
        label.style().unpolish(label)
        label.style().polish(label)


def make_app():
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    load_fonts()
    base_font = QFont("Onest")
    base_font.setPixelSize(13)
    app.setFont(base_font)
    app.setStyleSheet(STYLE % COLORS)
    return app
