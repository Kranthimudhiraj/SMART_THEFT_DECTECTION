from virtual_shelf import pick_item, bill_item, show_status
from billing import verify_exit

while True:
    print("\n===== AI SHOPLIFTING DETECTION =====")
    print("1. Pick Apple")
    print("2. Pick Milk")
    print("3. Pick Bread")
    print("4. Bill Apple")
    print("5. Bill Milk")
    print("6. Bill Bread")
    print("7. Show Shelf")
    print("8. Exit Verification")
    print("9. Quit")

    choice = input("Enter choice: ")

    if choice == "1":
        pick_item("Apple")

    elif choice == "2":
        pick_item("Milk")

    elif choice == "3":
        pick_item("Bread")

    elif choice == "4":
        bill_item("Apple")

    elif choice == "5":
        bill_item("Milk")

    elif choice == "6":
        bill_item("Bread")

    elif choice == "7":
        show_status()

    elif choice == "8":
        verify_exit()

    elif choice == "9":
        break