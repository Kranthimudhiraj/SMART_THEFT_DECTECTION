import streamlit as st
import cv2
import numpy as np
import time
import os
import sys
from datetime import datetime

# Configure Python path to import from core
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from config import PRODUCTS, FRAME_WIDTH, FRAME_HEIGHT, DEFAULT_CAMERA_INDEX
from core.vision_tracker import YOLOTracker, SyntheticStoreSim
from core.shelf_sim import initialize_shelf_state, pick_item, return_item
from core.billing import bill_item, get_customer_cart_summary
from core.validator import verify_exit

# Set Streamlit Page Configuration
st.set_page_config(
    page_title="Smart Retail Theft Detection System",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- CUSTOM CSS FOR SLEEK DARK THEME ---
st.markdown("""
<style>
    /* Dark Theme Base Styles */
    .stApp {
        background-color: #0d0f14;
        color: #f3f4f6;
    }
    
    /* Card Styles */
    .metric-card {
        background: rgba(30, 41, 59, 0.45);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 12px;
        padding: 20px;
        text-align: center;
        box-shadow: 0 4px 15px rgba(0, 0, 0, 0.2);
        backdrop-filter: blur(10px);
    }
    .metric-value {
        font-size: 2.2rem;
        font-weight: 700;
        margin: 5px 0;
        font-family: 'Outfit', 'Inter', sans-serif;
    }
    .metric-label {
        font-size: 0.9rem;
        color: #9ca3af;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    
    /* Custom Alert Banners */
    .alarm-banner {
        background: linear-gradient(135deg, #7f1d1d, #ef4444);
        color: white;
        border-radius: 8px;
        padding: 15px;
        font-weight: bold;
        text-align: center;
        border: 2px solid #f87171;
        box-shadow: 0 0 20px rgba(239, 68, 68, 0.5);
        animation: blinker 1.5s linear infinite;
        margin-bottom: 20px;
    }
    @keyframes blinker {
        50% { opacity: 0.8; box-shadow: 0 0 5px rgba(239, 68, 68, 0.1); }
    }
    
    .safe-banner {
        background: linear-gradient(135deg, #064e3b, #10b981);
        color: white;
        border-radius: 8px;
        padding: 15px;
        font-weight: bold;
        text-align: center;
        border: 1px solid #34d399;
        margin-bottom: 20px;
    }
    
    /* Section Headers */
    .section-header {
        font-size: 1.3rem;
        font-weight: 600;
        color: #e5e7eb;
        border-bottom: 2px solid rgba(255, 255, 255, 0.1);
        padding-bottom: 6px;
        margin-top: 15px;
        margin-bottom: 15px;
    }
    
    /* Log Box */
    .log-box {
        background-color: #090b0f;
        border: 1px solid rgba(255, 255, 255, 0.05);
        border-radius: 8px;
        padding: 12px;
        height: 220px;
        overflow-y: scroll;
        font-family: 'Courier New', Courier, monospace;
        font-size: 0.85rem;
        color: #a7f3d0;
    }
</style>
""", unsafe_allow_html=True)

# --- STATE INITIALIZATION ---
if "customer_database" not in st.session_state:
    st.session_state.customer_database = {}

if "shelf_state" not in st.session_state:
    st.session_state.shelf_state = initialize_shelf_state()

if "system_logs" not in st.session_state:
    st.session_state.system_logs = ["🔄 System initialized.", "🎥 Camera monitoring ready."]

if "alerts" not in st.session_state:
    st.session_state.alerts = []

if "camera_active" not in st.session_state:
    st.session_state.camera_active = False

if "feed_mode" not in st.session_state:
    st.session_state.feed_mode = "Synthetic Simulation Feed"

if "synth_sim" not in st.session_state:
    st.session_state.synth_sim = SyntheticStoreSim()

if "yolo_tracker" not in st.session_state:
    st.session_state.yolo_tracker = YOLOTracker()

if "active_exit_result" not in st.session_state:
    st.session_state.active_exit_result = None

if "sound_enabled" not in st.session_state:
    st.session_state.sound_enabled = True

def add_log(msg):
    timestamp = datetime.now().strftime("%H:%M:%S")
    st.session_state.system_logs.insert(0, f"[{timestamp}] {msg}")

# --- HEADER SECTION ---
st.title("Smart Retail Theft Detection System")
st.markdown("##### Real-Time AI Tracking + Smart Shelf & POS Exit Gate Verification")

# Alarm display block
alarm_active = any(
    data["status"] == "Alert" for data in st.session_state.customer_database.values()
) or (st.session_state.active_exit_result and st.session_state.active_exit_result["status"] == "RED")

if alarm_active:
    st.markdown('<div class="alarm-banner">🚨 SECURITY ALERT: ACTIVE BREED SUSPECTED / UNPAID ITEMS DETECTED 🚨</div>', unsafe_allow_html=True)
    if st.session_state.sound_enabled:
        # Autoplay siren audio element (Mixkit royalty-free simple alarm)
        st.components.v1.html(
            """
            <audio autoplay loop>
              <source src="https://assets.mixkit.co/active_storage/sfx/2869/2869-84.wav" type="audio/wav">
            </audio>
            """,
            height=0,
            width=0
        )
else:
    st.markdown('<div class="safe-banner">🟢 SECURITY MONITORING STABLE: EXIT GATES CLEAR</div>', unsafe_allow_html=True)

# KPI Cards
col1, col2, col3, col4 = st.columns(4)

with col1:
    active_cust = len(st.session_state.customer_database)
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-label">Tracked Customers</div>
        <div class="metric-value" style="color: #60a5fa;">{active_cust}</div>
    </div>
    """, unsafe_allow_html=True)

with col2:
    # Compute total value of unpaid items currently picked in store
    unpaid_value = 0.0
    for cust_id, data in st.session_state.customer_database.items():
        for item, picked_qty in data["picked_items"].items():
            billed_qty = data["billed_items"].get(item, 0)
            if picked_qty > billed_qty:
                unpaid_value += (picked_qty - billed_qty) * PRODUCTS[item]["price"]
                
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-label">Unbilled Shelf Items</div>
        <div class="metric-value" style="color: #fbbf24;">${unpaid_value:.2f}</div>
    </div>
    """, unsafe_allow_html=True)

