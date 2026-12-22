
from pathlib import Path
import pickle

import numpy as np
from PIL import Image, ImageFilter, ImageStat

MODEL_PATH = Path(__file__).parent / "ml" / "knn_model.pkl"


def extract_features(image_path):
    image = Image.open(image_path).convert("L")
    image = image.resize((256, 256))

    pixels = np.array(image, dtype=np.float32)

    brightness = float(np.mean(pixels))
    contrast = float(np.std(pixels))

    edges = image.filter(ImageFilter.FIND_EDGES)
    edge_strength = float(ImageStat.Stat(edges).mean[0])

    sharp_image = image.filter(ImageFilter.UnsharpMask(radius=2))
    sharpness = float(
        np.mean(np.abs(
            np.array(sharp_image, dtype=np.float32) - pixels
        ))
    )

    return [brightness, contrast, edge_strength, sharpness]


def check_image_quality(image_path):
    if not MODEL_PATH.exists():
        return {
            "status": "model_not_trained",
            "message": "KNN model is not trained yet"
        }

    with open(MODEL_PATH, "rb") as file:
        model = pickle.load(file)

    features = extract_features(image_path)
    prediction = model.predict([features])[0]

    return {
        "status": prediction,
        "good_quality": prediction == "good",
        "message": (
            "Image quality is sufficient"
            if prediction == "good"
            else "Please take a clearer photo"
        )
    }
