from ultralytics import YOLO

def main():
    # Load a model
    # Use 'yolov8n.yaml' to build a new model from scratch
    # or 'yolov8n.pt' to load a pretrained model (recommended for training)
    model = YOLO("yolov8n.pt")

    # Train the model
    # Note: Make sure the dataset is placed in ../data/ and configured in data.yaml
    # We use a placeholder data path here.
    results = model.train(
        data="data.yaml", 
        epochs=100, 
        imgsz=640, 
        batch=16,
        project="runs/train",
        name="yolov8_object_detection"
    )

if __name__ == "__main__":
    main()