with col3:
    total_alerts = len(st.session_state.alerts)
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-label">Security Alerts</div>
        <div class="metric-value" style="color: #f87171;">{total_alerts}</div>
    </div>
    """, unsafe_allow_html=True)

with col4:
    # Average shelf stock percentage
    total_stock = sum(s["stock"] for s in st.session_state.shelf_state.values())
    total_cap = sum(s["capacity"] for s in st.session_state.shelf_state.values())
    stock_pct = (total_stock / total_cap) * 100 if total_cap > 0 else 0
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-label">Shelf Stock Level</div>
        <div class="metric-value" style="color: #34d399;">{stock_pct:.1f}%</div>
    </div>
    """, unsafe_allow_html=True)

st.write("") # Spacing

# --- MAIN DASHBOARD LAYOUT ---
left_panel, right_panel = st.columns([1.1, 1])

# --- LEFT PANEL: CAMERA FEED ---
with left_panel:
    st.markdown('<div class="section-header">🎥 Computer Vision Live Monitoring</div>', unsafe_allow_html=True)
    
    # Camera Settings Panel
    set1, set2, set3 = st.columns([1.5, 1.2, 1])
    with set1:
        feed_mode = st.selectbox(
            "Video Stream Source",
            ["Synthetic Simulation Feed", "Live Camera Feed"],
            index=0,
            key="feed_mode_select"
        )
        st.session_state.feed_mode = feed_mode
        
    with set2:
        # Start/Stop Buttons
        if not st.session_state.camera_active:
            if st.button("▶️ Start Monitoring", use_container_width=True, type="primary"):
                st.session_state.camera_active = True
                add_log(f"Started monitoring with {st.session_state.feed_mode}.")
                st.rerun()
        else:
            if st.button("⏹️ Stop Monitoring", use_container_width=True, type="secondary"):
                st.session_state.camera_active = False
                add_log("Stopped monitoring.")
                st.rerun()
                
    with set3:
        st.session_state.sound_enabled = st.checkbox("🔊 Play Alarm Sound", value=st.session_state.sound_enabled)
        
    # Frame Placeholder
    video_placeholder = st.empty()
    
    # Draw Static Placeholder if Camera is Inactive
    if not st.session_state.camera_active:
        placeholder_frame = np.zeros((FRAME_HEIGHT, FRAME_WIDTH, 3), dtype=np.uint8)
        placeholder_frame[:] = (24, 24, 32)
        cv2.putText(
            placeholder_frame, "SYSTEM STANDBY - CLICK 'START MONITORING'", (60, 240),
            cv2.FONT_HERSHEY_SIMPLEX, 0.65, (120, 120, 140), 2, cv2.LINE_AA
        )
        video_placeholder.image(placeholder_frame, use_container_width=True)
        
    # Simulator Controls for Occlusion / ID Switch Demo
    if st.session_state.feed_mode == "Synthetic Simulation Feed" and st.session_state.camera_active:
        st.markdown("##### 🧪 Occlusion & ID-Switch Simulation")
        sim_col1, sim_col2 = st.columns([2, 1])
        with sim_col1:
            active_ids = [cid for cid, c in st.session_state.synth_sim.customers.items() if c["active"]]
            target_switch = st.selectbox("Select Customer to Occlude/Lose Track:", active_ids if active_ids else ["None"])
        with sim_col2:
            if st.button("Simulate ID Switch", use_container_width=True, disabled=(not active_ids)):
                old_id, new_id = st.session_state.synth_sim.trigger_id_switch(target_switch)
                if old_id:
                    add_log(f"⚠️ OCCLUSION EVENT: Lost track of {old_id}. Re-identified as {new_id}.")
                    # Map the old cart to the new customer record
                    if old_id in st.session_state.customer_database:
                        st.session_state.customer_database[new_id] = st.session_state.customer_database[old_id]
                        # Change status to flagged to indicate we need merge check
                        st.session_state.customer_database[new_id]["status"] = "Flagged"
                        del st.session_state.customer_database[old_id]
                    st.rerun()

