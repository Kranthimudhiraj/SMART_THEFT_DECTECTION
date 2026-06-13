# Module 3: Digital Cart & POS Billing Integration

try:
    from config import PRODUCTS
except ImportError:
    from ..config import PRODUCTS

def bill_item(product_name, customer_id, customer_database):
    """
    Simulates scanning and paying for an item at the checkout counter (POS).
    - Checks for 'Ghost Items': Blocks checkout if item was never picked.
    - Increments customer's billed_items.
    - Sets billing_visited to True.
    - If all picked items are now paid for, resets customer status to 'Safe'.
    
    Returns:
        bool: Success status
        str: Log or error message
    """
    if product_name not in PRODUCTS:
        return False, f"Error: Product '{product_name}' not found in catalog."
        
    # Check if customer records exist
    if customer_id not in customer_database:
        return False, "❌ SYSTEM MISMATCH ERROR: Customer has no virtual shelf activity (no items picked)."
        
    cust_record = customer_database[customer_id]
    picked_qty = cust_record["picked_items"].get(product_name, 0)
    billed_qty = cust_record["billed_items"].get(product_name, 0)
    
    # GHOST ITEM CHECK: Cannot bill items not picked or exceed picked quantity
    if billed_qty >= picked_qty:
        return False, (f"❌ SYSTEM MISMATCH ERROR: Attempted to scan '{product_name}' "
                       f"which was not picked by {customer_id} (Picked: {picked_qty}, Billed: {billed_qty}).")
                       
    # Update Billing state
    cust_record["billed_items"][product_name] = billed_qty + 1
    cust_record["billing_visited"] = True
    
    # Check if all picked items are now fully paid
    all_paid = True
    for item, qty in cust_record["picked_items"].items():
        if qty > cust_record["billed_items"].get(item, 0):
            all_paid = False
            break
            
    if all_paid and cust_record["status"] != "Alert":
        cust_record["status"] = "Safe"
        
    msg = (f"💳 POS TRANSACTION: {customer_id} paid for 1x '{product_name}'. "
           f"Cart: Billed {cust_record['billed_items'].get(product_name)} / Picked {picked_qty}.")
           
    return True, msg

def get_customer_cart_summary(customer_id, customer_database):
    """
    Returns a clean dictionary summary of a customer's cart status.
    """
    if customer_id not in customer_database:
        return None
        
    cust_record = customer_database[customer_id]
    summary = []
    
    # Gather all items involved
    all_items = set(cust_record["picked_items"].keys()).union(set(cust_record["billed_items"].keys()))
    
    for item in all_items:
        picked = cust_record["picked_items"].get(item, 0)
        billed = cust_record["billed_items"].get(item, 0)
        price = PRODUCTS[item]["price"]
        status = "Paid" if billed >= picked else f"Unpaid ({picked - billed} missing)"
        
        summary.append({
            "Product": item,
            "Picked Qty": picked,
            "Billed Qty": billed,
            "Price": f"${price:.2f}",
            "Status": status
        })
        
    return summary
