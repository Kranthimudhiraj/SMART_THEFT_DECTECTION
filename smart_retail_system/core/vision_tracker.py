import cv2
import numpy as np
import time
import random
from ultralytics import YOLO
import sys
import os

# Import configuration
# Streamlit will run app.py from the parent directory, so we can import config directly
try:
    from config import (
        PRODUCTS, YOLO_MODEL_NAME, YOLO_CONF_THRESHOLD, YOLO_PERSON_CLASS,
        FRAME_WIDTH, FRAME_HEIGHT, SYNTHETIC_FEED_FPS
    )
except ImportError:
    # Fallback for relative imports
    from ..config import (
        PRODUCTS, YOLO_MODEL_NAME, YOLO_CONF_THRESHOLD, YOLO_PERSON_CLASS,
        FRAME_WIDTH, FRAME_HEIGHT, SYNTHETIC_FEED_FPS
    )

class YOLOTracker:
    def __init__(self):
        self.model = None
        self.initialized = False
        self.registered_interactions = set()  # set of (customer_id, object_key)
        self.initialize_model()

    def initialize_model(self):
        try:
            # Load YOLO model (downloads yolov8n.pt if not present)
            # We redirect standard output temporarily to prevent clutter
            self.model = YOLO(YOLO_MODEL_NAME)
            self.initialized = True
        except Exception as e:
            print(f"Warning: Failed to initialize YOLO model: {e}", file=sys.stderr)
            self.initialized = False

    def process_frame(self, frame, customer_statuses, customer_database=None, shelf_state=None, log_callback=None):
        """
        Process frame with YOLO, tracks people and objects, and returns:
        - annotated_frame (numpy array)
        - tracked_customers (dict: customer_id -> bounding_box (x1, y1, x2, y2))
        """
        if not self.initialized or self.model is None:
            # Fallback if model is not loaded
            return frame, {}

        tracked_customers = {}
        
        # Target COCO classes: 
        # 0: person
        # 39: bottle (Coca-Cola / Milk)
        # 41: cup (Coca-Cola)
        # 47: apple (Bread / general)
        # 24: backpack (Lay's Chips)
        # 26: handbag (Lay's Chips)
        # 46: banana (Chocolate Bar)
        # 49: orange (Chocolate Bar)
        # 48: sandwich (Bread)
        target_classes = [0, 39, 41, 47, 24, 26, 46, 49, 48]
        
        # Run YOLO tracking on the frame
        results = self.model.track(
            frame, 
            persist=True, 
            conf=YOLO_CONF_THRESHOLD, 
            classes=target_classes,
            verbose=False
        )

        annotated_frame = frame.copy()
        
        persons = []  # list of dict: {id, bbox: (x1, y1, x2, y2), status}
        objects = []  # list of dict: {class_name, track_id, bbox: (x1, y1, x2, y2)}
        
        if len(results) > 0 and results[0].boxes is not None:
            boxes = results[0].boxes
            for box in boxes:
                # Get coordinates
                if box.xyxy is None:
                    continue
                
                cls_id = int(box.cls[0].item())
                cls_name = self.model.names[cls_id]
                
                xyxy = box.xyxy[0].tolist()
                x1, y1, x2, y2 = map(int, xyxy)
                
                track_id = int(box.id[0].item()) if box.id is not None else None
                
                if cls_id == 0:  # Person
                    if track_id is None:
                        continue
                    customer_id = f"Customer_{track_id}"
                    status = customer_statuses.get(customer_id, "Safe")
                    persons.append({
                        "id": customer_id,
                        "bbox": (x1, y1, x2, y2),
                        "status": status
                    })
                    tracked_customers[customer_id] = (x1, y1, x2, y2)
                else:  # Store Object
                    objects.append({
                        "class_name": cls_name,
                        "track_id": track_id,
                        "bbox": (x1, y1, x2, y2)
                    })

        # Colors (BGR)
        BLUE = (255, 0, 0)
        ORANGE = (0, 165, 255)
        
        # Draw Persons (Blue bounding boxes)
        for p in persons:
            x1, y1, x2, y2 = p["bbox"]
            customer_id = p["id"]
            status = p["status"]
            
            # Draw Blue bounding box
            cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), BLUE, 2)
            
            # Draw label background
            label = f"{customer_id} ({status})"
            label_size, base_line = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            cv2.rectangle(
                annotated_frame, 
                (x1, y1 - label_size[1] - 5), 
                (x1 + label_size[0], y1), 
                BLUE, 
                cv2.FILLED
            )
            
            # Draw text
            cv2.putText(
                annotated_frame, 
                label, 
                (x1, y1 - 4), 
                cv2.FONT_HERSHEY_SIMPLEX, 
                0.5, 
                (255, 255, 255), 
                1, 
                cv2.LINE_AA
            )

        # Mapping COCO class names to retail products in config.py
        YOLO_CLASS_MAP = {
            "bottle": "Coca-Cola",
            "cup": "Coca-Cola",
            "backpack": "Lay's Chips",
            "handbag": "Lay's Chips",
            "orange": "Chocolate Bar",
            "banana": "Chocolate Bar",
            "apple": "Bread",
            "sandwich": "Bread"
        }

        # Draw Objects (Orange bounding boxes)
        for obj in objects:
            x1, y1, x2, y2 = obj["bbox"]
            cls_name = obj["class_name"]
            
            # Draw Orange bounding box
            cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), ORANGE, 2)
            
            # Map object name
            mapped_product_name = YOLO_CLASS_MAP.get(cls_name)
            display_name = mapped_product_name if mapped_product_name else cls_name.capitalize()
            
            # Draw label background
            label = display_name
            label_size, base_line = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            cv2.rectangle(
                annotated_frame, 
                (x1, y1 - label_size[1] - 5), 
                (x1 + label_size[0], y1), 
                ORANGE, 
                cv2.FILLED
            )
            
            # Draw text
            cv2.putText(
                annotated_frame, 
                label, 
                (x1, y1 - 4), 
                cv2.FONT_HERSHEY_SIMPLEX, 
                0.5, 
                (0, 0, 0), 
                1, 
                cv2.LINE_AA
            )

        # Interaction / Picking Logic (Proximity Intersection)
        current_intersections = set()
        
        for p in persons:
            px1, py1, px2, py2 = p["bbox"]
            customer_id = p["id"]
            
            for obj in objects:
                ox1, oy1, ox2, oy2 = obj["bbox"]
                cls_name = obj["class_name"]
                obj_track_id = obj["track_id"]
                
                # Bounding box intersection check
                intersect = max(px1, ox1) < min(px2, ox2) and max(py1, oy1) < min(py2, oy2)
                
                if intersect:
                    product_name = YOLO_CLASS_MAP.get(cls_name)
                    if product_name:
                        # Define a unique key for this object instance
                        obj_id_str = f"{obj_track_id}" if obj_track_id is not None else f"{ox1}_{oy1}"
                        object_key = f"{cls_name}_{obj_id_str}"
                        
                        current_intersections.add((customer_id, object_key))
                        
                        if (customer_id, object_key) not in self.registered_interactions:
                            self.registered_interactions.add((customer_id, object_key))
                            
                            # Automatically pick item from shelf simulation
                            if customer_database is not None and shelf_state is not None:
                                from core.shelf_sim import pick_item
                                success, msg = pick_item(product_name, customer_id, customer_database, shelf_state)
                                if success and log_callback is not None:
                                    log_callback(msg)
                                    log_callback(f"👁️ VISION TRIGGER: {customer_id} detected picking up {product_name} ({cls_name}).")
                                    
        # Clean up stale interactions (when customer moves away or object is no longer close)
        stale_interactions = self.registered_interactions - current_intersections
        for interaction in stale_interactions:
            self.registered_interactions.remove(interaction)

        return annotated_frame, tracked_customers


