import random
from data import OPEN, DANGER


def average_rating(obj):
    if len(obj["ratings"]) == 0:
        return 0
    return sum(obj["ratings"]) / len(obj["ratings"])


def bad_share(obj):
    if len(obj["ratings"]) == 0:
        return 0
    bad = 0
    for r in obj["ratings"]:
        if r <= 2:
            bad += 1
    return bad / len(obj["ratings"]) * 100


def mood_level(obj):
    if len(obj["ratings"]) == 0:
        return "нет оценок"
    avg = average_rating(obj)
    share = bad_share(obj)
    if avg >= 4 and share <= 20:
        return "норма"
    elif avg >= 3:
        return "ниже нормы"
    else:
        return "плохо"


def find_by_id(items, item_id):
    for item in items:
        if item["id"] == item_id:
            return item
    return None


def new_id(items):
    biggest = 0
    for item in items:
        if item["id"] > biggest:
            biggest = item["id"]
    return biggest + 1


def find_open(tickets, obj_id, category, source=""):
    for t in tickets:
        if t["object"] == obj_id and t["category"] == category and t["status"] in OPEN:
            if source == "" or t["source"] == source:
                return t
    return None


def has_open(tickets, obj_id, category):
    return find_open(tickets, obj_id, category) is not None


def open_count(tickets, obj_id):
    count = 0
    for t in tickets:
        if t["object"] == obj_id and t["status"] in OPEN:
            count += 1
    return count


def new_ticket(tickets, obj_id, source, category, text, scale, status, danger, service):
    ticket = {"id": new_id(tickets), "object": obj_id, "source": source, "category": category,
              "text": text, "scale": scale, "days": 0, "status": status,
              "danger": danger, "service": service}
    tickets.append(ticket)
    return ticket


def add_rating(obj, tickets, rating, category, scale, text):
    obj["ratings"].append(rating)
    if rating > 2 or has_open(tickets, obj["id"], category):
        return None
    return new_ticket(tickets, obj["id"], "житель", category, text, scale, "новое", DANGER[category], "")


def tickets_with_status(tickets, statuses):
    result = []
    for t in tickets:
        if t["status"] in statuses:
            result.append(t)
    return result


def forward(ticket):
    ticket["status"] = "в центре"


def close(ticket):
    ticket["status"] = "закрыто"


def random_rating(status):
    if status == "авария":
        return random.randint(1, 3)
    elif status == "внимание":
        return random.randint(2, 5)
    else:
        return random.randint(3, 5)
