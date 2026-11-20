"""Export real logged attempts to a training CSV:  python export_training_data.py"""
from app import app
from feature_store import export_training_csv

if __name__ == "__main__":
    with app.app_context():
        n = export_training_csv("data/real_features.csv")
    print(f"Wrote {n} training rows to data/real_features.csv")
    print("Train with: python ml_train.py data/real_features.csv")
