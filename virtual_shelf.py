items = {
    "Apple": {"picked": False, "billed": False},
    "Milk": {"picked": False, "billed": False},
    "Bread": {"picked": False, "billed": False}
}

def pick_item(item):
    if item in items:
        items[item]["picked"] = True

def bill_item(item):
    if item in items and items[item]["picked"]:
        items[item]["billed"] = True

def show_status():
    print("\n------ SHELF STATUS ------")
    for item, data in items.items():
        print(
            f"{item} | Picked: {data['picked']} | Billed: {data['billed']}"
        )