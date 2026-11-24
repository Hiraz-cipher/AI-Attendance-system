# Your Firebase setup: attendance-system-uwl (Spark)

Run these steps inside 01_Software_Project. Firestore stores attendance and student name/photo-count metadata. The Flask camera app runs on your laptop. Research files, face images, embeddings and key files are not uploaded to Firestore.

1. First import your latest working data with IMPORT_CURRENT_DATA.bat. Then run START_LOCAL_STATION.bat and check login, Students, attendance and dashboard locally.
2. Keep your service-account JSON in C:\Users\Asus\FirebaseKeys, outside the package. Keep the actual JSON filename; it is not included here.
3. Run START_WITH_FIREBASE.bat. Enter attendance-system-uwl and the full path to your own JSON file. Existing camera environment settings are preserved.
4. Check the console and the Firestore Data tab for actual document delivery. Normal startup sync sends queued events and current gallery metadata. Starting it alone does not import every old historical attendance row.

To review and import older local attendance, use PowerShell in this folder:

```powershell
$env:FIREBASE_PROJECT_ID = "attendance-system-uwl"
$env:FIREBASE_CREDENTIALS_PATH = "C:\Users\Asus\FirebaseKeys\YOUR_ACTUAL_KEY_FILENAME.json"
py -3.12 tools/firebase_setup.py review
# After reviewing the count, explicitly upload missing historical records:
py -3.12 tools/firebase_setup.py upload-records --project attendance-system-uwl
```

Existing cloud attendance documents are retained by this historical import. Use your working Python environment; install firebase-admin only if missing.

If you use the Firebase CLI, the Spark-specific file deploys ONLY the included Firestore rules:

```powershell
firebase login
firebase deploy --only firestore:rules --config firebase.spark.json --project attendance-system-uwl
```

These rules deny direct browser-SDK database access. The trusted Python Admin SDK uses service-account IAM. Do not change them to allow public access to make the app work.

The standard firebase.json and deploy/ scripts are optional future Cloud Run portal configuration requiring a billing-enabled setup. Use firebase.spark.json for the current Spark database workflow. Firebase Hosting alone cannot execute this Python camera/Flask app. No deployment, cloud writes or account changes were performed when this package was assembled.