# --- RIGHT PANEL: SHELF & POS SIMULATOR & SECURITY GATE ---
with right_panel:
    st.markdown('<div class="section-header">⚙️ Smart Store Simulation Panel</div>', unsafe_allow_html=True)
    
    # Active Customer List for controls
    tracked_customers = list(st.session_state.customer_database.keys())
    
    # Tabs for different simulations
    tab_shelf, tab_pos, tab_merge = st.tabs(["⚖️ Shelf Sensor", "💳 POS Checkout", "🔀 Merge Carts"])
    
    # --- TAB 1: SMART SHELF WEIGHT SENSOR SIMULATION ---
    with tab_shelf:
        st.write("##### Simulate customer interaction with weight-sensitive shelves")
        c1, c2, c3 = st.columns([1.2, 1.2, 1])
        
        with c1:
            selected_cust = st.selectbox("Select Customer (Shelf):", tracked_customers if tracked_customers else ["No active customers"])
        with c2:
            selected_prod = st.selectbox("Select Product:", list(PRODUCTS.keys()))
        with c3:
            st.write("") # Spacing
            # Check weight
            prod_weight = PRODUCTS[selected_prod]["weight"]
            st.caption(f"Unit Weight: {prod_weight}g")
            
        btn_col1, btn_col2 = st.columns(2)
        with btn_col1:
            if st.button("🛍️ Pick Item (Lift from Shelf)", use_container_width=True, disabled=(not tracked_customers or selected_cust not in st.session_state.customer_database)):
                success, msg = pick_item(
                    selected_prod, selected_cust, 
                    st.session_state.customer_database, 
                    st.session_state.shelf_state
                )
                if success:
                    add_log(msg)
                    st.rerun()
                else:
                    st.error(msg)
                    
        with btn_col2:
            if st.button("↩️ Return Item (Put Back on Shelf)", use_container_width=True, disabled=(not tracked_customers or selected_cust not in st.session_state.customer_database)):
                success, msg = return_item(
                    selected_prod, selected_cust, 
                    st.session_state.customer_database, 
                    st.session_state.shelf_state
                )
                if success:
                    add_log(msg)
                    st.rerun()
                else:
                    st.error(msg)
                    
        # Shelf weight status display
        st.markdown("###### Current Shelf Weight Sensor Status")
        shelf_cols = st.columns(5)
        for i, (prod, data) in enumerate(st.session_state.shelf_state.items()):
            with shelf_cols[i]:
                st.metric(
                    label=prod,
                    value=f"{data['current_weight']}g",
                    delta=f"{data['stock']} items",
                    delta_color="normal"
                )
                
    # --- TAB 2: POINT OF SALE (POS) BILLING SIMULATION ---
    with tab_pos:
        st.write("##### Simulate scanning items at the POS Register")
        pos_c1, pos_c2 = st.columns([1.5, 1.5])
        with pos_c1:
            pos_cust = st.selectbox("Select Customer (POS):", tracked_customers if tracked_customers else ["No active customers"])
        with pos_c2:
            pos_prod = st.selectbox("Select Item to Scan:", list(PRODUCTS.keys()))
            
        if st.button("💳 Scan & Bill Item", type="primary", use_container_width=True, disabled=(not tracked_customers or pos_cust not in st.session_state.customer_database)):
            success, msg = bill_item(pos_prod, pos_cust, st.session_state.customer_database)
            if success:
                add_log(msg)
                st.rerun()
            else:
                st.error(msg)
                add_log(msg) # Log mismatches
                
        # Digital Cart Summary Display
        if tracked_customers and pos_cust in st.session_state.customer_database:
            st.markdown(f"###### Cart Details for {pos_cust}")
            summary = get_customer_cart_summary(pos_cust, st.session_state.customer_database)
            if summary:
                st.table(summary)
            else:
                st.info("Cart is empty.")
                
    # --- TAB 3: OCCLUSION / CART MERGING PANEL ---
    with tab_merge:
        st.write("##### Resolve camera tracking ID changes (Occlusion/ID switches)")
        st.warning("⚠️ If the tracking camera loses a person and assigns a new ID, use this to merge the carts.")
        
        m_col1, m_col2 = st.columns(2)
        with m_col1:
            source_id = st.selectbox("Select Source ID (Old Cart):", tracked_customers if tracked_customers else ["None"])
        with m_col2:
            # We want targets to exclude the source id
            target_ids = [cid for cid in tracked_customers if cid != source_id]
            target_id = st.selectbox("Select Target ID (New Active Track):", target_ids if target_ids else ["None"])
            
        if st.button("🔀 Merge Carts & Map ID", use_container_width=True, disabled=(not source_id or not target_id or source_id == "None" or target_id == "None")):
            # Retrieve source database records
            source_record = st.session_state.customer_database.get(source_id)
            target_record = st.session_state.customer_database.get(target_id)
            
            if source_record and target_record:
                # Merge picked items
                for item, qty in source_record["picked_items"].items():
                    target_record["picked_items"][item] = target_record["picked_items"].get(item, 0) + qty
                # Merge billed items
                for item, qty in source_record["billed_items"].items():
                    target_record["billed_items"][item] = target_record["billed_items"].get(item, 0) + qty
                    
                # Propagate billing visited flag
                if source_record["billing_visited"]:
                    target_record["billing_visited"] = True
                    
                # Re-calculate status
                has_unpaid = False
                for item, qty in target_record["picked_items"].items():
                    if qty > target_record["billed_items"].get(item, 0):
                        has_unpaid = True
                        break
                target_record["status"] = "Flagged" if has_unpaid else "Safe"
                
                # Delete source
                del st.session_state.customer_database[source_id]
                add_log(f"🔀 MERGE: Cart from {source_id} successfully merged into {target_id}.")
                st.success(f"Merged {source_id}'s cart into {target_id}!")
                st.rerun()

    # --- EXIT GATE VALIDATION PANEL ---
    st.markdown('<div class="section-header">🚪 Exit Gate Validation Counter</div>', unsafe_allow_html=True)
    gate_c1, gate_c2 = st.columns([1.5, 1])
    
    with gate_c1:
        gate_cust = st.selectbox("Customer at Exit Gate:", tracked_customers if tracked_customers else ["No customers"])
    with gate_c2:
        st.write("") # Spacing
        trigger_exit = st.button("🚨 Simulate Exit", type="primary", use_container_width=True, disabled=(not tracked_customers or gate_cust not in st.session_state.customer_database))
        
    if trigger_exit:
        res = verify_exit(gate_cust, st.session_state.customer_database)
        st.session_state.active_exit_result = res
        
        if res["status"] == "RED":
            # Add to alerts list
            alert_payload = res["alert_payload"]
            st.session_state.alerts.insert(0, alert_payload)
            add_log(f"🚨 ALARM TRIGGERED for {gate_cust}! Violation details logged.")
        else:
            add_log(f"🟢 SAFE EXIT verified for {gate_cust}. Customer record cleared.")
            # Clear exit result display after some time (we can keep it active)
        st.rerun()

    # Display Exit Verification result
    if st.session_state.active_exit_result:
        res = st.session_state.active_exit_result
        if res["status"] == "RED":
            st.error(res["message"])
            # Display detailed alert payload breakdown
            payload = res["alert_payload"]
            st.markdown("##### Security Alert Details (JSON)")
            st.json(payload)
        else:
            st.success(res["message"])

