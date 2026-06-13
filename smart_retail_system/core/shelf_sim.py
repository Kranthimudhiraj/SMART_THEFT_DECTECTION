# Module 2: Virtual Weight Sensor & Shelf Simulation

try:
    from config import PRODUCTS, SIM_SHELF_CAPACITIES
except ImportError:
    from ..config import PRODUCTS, SIM_SHELF_CAPACITIES

def initialize_shelf_state():
    """
    Initializes the smart shelf database.
    Each shelf holds a product, its capacity, current stock, and current weight.
    """
    shelf_state = {}
    for product, details in PRODUCTS.items():
        capacity = SIM_SHELF_CAPACITIES.get(product, 10)
        unit_weight = details["weight"]
        shelf_state[product] = {
            "capacity": capacity,
            "stock": capacity,
            "unit_weight": unit_weight,
            "current_weight": capacity * unit_weight,  # in grams
            "max_weight": capacity * unit_weight
        }
    return shelf_state

def pick_item(product_name, customer_id, customer_database, shelf_state):
    """
    Simulates a weight sensor detecting that a customer has picked an item.
    - Decrements shelf stock and weight.
    - Increments customer's picked_items.
    - Updates customer status to 'Flagged' (unpaid items in hand).
    
    Returns:
        bool: Success status
        str: Log message describing the event
    """
    if product_name not in PRODUCTS:
        return False, f"Error: Product '{product_name}' not found in catalog."
        
    if shelf_state[product_name]["stock"] <= 0:
        return False, f"Error: Shelf for '{product_name}' is out of stock."
        
    # Check if customer exists in database, if not initialize
    if customer_id not in customer_database:
        customer_database[customer_id] = {
            "picked_items": {},
            "billed_items": {},
            "status": "Safe",
            "billing_visited": False
        }
        
    # Update Shelf State (Weight decreases)
    shelf_state[product_name]["stock"] -= 1
    unit_weight = shelf_state[product_name]["unit_weight"]
    shelf_state[product_name]["current_weight"] = shelf_state[product_name]["stock"] * unit_weight
    
    # Update Customer State
    picked = customer_database[customer_id]["picked_items"]
    picked[product_name] = picked.get(product_name, 0) + 1
    
    # If the customer has unpaid items, their status becomes Flagged (unless already in Alert)
    if customer_database[customer_id]["status"] != "Alert":
        customer_database[customer_id]["status"] = "Flagged"
        
    weight_change = unit_weight
    msg = (f"⚖️ WEIGHT TRIGGER: Shelf '{product_name}' weight decreased by -{weight_change}g. "
           f"{customer_id} picked 1x '{product_name}'. "
           f"Shelf weight: {shelf_state[product_name]['current_weight']}g.")
           
    return True, msg

def return_item(product_name, customer_id, customer_database, shelf_state):
    """
    Simulates a customer returning an item to the shelf (can be the same or different shelf).
    - Increments shelf stock and weight.
    - Decrements customer's picked_items.
    - If customer has no more unpaid items, resets their status to 'Safe'.
    
    Returns:
        bool: Success status
        str: Log message describing the event
    """
    if product_name not in PRODUCTS:
        return False, f"Error: Product '{product_name}' not found in catalog."
        
    # Check if customer actually has the item picked
    if customer_id not in customer_database:
        return False, f"Error: Customer {customer_id} has no records."
        
    picked = customer_database[customer_id]["picked_items"]
    if picked.get(product_name, 0) <= 0:
        return False, f"Error: {customer_id} did not pick up '{product_name}' according to shelf sensors."
        
    # Check shelf capacity to prevent overloading beyond max
    current_stock = shelf_state[product_name]["stock"]
    capacity = shelf_state[product_name]["capacity"]
    if current_stock >= capacity:
        # We can still allow returning but warn that shelf is overloaded
        pass
        
    # Update Shelf State (Weight increases)
    shelf_state[product_name]["stock"] += 1
    unit_weight = shelf_state[product_name]["unit_weight"]
    shelf_state[product_name]["current_weight"] = shelf_state[product_name]["stock"] * unit_weight
    
    # Update Customer State
    picked[product_name] -= 1
    if picked[product_name] == 0:
        del picked[product_name]
        
    # Check if they still have unpaid items
    has_unpaid = False
    for item, qty in customer_database[customer_id]["picked_items"].items():
        billed_qty = customer_database[customer_id]["billed_items"].get(item, 0)
        if qty > billed_qty:
            has_unpaid = True
            break
            
    if not has_unpaid and customer_database[customer_id]["status"] != "Alert":
        customer_database[customer_id]["status"] = "Safe"
        
    weight_change = unit_weight
    msg = (f"⚖️ WEIGHT TRIGGER: Shelf '{product_name}' weight increased by +{weight_change}g. "
           f"{customer_id} returned 1x '{product_name}'. "
           f"Shelf weight: {shelf_state[product_name]['current_weight']}g.")
           
    return True, msg
