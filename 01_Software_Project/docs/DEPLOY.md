# Deploy the online portal

The camera remains on the local station. Hosted Mark attendance/Add student
pages link to that station; they do not capture a remote laptop camera. A station
URL using 127.0.0.1 works only for a viewer on that same laptop. For other devices,
use an intentionally configured reachable station address; the station must stay
running. This package does not open router ports or expose your laptop publicly.

## Prerequisites

Install the official Google Cloud CLI, Firebase CLI and Git. Authenticate in your
own terminal with `gcloud auth login` and `firebase login`. Complete FIREBASE_SETUP
first. The project must be billing-enabled and have these APIs enabled:
run.googleapis.com, cloudbuild.googleapis.com, artifactregistry.googleapis.com,
secretmanager.googleapis.com and firestore.googleapis.com.

Create a dedicated runtime service account, for example `attend-portal`, in your
project. Give it Firestore access (roles/datastore.user) and access to the specific
Secret Manager secret used below. The identity running source deployment also
needs the Cloud Run/source-build permissions described in Google's documentation.
Do not give the web service owner/editor permissions just to make deployment work.

Create a Secret Manager secret named `attend-session-key` containing a private
random string of at least 32 characters. Keep this value out of source files.
Grant the runtime account roles/secretmanager.secretAccessor on this secret.
Reusing the same secret across restarts keeps sessions valid; changing it logs
users out. The cloud app refuses to start with an absent/short secret.

## Deploy from PowerShell

From this repository root:

```powershell
.\deploy\deploy.ps1 -ProjectId YOUR_PROJECT_ID -ServiceAccount attend-portal@YOUR_PROJECT_ID.iam.gserviceaccount.com
```

To configure a reachable station URL instead of the default same-device URL:

```powershell
.\deploy\deploy.ps1 -ProjectId YOUR_PROJECT_ID -ServiceAccount attend-portal@YOUR_PROJECT_ID.iam.gserviceaccount.com -StationUrl "http://YOUR_STATION_ADDRESS:5000"
```

The script builds the supplied Dockerfile, deploys the lightweight cloud portal,
sets a maximum of one Cloud Run instance, attaches the secret, then deploys Hosting
rewrites and Firestore rules. The cloud image contains no camera/ML modules, face
images or local database. The source-upload allowlist also excludes private data.
The service ID is `attend-portal`; default region `asia-south1` is mirrored in
firebase.json. Override Region only with a Firebase-Hosting-supported Run region.

Cloud Run accepts public HTTP requests so Hosting can reach its sign-in page.
Application sessions/roles protect attendance pages and APIs. It does not make the
Firestore collections public. Responses containing account/data state use private,
no-store caching, and the cookie is named __session for Firebase Hosting forwarding.

Deployment has NOT been executed during package preparation. Inspect the returned
Hosting URL and complete DEPLOYMENT_CHECKS.md. No GitHub repository has been created
or changed by providing this source archive.

## Scale and scope

This is a small-cohort final-year prototype. Cloud requests currently read the
attendance collection before filtering in Python. For a large dataset, introduce
indexed Firestore queries/pagination and review read costs before scaling. There
is no scheduled-class model and no official exam-eligibility calculation.

Official references:
- https://firebase.google.com/docs/hosting/cloud-run
- https://firebase.google.com/docs/hosting/manage-cache
- https://firebase.google.com/docs/admin/setup
- https://docs.cloud.google.com/run/docs/container-contract