# --- LOWER FULL WIDTH: LIVE LOGS & ALERT DATABASE ---
st.write("")
log_panel, alert_panel = st.columns([1, 1])

with log_panel:
    st.markdown('<div class="section-header">📜 Live System Event Logs</div>', unsafe_allow_html=True)
    log_content = "\n".join(st.session_state.system_logs)
    st.markdown(f'<div class="log-box">{log_content}</div>', unsafe_allow_html=True)
    
with alert_panel:
    st.markdown('<div class="section-header">🚨 Active Security Breach Database</div>', unsafe_allow_html=True)
    if st.session_state.alerts:
        for idx, alert in enumerate(st.session_state.alerts[:3]): # Show latest 3
            severity_color = "red" if alert["severity"] == "CRITICAL" else "orange"
            with st.expander(f"⚠️ {alert['customer_id']} - Discrepancy: ${alert['financial_discrepancy']:.2f} ({alert['timestamp']})"):
                st.markdown(f"**Breach Reason:** {alert['security_breach_reason']}")
                st.markdown(f"**Financial Loss:** <span style='color:{severity_color};font-weight:bold;'>${alert['financial_discrepancy']:.2f}</span>", unsafe_allow_html=True)
                st.markdown("**Discrepancy Details:**")
                st.write(alert["missing_items"])
    else:
        st.info("No security breaches logged.")

