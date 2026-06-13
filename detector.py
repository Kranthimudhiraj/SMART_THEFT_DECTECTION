from ultralytics import YOLO
import cv2

print("Loading YOLO model...")
model = YOLO("yolov8n.pt")
print("YOLO model loaded!")

print("Opening webcam...")
cap = cv2.VideoCapture(0)

if not cap.isOpened():
    print("Error: Could not open webcam!")
    exit()

print("Webcam opened successfully!")

while True:
    success, frame = cap.read()

    if not success:
        print("Failed to read frame")
        break

    results = model(frame)

    annotated_frame = results[0].plot()

    cv2.imshow("Person Detection", annotated_frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()