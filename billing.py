from virtual_shelf import items

def verify_exit():
    unpaid = []

    for item, info in items.items():
        if info["picked"] and not info["billed"]:
            unpaid.append(item)

    if len(unpaid) == 0:
        print("\n🟢 EXIT ALLOWED")
    else:
        print("\n🔴 ALERT!")
        print("Unpaid Items:")
        for item in unpaid:
            print("-", item)