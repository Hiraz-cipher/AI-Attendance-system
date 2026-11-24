# Research and models

This folder is separate from the running software. No research pages are added to the product menu. Existing original captured images and result files are retained; no experiments were rerun while arranging this package.

- Models/: current experiment scripts for CNN embeddings, independent SVM/KNN comparisons, detectors and liveness.
- Models/eval_data/: original captured research images available in the supplied archive; private and ignored by Git.
- Models/results/: original recognition/detector/liveness CSVs and figures; unchanged, private and ignored by Git.
- Evidence/: original run records plus the previously supplied saved-detector summary/JSON; immutable source evidence, ignored by Git.
- Report_Drafts/: the existing draft report and its PDF; not finalised in this update, ignored by Git.
- Archive/Legacy_Harness/: earlier duplicate evaluation scripts retained for reference, not the active workflow.
- Rerun_Results/: new outputs from the current comparison scripts, separate from original results.

From this folder, using the working Python 3.12 environment:

```powershell
py -3.12 Models/run_saved_detector_comparison.py --inventory-only
# Optional new experiments only, not needed to use the product:
py -3.12 Models/evaluate_recognition_svm.py
py -3.12 Models/evaluate_recognition_knn.py
py -3.12 Models/evaluate_liveness.py
```

The saved-detector runner continues to use existing bright/normal/pose images and excludes low light. It writes a new timestamped run under evidence/detector_saved_images; it does not replace original evidence. Other active evaluations use Rerun_Results. Liveness imports the unchanged operational module from ../01_Software_Project.

No fitted SVM/KNN classifier binaries or downloaded CNN/YOLO weights were present in the supplied source. This package contains the actual available scripts, results and captured data; it does not fabricate model artifacts. Existing dataset/*.pkl files are operational DeepFace caches and are imported privately with the software gallery, not research-trained classifiers. Downloads/caches on the laptop remain external.

GitHub normally includes scripts, requirements and instructions only; participant images, identifying figures/prediction tables and drafts remain on disk. Do not upload this whole ZIP to Firebase or publish it as a public GitHub release asset. Firestore holds attendance/student metadata; research data stays here.
