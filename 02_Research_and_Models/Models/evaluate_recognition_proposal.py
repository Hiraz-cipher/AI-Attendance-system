"""
evaluate_recognition_proposal.py
------------------------------------
Builds and evaluates recognition models EXACTLY as your project proposal
describes: CNN embedding extraction (ResNet-50 / MobileNetV2 / FaceNet)
followed by a TRAINED classifier (SVM and KNN) fitted on top of those
embeddings — not nearest-neighbour distance matching like
evaluate_recognition.py.

This is the script that lets you honestly say "I trained a classifier":
scikit-learn's SVC.fit() / KNeighborsClassifier.fit() is genuine model
training — it learns decision boundaries from your gallery embeddings.
This is different from evaluate_recognition.py, which only measures raw
distance against DeepFace's built-in threshold and involves no training
step at all.

Method (6 combinations tested: 3 extractors x 2 classifiers):
  1. For each embedding extractor (ResNet-50, MobileNetV2, FaceNet):
     a. Extract embeddings for every gallery image  -> X_train, y_train
     b. Extract embeddings for every probe image     -> X_test,  y_test
     c. TRAIN an SVM classifier and a KNN classifier on (X_train, y_train)
     d. Predict on X_test, compare against y_test
     e. Report accuracy / precision / recall / F1 / confusion matrix,
        plus training time and per-image prediction latency

Requires: eval_data/gallery/<person>/*.jpg, eval_data/probe/<person>/*.jpg
          pip install tensorflow deepface scikit-learn matplotlib --break-system-packages

Output: results/proposal_model_<extractor>_<classifier>_predictions.csv
        results/confusion_matrix_<extractor>_<classifier>.png
        results/proposal_model_summary.csv
"""

import os
import time

import numpy as np
import cv2

from eval_utils import GALLERY_DIR, PROBE_DIR, RESULTS_DIR, write_csv, list_people, list_images, check_data_present
from feature_extractors import EXTRACTORS

CLASSIFIERS = ["SVM", "KNN"]


def build_classifier(kind):
    if kind == "SVM":
        from sklearn.svm import SVC
        return SVC(kernel="linear", probability=True)
    elif kind == "KNN":
        from sklearn.neighbors import KNeighborsClassifier
        return KNeighborsClassifier(n_neighbors=3)
    raise ValueError(f"Unknown classifier kind: {kind}")


def extract_split_embeddings(extractor, root_dir):
    """Returns (X, y, image_paths) — embeddings, labels, and source paths."""
    X, y, paths = [], [], []
    for person in list_people(root_dir):
        for img_path in list_images(os.path.join(root_dir, person)):
            img = cv2.imread(img_path)
            if img is None:
                print(f"  [warn] could not read {img_path}")
                continue
            try:
                emb = extractor.embed(img)
            except Exception as e:
                print(f"  [warn] failed to embed {img_path}: {e}")
                continue
            if emb is None:
                continue
            X.append(emb)
            y.append(person)
            paths.append(img_path)
    return np.array(X), np.array(y), paths


def compute_metrics(y_true, y_pred):
    from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix
    accuracy = accuracy_score(y_true, y_pred)
    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true, y_pred, average="macro", zero_division=0
    )
    labels = sorted(set(y_true) | set(y_pred))
    cm = confusion_matrix(y_true, y_pred, labels=labels)
    return accuracy, precision, recall, f1, cm, labels


def plot_confusion_matrix(cm, labels, title, out_path):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("  [warn] matplotlib not installed — skipping confusion matrix plot.")
        return

    fig, ax = plt.subplots(figsize=(max(6, len(labels) * 0.6), max(5, len(labels) * 0.6)))
    im = ax.imshow(cm, cmap="Greens")
    ax.set_xticks(range(len(labels)))
    ax.set_yticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=45, ha="right")
    ax.set_yticklabels(labels)
    ax.set_xlabel("Predicted")
    ax.set_ylabel("True")
    ax.set_title(title)

    for i in range(len(labels)):
        for j in range(len(labels)):
            ax.text(j, i, cm[i, j], ha="center", va="center",
                    color="white" if cm[i, j] > cm.max() / 2 else "black")

    fig.colorbar(im, ax=ax)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"  [saved] {out_path}")


