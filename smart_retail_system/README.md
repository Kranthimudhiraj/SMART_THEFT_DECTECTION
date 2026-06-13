# Smart Retail Theft Detection System

A production-ready prototype that bridges computer vision tracking with virtual weight sensors, POS register billing, and exit validation to prevent retail theft.

---

## Architecture & Project Structure
This system is organized as a clean, modular Python project:

- **`app.py`**: The Streamlit entry point. It manages state transitions, renders a premium dark dashboard UI, displays live feeds, and handles interactive simulations.
- **`config.py`**: Configuration constants, product definitions (weight and price), and YOLO tracking parameters.
- **`core/vision_tracker.py`**: Module 1. Handles YOLOv8 person tracking using the webcam, and contains the synthetic store simulator fallback.
- **`core/shelf_sim.py`**: Module 2. Tracks smart shelf weights and processes picking and returning events.
- **`core/billing.py`**: Module 3. Registers Point of Sale transactions and guards against "ghost scans" (system mismatches).
- **`core/validator.py`**: Module 4. Executes gate checks, catches out-of-order exits, and generates detailed JSON alerts.

---

## Installation

### 1. Set Up Virtual Environment
Ensure you are in the project root directory and have Python 3.10+ installed:

```bash
# Windows
python -m venv .venv
.venv\Scripts\activate

# macOS/Linux
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install Dependencies
Install all required packages from `requirements.txt`:

```bash
pip install -r requirements.txt
```

---

## Execution
Run the Streamlit application to start the interactive dashboard:

```bash
streamlit run app.py
```

Streamlit will automatically open a local web server (usually at `http://localhost:8501`).

---

## Interactive Walkthrough Guide

The dashboard is divided into two sections:
- **Left Panel (Computer Vision Monitoring):** Renders the real-time feed. You can toggle between **Synthetic Simulation Feed** (for testing in headless or restricted camera setups) and **Live Camera Feed** (uses your computer webcam with a YOLOv8 nano model).
- **Right Panel (Store Controller Panel):** Houses three control tabs:
  1. **Shelf Sensor:** Simulate lifting an item from a shelf (**Pick**) or putting it back (**Return**).
  2. **POS Checkout:** Scan items at checkout to pay. Mismatches will log a "System Mismatch Error".
  3. **Merge Carts:** Manually resolve camera tracking ID switches due to occlusion.

### Test Scenario 1: Safe Purchase (Green Gate Pass)
1. In the **Shelf Sensor** tab, select `Customer_1` and `Milk`.
2. Click **Pick Item (Lift from Shelf)**.
3. Switch to the **POS Checkout** tab, select `Customer_1` and `Milk`.
4. Click **Scan & Bill Item**.
5. Select `Customer_1` in the **Exit Gate Validation Counter** dropdown and click **Simulate Exit**.
6. Verify the green banner confirming a safe exit.

### Test Scenario 2: Shoplifting Detection (Red Alarm)
1. Go to **Shelf Sensor**, select `Customer_2` and `Lay's Chips`.
2. Click **Pick Item (Lift from Shelf)**.
3. Go directly to **Exit Gate Validation Counter**, select `Customer_2`, and click **Simulate Exit**.
4. A loud siren alarm will sound, a flashing security alert banner will appear, and a detailed JSON security log will be generated in the security center.

### Test Scenario 3: Camera ID Switch & Cart Merge
1. Go to **Shelf Sensor**, select `Customer_3` and `Coca-Cola`. Click **Pick Item**.
2. Under the video feed panel, select `Customer_3` in the occlusion dropdown and click **Simulate ID Switch**.
3. The camera has now lost track of Customer 3 and assigned them a new tracking ID (`Customer_4`).
4. Go to the **Merge Carts** tab. Select `Customer_3` as the Source ID and `Customer_4` as the Target ID.
5. Click **Merge Carts & Map ID**.
6. Verify that Customer 4's cart now contains the Coca-Cola picked by Customer 3, allowing them to proceed to checkout safely.