class SyntheticStoreSim:
    def __init__(self):
        # Store layout zones
        self.width = FRAME_WIDTH
        self.height = FRAME_HEIGHT
        
        # Shelves definitions (Zone boundaries for visualization)
        self.zones = {
            "Coca-Cola Shelf": {"x1": 50, "y1": 50, "x2": 200, "y2": 100, "color": (50, 50, 200)},
            "Lay's Chips Shelf": {"x1": 50, "y1": 130, "x2": 200, "y2": 180, "color": (50, 200, 200)},
            "Chocolate Shelf": {"x1": 50, "y1": 210, "x2": 200, "y2": 260, "color": (50, 100, 150)},
            "Milk Shelf": {"x1": 50, "y1": 290, "x2": 200, "y2": 340, "color": (200, 200, 200)},
            "Bread Shelf": {"x1": 50, "y1": 370, "x2": 200, "y2": 420, "color": (100, 150, 200)},
            "POS Checkout": {"x1": 450, "y1": 150, "x2": 580, "y2": 250, "color": (150, 150, 50)},
            "Exit Gate": {"x1": 480, "y1": 350, "x2": 600, "y2": 450, "color": (50, 150, 50)}
        }
        
        # Customers walking around
        # Each customer has: id, pos (x,y), targets (list of coordinates), current_target_index, speed, state
        self.customers = {
            "Customer_1": {
                "x": 350.0, "y": 420.0,
                "targets": [(125, 315), (515, 200), (540, 400)], # Milk -> POS -> Exit
                "target_idx": 0,
                "speed": 3.0,
                "color": (255, 105, 180), # Hot Pink
                "active": True
            },
            "Customer_2": {
                "x": 320.0, "y": 440.0,
                "targets": [(125, 155), (540, 400)], # Chips -> Exit Directly (Shoplifter!)
                "target_idx": 0,
                "speed": 2.5,
                "color": (0, 165, 255), # Orange
                "active": True
            },
            "Customer_3": {
                "x": 380.0, "y": 430.0,
                "targets": [(125, 235), (125, 370), (515, 200), (540, 400)], # Chocolate -> Bread -> POS -> Exit
                "target_idx": 0,
                "speed": 3.5,
                "color": (128, 0, 128), # Purple
                "active": True
            }
        }
        
        self.next_new_id = 4
        self.last_update = time.time()
        self.occlusion_active = False
        self.occlusion_customer = None

    def trigger_id_switch(self, target_customer="Customer_1"):
        """Simulates an ID switch (occlusion) for a customer."""
        if target_customer in self.customers and self.customers[target_customer]["active"]:
            old_data = self.customers[target_customer]
            new_id = f"Customer_{self.next_new_id}"
            self.next_new_id += 1
            
            # Create a new customer record at the same position and state
            self.customers[new_id] = {
                "x": old_data["x"],
                "y": old_data["y"],
                "targets": old_data["targets"],
                "target_idx": old_data["target_idx"],
                "speed": old_data["speed"],
                "color": old_data["color"],
                "active": True
            }
            
            # Deactivate the old customer ID
            old_data["active"] = False
            
            # Return old and new ID for state mapping updates
            return target_customer, new_id
        return None, None

    def update_positions(self):
        """Move customers along their target paths."""
        now = time.time()
        dt = min(now - self.last_update, 0.1) # cap delta time
        self.last_update = now
        
        for cid, c in list(self.customers.items()):
            if not c["active"]:
                continue
                
            targets = c["targets"]
            idx = c["target_idx"]
            
            if idx >= len(targets):
                # Customer has completed their path, deactivate them and respawn after a bit
                c["active"] = False
                # Re-spawn them at entrance after a random delay
                self.respawn_customer(cid)
                continue
                
            tx, ty = targets[idx]
            dx = tx - c["x"]
            dy = ty - c["y"]
            dist = np.hypot(dx, dy)
            
            step = c["speed"] * dt * 40 # Scale motion
            
            if dist <= step:
                # Arrived at waypoint
                c["x"] = float(tx)
                c["y"] = float(ty)
                c["target_idx"] += 1
            else:
                # Move closer
                c["x"] += (dx / dist) * step
                c["y"] += (dy / dist) * step

    def respawn_customer(self, old_cid):
        """Spawns a new customer at the entrance (bottom) with a fresh track ID."""
        new_id = f"Customer_{self.next_new_id}"
        self.next_new_id += 1
        
        # Pick a random path type
        path_type = random.choice([1, 2, 3])
        if path_type == 1:
            targets = [(125, 315), (515, 200), (540, 400)] # Milk -> POS -> Exit
        elif path_type == 2:
            targets = [(125, 75), (540, 400)] # Coca-Cola -> Exit Directly (Shoplifter)
        else:
            targets = [(125, 235), (515, 200), (540, 400)] # Chocolate -> POS -> Exit
            
        self.customers[new_id] = {
            "x": float(random.randint(300, 400)),
            "y": 460.0, # Entrance
            "targets": targets,
            "target_idx": 0,
            "speed": random.uniform(2.5, 3.8),
            "color": (random.randint(50, 220), random.randint(50, 220), random.randint(50, 220)),
            "active": True
        }

    def render(self, customer_statuses):
        """
        Draw the retail store layout and moving customers.
        Returns the frame and the dict of tracked customer bboxes.
        """
        self.update_positions()
        
        # Create dark/futuristic store canvas
        frame = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        frame[:] = (18, 18, 24) # Dark gray background
        
        # Draw grids/floor pattern
        for y in range(0, self.height, 40):
            cv2.line(frame, (0, y), (self.width, y), (28, 28, 36), 1)
        for x in range(0, self.width, 40):
            cv2.line(frame, (x, 0), (x, self.height), (28, 28, 36), 1)
            
        # Draw Shelves and Zones
        for name, z in self.zones.items():
            color = z["color"]
            # Draw translucent zone
            overlay = frame.copy()
            cv2.rectangle(overlay, (z["x1"], z["y1"]), (z["x2"], z["y2"]), color, cv2.FILLED)
            cv2.addWeighted(overlay, 0.25, frame, 0.75, 0, frame)
            # Draw border
            cv2.rectangle(frame, (z["x1"], z["y1"]), (z["x2"], z["y2"]), color, 1)
            # Label zone
            cv2.putText(
                frame, name, (z["x1"] + 5, z["y1"] + 25),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, (220, 220, 220), 1, cv2.LINE_AA
            )
            
        # Draw Entrance label
        cv2.putText(
            frame, "ENTRANCE", (320, 470),
            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (100, 100, 100), 1, cv2.LINE_AA
        )
        
        tracked_customers = {}
        
        # Draw Customers
        for cid, c in self.customers.items():
            if not c["active"]:
                continue
                
            x, y = int(c["x"]), int(c["y"])
            status = customer_statuses.get(cid, "Safe")
            
            # Determine security status color (BGR)
            if status == "Safe":
                status_color = (0, 255, 0)      # Green
            elif status == "Flagged":
                status_color = (0, 255, 255)    # Yellow
            else:  # "Alert"
                status_color = (0, 0, 255)      # Red
                
            # Draw customer outer circle (security status indicator)
            cv2.circle(frame, (x, y), 16, status_color, 2)
            # Draw customer inner circle
            cv2.circle(frame, (x, y), 10, c["color"], cv2.FILLED)
            
            # Draw text ID & status labels
            label = f"{cid}"
            cv2.putText(
                frame, label, (x - 30, y - 25),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1, cv2.LINE_AA
            )
            cv2.putText(
                frame, f"[{status}]", (x - 25, y - 12),
                cv2.FONT_HERSHEY_SIMPLEX, 0.35, status_color, 1, cv2.LINE_AA
            )
            
            # Create a mock bounding box matching the YOLO format
            x1, y1 = max(0, x - 20), max(0, y - 20)
            x2, y2 = min(self.width, x + 20), min(self.height, y + 20)
            tracked_customers[cid] = (x1, y1, x2, y2)
            
        return frame, tracked_customers
