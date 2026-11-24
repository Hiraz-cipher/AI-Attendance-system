For this packaged Spark project, start with ../FIREBASE_SPARK_START_HERE.md. The optional online-portal/account steps below apply only to a future hosted portal.

# Firebase setup

The repository contains deployment configuration, not your project identity or
credentials. No records/accounts have been uploaded by preparing this package.

## 1 Create or select your project

Use a dedicated attendance Firebase project. The included rules deny all direct
browser-SDK access to its database.

Open https://console.firebase.google.com/ and select the intended project. Note
its **Project ID**, not just its display name. Create a **Cloud Firestore Standard
edition, Native mode, (default) database** if it does not exist. Production-mode
rules are appropriate: browser SDK access is denied; server SDK access uses IAM.
Choose the database location deliberately; it is not moved by this deployment.

Cloud Run + Firebase Hosting requires a billing-enabled Firebase Blaze project.
Billing, Firestore/Cloud Run/Cloud Build usage and any region-dependent costs are
your account's responsibility. The deployment script does not enable billing.

## 2 Configure the local camera station

Keep the service-account JSON outside the repository, for example in a private
folder under your Windows profile. Never upload it to GitHub or this chat.
The station identity needs Firestore read/write permission (for example
roles/datastore.user on this project). Use this identity only on the trusted
station. Cloud Run uses its own runtime service-account identity instead.

Use the Python environment that already runs your camera software. Install just
firebase-admin if it is missing; do not upgrade the working ML environment merely
to apply this package. In PowerShell, from the repository root:

```powershell
py -3.12 -m pip install firebase-admin
$env:FIREBASE_PROJECT_ID = "YOUR_PROJECT_ID"
$env:FIREBASE_CREDENTIALS_PATH = "C:\PRIVATE\your-service-account.json"
py -3.12 tools/firebase_setup.py review
```

The review command only counts valid local records and gallery names. To send the
reviewed records to the project explicitly (name/date/time and names only):

```powershell
py -3.12 tools/firebase_setup.py upload-records --project YOUR_PROJECT_ID
```

The migration creates missing attendance documents and retains existing cloud
records. Normal station retry sync writes stable name/date documents. This is a
single-station project; do not run different unsynchronised station databases as
independent writers. There is no remote deletion of attendance in this release.

## 3 Provision an online account

Online accounts are explicit Firestore records, separate from existing SQLite
station accounts. No starter cloud account or default cloud password is seeded.
Passwords are prompted locally and only hashes are stored:

```powershell
py -3.12 tools/firebase_setup.py create-online-user --username YOUR_USERNAME --role management --project YOUR_PROJECT_ID
```

The command refuses to overwrite an existing online account. Enable/disable an
account with its `enabled` boolean under `portal_users` using an authorised admin.
Online sign-in is server-side username/password authentication, not Firebase
Authentication SDK login. Security rules deny direct browser database access.

## 4 Start syncing

Use START_WITH_FIREBASE.bat and enter the same project ID and external credentials
path, or run app.py in the environment above. Existing camera-source environment
variables are preserved. The worker retries queued events and syncs gallery names
in the background. Registered face files, CNN embeddings and camera frames stay on
the laptop. A configured flag is not proof that a specific document was delivered.
