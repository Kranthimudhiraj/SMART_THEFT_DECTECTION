import os

# Product Catalog: Designated weight (g) and unit price ($)
PRODUCTS = {
    "Coca-Cola": {
        "weight": 350,   # grams
        "price": 1.99,   # USD
        "color": (255, 0, 0) # Red-ish (stored as RGB/Hex/BGR color)
    },
    "Lay's Chips": {
        "weight": 50,
        "price": 2.49,
        "color": (255, 255, 0) # Yellow-ish
    },
    "Chocolate Bar": {
        "weight": 100,
        "price": 0.99,
        "color": (139, 69, 19) # Brown-ish
    },
    "Milk": {
        "weight": 1000,
        "price": 3.49,
        "color": (240, 248, 255) # White-ish
    },
    "Bread": {
        "weight": 400,
        "price": 2.99,
        "color": (222, 184, 135) # Burlywood / Light Brown
    }
}

# YOLO Computer Vision Config
YOLO_MODEL_NAME = "yolov8n.pt"
YOLO_CONF_THRESHOLD = 0.4
YOLO_PERSON_CLASS = 0  # Class 0 is 'person' in standard COCO dataset

# Camera Configurations
DEFAULT_CAMERA_INDEX = 0
FRAME_WIDTH = 640
FRAME_HEIGHT = 480

# Simulation Parameters
SYNTHETIC_FEED_FPS = 15
SIM_SHELF_CAPACITIES = {
    "Coca-Cola": 10,
    "Lay's Chips": 15,
    "Chocolate Bar": 20,
    "Milk": 5,
    "Bread": 8
}
