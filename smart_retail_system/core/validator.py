# Module 4: Exit Validation & Alert Logic

import time
import json
from datetime import datetime

try:
    from config import PRODUCTS
except ImportError:
    from ..config import PRODUCTS

def verify_exit(customer_id, customer_database):
    """
    Validates a customer passing through the exit gate.
    
    Checks:
    1. If customer has unpaid items (picked > billed) -> RED ALERT
    2. If customer has picked items but skipped checkout entirely -> RED ALERT
    3. If customer has paid for all picked items -> GREEN STATUS (Safe Exit)
    
    Returns:
        dict: Result containing:
            - "status": "GREEN" or "RED"
            - "message": User-friendly validation status message
            - "alert_payload": JSON string/dict of security details (if RED)
    """
    # If the customer is not in the database, they did not interact with any shelf
    if customer_id not in customer_database:
        return {
            "status": "GREEN",
            "message": f"🟢 SAFE EXIT: {customer_id} exit allowed. No items picked.",
            "alert_payload": None
        }
        
    cust_record = customer_database[customer_id]
    picked = cust_record.get("picked_items", {})
    billed = cust_record.get("billed_items", {})
    billing_visited = cust_record.get("billing_visited", False)
    
    # Check if they have picked anything
    total_picked_qty = sum(picked.values())
    
    # 1. Skipped checkout check (Out-of-order execution)
    if total_picked_qty > 0 and not billing_visited:
        cust_record["status"] = "Alert"
        payload = generate_alert_payload(customer_id, picked, billed, reason="Skipped Checkout Counter")
        return {
            "status": "RED",
            "message": f"🔴 ALERT: {customer_id} is attempting to exit but skipped the POS checkout counter entirely!",
            "alert_payload": payload
        }
        
    # 2. Check for discrepancies (Picked vs Billed quantities)
    missing_items = {}
    financial_loss = 0.0
    
    for item, picked_qty in picked.items():
        billed_qty = billed.get(item, 0)
        if picked_qty > billed_qty:
            missing_qty = picked_qty - billed_qty
            item_price = PRODUCTS[item]["price"]
            loss = missing_qty * item_price
            financial_loss += loss
            
            missing_items[item] = {
                "picked": picked_qty,
                "billed": billed_qty,
                "missing": missing_qty,
                "unit_price": item_price,
                "item_loss": round(loss, 2)
            }
            
    if len(missing_items) > 0:
        cust_record["status"] = "Alert"
        payload = generate_alert_payload(customer_id, picked, billed, missing_items, financial_loss, "Unpaid Items")
        return {
            "status": "RED",
            "message": f"🔴 ALERT: {customer_id} is attempting to exit with unpaid items! Total value: ${financial_loss:.2f}",
            "alert_payload": payload
        }
        
    # 3. Safe exit (Matches exactly)
    # Clear customer state from active memory on safe exit
    del customer_database[customer_id]
    
    return {
        "status": "GREEN",
        "message": f"🟢 SAFE EXIT: {customer_id} exit allowed. All picked items successfully paid for.",
        "alert_payload": None
    }

def generate_alert_payload(customer_id, picked, billed, missing_items=None, financial_loss=0.0, reason=""):
    """
    Generates a structured dictionary containing all security details.
    """
    if missing_items is None:
        missing_items = {}
        # If they skipped checkout entirely, map all picked items as missing
        for item, qty in picked.items():
            price = PRODUCTS[item]["price"]
            loss = qty * price
            financial_loss += loss
            missing_items[item] = {
                "picked": qty,
                "billed": 0,
                "missing": qty,
                "unit_price": price,
                "item_loss": round(loss, 2)
            }
            
    payload = {
        "event": "THEFT_DETECTION_ALERT",
        "customer_id": customer_id,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "epoch_time": int(time.time()),
        "security_breach_reason": reason,
        "missing_items": missing_items,
        "financial_discrepancy": round(financial_loss, 2),
        "severity": "CRITICAL" if financial_loss > 5.0 else "MEDIUM"
    }
    
    return payload
