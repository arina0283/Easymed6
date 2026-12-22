
from pathlib import Path
import pickle

from sklearn.neighbors import KNeighborsClassifier

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from quality_knn import extract_features

BASE_DIR = Path(__file__).parent.parent
DATASET_DIR = BASE_DIR / "dataset"
MODEL_PATH = Path(__file__).parent / "knn_model.pkl"

X = []
y = []

for label in ["good", "bad"]:
    folder = DATASET_DIR / label

    for image_path in folder.iterdir():
        if image_path.suffix.lower() not in [
            ".jpg", ".jpeg", ".png", ".webp"
        ]:
            continue

        try:
            features = extract_features(image_path)
            X.append(features)
            y.append(label)
        except Exception as error:
            print(f"Skipped {image_path.name}: {error}")

if len(X) < 6 or len(set(y)) < 2:
    print("Add at least 3 good and 3 bad images first.")
    raise SystemExit(1)

k = min(3, len(X))

model = KNeighborsClassifier(n_neighbors=k)
model.fit(X, y)

with open(MODEL_PATH, "wb") as file:
    pickle.dump(model, file)

print("KNN model trained successfully!")
print("Images:", len(X))
print("Good:", y.count("good"))
print("Bad:", y.count("bad"))
print("Saved to:", MODEL_PATH)
