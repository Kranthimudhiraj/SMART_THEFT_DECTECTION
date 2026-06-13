from ultralytics import YOLO

print("Step 1: Import successful")

try:
    model = YOLO("yolov8n.pt")
    print("Step 2: Model loaded successfully!")
except Exception as e:
    print("Error while loading model:")
    print(e)