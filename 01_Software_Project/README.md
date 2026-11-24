# Attend software product

The camera-station attendance app, management dashboard and clickable student
profiles, with the approved blue UI, optimised artwork and purposeful animation.
Research experiments, research results and the challenge pilot are kept outside
this product source. The earlier research package remains available separately.

## Install or update

Read START_HERE.txt. APPLY_PRODUCT_UPDATE.bat updates an existing working build
with a backup. For a clean product copy, IMPORT_CURRENT_DATA.bat copies your current
private operational records/accounts/gallery locally; START_LOCAL_STATION.bat then
launches the app in your existing working Python environment. Keep your existing
camera-source environment setting. The archive contains no personal database,
registered faces, keys, virtual environment or private model artifacts.

## Product navigation

Management: Overview, Mark attendance, Add student, Students, Attendance log,
Analytics dashboard, Attendance threshold, Reports and account/theme controls.
Gate security retains its registration/attendance permissions.

Students has search, sorting, current-gallery and explicit historical/all-profile
filters. A profile contains actual registered facts, monthly activity, date-filtered
attendance history, per-student CSV export and protected local photo previews.
There is no always-visible sidebar student list. Names in logs/analytics also link
to profiles. No uncollected student ID/contact/course fields are invented. Coverage
uses recorded campus dates, not scheduled classes or official exam eligibility.

## Firebase and GitHub

For the current Spark setup, run the software locally and use Firestore for shared
records and name/photo-count metadata. Face images are never uploaded by sync.
SQLite stays on the laptop for reliable offline recording/retries. Follow
docs/FIREBASE_SETUP.md. The optional cloud portal/deployment files remain for a
future billing-enabled Cloud Run setup; Spark cannot execute that cloud service.

Use .gitignore and tools/check_source_package.py before committing source. Do not
commit the private gallery, database, key files or backup directories. No GitHub
repository, Firebase resources or real records were modified by preparing this ZIP.

## Source layout

- app.py and runtime modules: local camera and attendance service
- students.py: management-only directory, profile/history/export/photo APIs
- dashboard_analytics.py: management filters and analytics
- templates/ and static/: product UI and original optimised images
- cloud_app.py/cloud_store.py: optional Firestore-backed online portal
- tests/: software unit/API/permission checks on disposable data
- tools/: private operational data import, Firestore setup and source checks
- docs/, deploy/, Firebase/Docker files: architecture and setup guidance

Live recognition remains pretrained VGG-Face, Haar and the unchanged liveness rule.
Run tests with your working environment:

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
python tests/flask_smoke.py
python tests/application_checks.py
```

Tests simulate hardware/model/cloud responses where stated. Real browser/camera,
Firebase delivery and final on-device checks are still required; see docs/VALIDATION.md.