def main():
    print("=== Proposal-Spec Recognition Models ===")
    print("Architectures: ResNet-50 / MobileNetV2 / FaceNet  |  Classifiers: SVM / KNN (trained)\n")

    ok, message = check_data_present(GALLERY_DIR, PROBE_DIR, min_people=2, min_images_per_person=2)
    if not ok:
        print(message)
        print("\nUse capture_eval_dataset.py (mode 1) to build the gallery/probe split first.")
        return

    summary_rows = []

    for extractor_name, extractor_cls in EXTRACTORS.items():
        print(f"\n--- Loading {extractor_name} and building embeddings ---")
        try:
            extractor = extractor_cls()
        except Exception as e:
            print(f"  [error] could not load {extractor_name}: {e}")
            print(f"  Skipping {extractor_name}. Check that tensorflow / deepface are installed "
                  f"(pip install tensorflow deepface --break-system-packages).")
            continue

        print("  Extracting gallery (training) embeddings...")
        X_train, y_train, _ = extract_split_embeddings(extractor, GALLERY_DIR)
        print("  Extracting probe (test) embeddings...")
        X_test, y_test, test_paths = extract_split_embeddings(extractor, PROBE_DIR)

        if len(X_train) == 0 or len(X_test) == 0:
            print(f"  [warn] no usable embeddings extracted for {extractor_name} — skipping.")
            continue

        for clf_name in CLASSIFIERS:
            print(f"\n  Training {clf_name} on {extractor_name} embeddings "
                  f"({len(X_train)} samples, {len(set(y_train))} people)...")
            clf = build_classifier(clf_name)

            start = time.perf_counter()
            clf.fit(X_train, y_train)  # <-- the actual training step
            train_time_ms = (time.perf_counter() - start) * 1000.0

            start = time.perf_counter()
            y_pred = clf.predict(X_test)
            predict_time_ms = (time.perf_counter() - start) * 1000.0
            per_image_latency_ms = predict_time_ms / len(X_test) if len(X_test) else 0

            accuracy, precision, recall, f1, cm, labels = compute_metrics(y_test, y_pred)

            rows = [
                {
                    "extractor": extractor_name,
                    "classifier": clf_name,
                    "true_label": yt,
                    "predicted_label": yp,
                    "correct": yt == yp,
                    "image": os.path.basename(p),
                }
                for yt, yp, p in zip(y_test, y_pred, test_paths)
            ]
            write_csv(
                os.path.join(RESULTS_DIR, f"proposal_model_{extractor_name}_{clf_name}_predictions.csv"),
                rows,
                fieldnames=["extractor", "classifier", "true_label", "predicted_label", "correct", "image"],
            )
            plot_confusion_matrix(
                cm, labels, f"{extractor_name} + {clf_name}",
                os.path.join(RESULTS_DIR, f"confusion_matrix_{extractor_name}_{clf_name}.png"),
            )

            summary_rows.append({
                "extractor": extractor_name,
                "classifier": clf_name,
                "accuracy": round(accuracy * 100, 2),
                "precision": round(precision * 100, 2),
                "recall": round(recall * 100, 2),
                "f1": round(f1 * 100, 2),
                "train_time_ms": round(train_time_ms, 2),
                "avg_predict_latency_ms": round(per_image_latency_ms, 2),
                "n_train": len(X_train),
                "n_test": len(X_test),
            })
            print(f"    -> accuracy={accuracy*100:.2f}%  precision={precision*100:.2f}%  "
                  f"recall={recall*100:.2f}%  f1={f1*100:.2f}%  "
                  f"(train={train_time_ms:.1f}ms, predict={per_image_latency_ms:.2f}ms/img)")

    if summary_rows:
        write_csv(
            os.path.join(RESULTS_DIR, "proposal_model_summary.csv"),
            summary_rows,
            fieldnames=["extractor", "classifier", "accuracy", "precision", "recall", "f1",
                        "train_time_ms", "avg_predict_latency_ms", "n_train", "n_test"],
        )
        print("\n=== Summary — all extractor x classifier combinations ===")
        for r in summary_rows:
            print(f"{r['extractor']:12s} + {r['classifier']:4s} | acc={r['accuracy']}% | f1={r['f1']}% | "
                  f"train={r['train_time_ms']}ms | predict={r['avg_predict_latency_ms']}ms/img")
    else:
        print("\nNo results produced. Check that tensorflow and deepface installed correctly "
              "and that eval_data/gallery + eval_data/probe have real images.")


if __name__ == "__main__":
    main()