# --- THE REAL-TIME VIDEO PROCESSING LOOP ---
# This is placed at the end of the file so all widgets above are fully rendered.
# The loop will update the `video_placeholder` container.
if st.session_state.camera_active:
    # Initialize Camera capture if in Live Camera Mode
    cap = None
    if st.session_state.feed_mode == "Live Camera Feed":
        cap = cv2.VideoCapture(DEFAULT_CAMERA_INDEX)
        if not cap.isOpened():
            st.error("❌ Failed to open live webcam. Check settings or switch to 'Synthetic Simulation Feed'.")
            st.session_state.camera_active = False
            st.rerun()
            
    try:
        while st.session_state.camera_active:
            # 1. Grab Frame
            if st.session_state.feed_mode == "Live Camera Feed" and cap is not None:
                ret, frame = cap.read()
                if not ret:
                    add_log("Error reading camera frame. Stopping camera feed.")
                    st.session_state.camera_active = False
                    break
                    
                # Retrieve current statuses from database
                customer_statuses = {cid: data["status"] for cid, data in st.session_state.customer_database.items()}
                
                annotated_frame, tracked = st.session_state.yolo_tracker.process_frame(
                    frame, 
                    customer_statuses,
                    customer_database=st.session_state.customer_database,
                    shelf_state=st.session_state.shelf_state,
                    log_callback=add_log
                )
                
                # Update customer database with detected tracking IDs
                for cid in tracked:
                    if cid not in st.session_state.customer_database:
                        st.session_state.customer_database[cid] = {
                            "picked_items": {},
                            "billed_items": {},
                            "status": "Safe",
                            "billing_visited": False
                        }
            else:
                # Synthetic Feed Mode
                customer_statuses = {cid: data["status"] for cid, data in st.session_state.customer_database.items()}
                annotated_frame, tracked = st.session_state.synth_sim.render(customer_statuses)
                
                # Auto-detect customers in synthetic feed
                for cid in tracked:
                    if cid not in st.session_state.customer_database:
                        st.session_state.customer_database[cid] = {
                            "picked_items": {},
                            "billed_items": {},
                            "status": "Safe",
                            "billing_visited": False
                        }
                        
            # 2. Render frame
            # Convert BGR to RGB
            frame_rgb = cv2.cvtColor(annotated_frame, cv2.COLOR_BGR2RGB)
            video_placeholder.image(frame_rgb, use_container_width=True)
            
            # Frame rate speed throttling
            time.sleep(0.05) # ~20 FPS limit
            
    finally:
        if cap is not None:
            cap.release()
