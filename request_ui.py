from PySide6.QtWidgets import QHBoxLayout,QComboBox,QPlainTextEdit
from qt_ui import make_page,make_card,make_label,make_button,make_table,put_text,set_message
import db
import housing
import journal


def build(conn,actor_id):
    page,layout,header = make_page("Заявки жителей","Проверьте проблему, ответьте жителю и обновите статус.")
    card,box = make_card()
    table = make_table(["№","Статус","Житель","Адрес","Объект центра","Проблема"],[55,95,130,220,170,0])
    table.setMinimumHeight(240)
    box.addWidget(table)
    details = QPlainTextEdit()
    details.setReadOnly(True)
    details.setMaximumHeight(130)
    box.addWidget(details)
    row = QHBoxLayout()
    status = QComboBox()
    status.addItems(["новое","в работе","решено"])
    objects = QComboBox()
    row.addWidget(status)
    row.addWidget(objects,1)
    box.addLayout(row)
    response = QPlainTextEdit()
    response.setPlaceholderText("Ответ жителю: что проверили и что сделали")
    response.setMaximumHeight(120)
    box.addWidget(response)
    message = make_label("","msg")
    box.addWidget(message)
    selected = {"id":None,"home":None}
    rows = []

    def select(row,col,previous_row,previous_col):
        if not 0 <= row < len(rows):
            return
        item = rows[row]
        selected.update(id=item["id"],home=item["home_id"])
        details.setPlainText(item["message"]+"\nИсточник: "+item["source"]+" · "+item["created"])
        status.setCurrentText(item["status"])
        response.setPlainText(item["response"])
        index = objects.findData(item["object_id"])
        objects.setCurrentIndex(max(0,index))

    def refresh(preserve=True):
        nonlocal rows
        keep = selected["id"]
        draft = (response.toPlainText(),status.currentText(),objects.currentData()) if keep and preserve else None
        table.blockSignals(True)
        rows = housing.staff_requests(conn,actor_id)
        table.setRowCount(0)
        objects.clear()
        objects.addItem("Не привязано к объекту",None)
        for obj in conn.execute("SELECT id,name FROM center_objects ORDER BY name"):
            objects.addItem(obj["name"],obj["id"])
        selected.update(id=None,home=None)
        for row,item in enumerate(rows):
            table.insertRow(row)
            values=[item["id"],item["status"],item["resident"],
                    item["address"]+(" · кв. "+item["apartment"] if item["apartment"] else ""),
                    item["object_name"],item["message"]]
            for col,value in enumerate(values):
                put_text(table,row,col,str(value))
        table.blockSignals(False)
        target = next((i for i,r in enumerate(rows) if r["id"]==keep),0)
        if rows:
            table.selectRow(target)
            select(target,0,-1,-1)
            if draft and rows[target]["id"] == keep:
                response.setPlainText(draft[0])
                status.setCurrentText(draft[1])
                objects.setCurrentIndex(max(0,objects.findData(draft[2])))
        else:
            details.clear()
            response.clear()
        return sum(r["status"]=="новое" for r in rows)

    def note(text):
        journal.write(journal.person(dict(db.get_user(conn,actor_id))),"центр",text)

    def save():
        if selected["id"] is None:
            return
        error = housing.respond_request(conn,actor_id,selected["id"],status.currentText(),response.toPlainText())
        if error:
            set_message(message,error)
            return
        note("ответил на заявку жителя №" + str(selected["id"]) + ", статус: " + status.currentText())
        refresh(False)
        set_message(message,"Ответ сохранён. Житель увидит его после обновления.",True)

    def link():
        if selected["home"] is None:
            return
        error = housing.link_home(conn,actor_id,selected["home"],objects.currentData())
        if error:
            set_message(message,error)
            return
        note("привязал жильё к объекту: " + objects.currentText())
        refresh(False)
        set_message(message,"Жильё привязано. Показания центра и квартиры ведутся отдельно.",True)

    table.currentCellChanged.connect(select)
    box.addWidget(make_button("Сохранить ответ и статус","primary",save))
    box.addWidget(make_button("Привязать жильё к объекту","",link))
    header.addWidget(make_button("Обновить","",lambda: refresh(False)))
    layout.addWidget(card)
    layout.addStretch()
    page.refresh_requests = refresh
    return page
