# AI Attendance System — pilot source

Build: `2026.12.08-active-challenge3-turn-feedback`  
Researcher: Mohommed Hiras

This source matches the build used in the 12 December liveness pilot. The Windows
camera station uses Flask, OpenCV, DeepFace, MediaPipe and SQLite, with optional
Firestore synchronisation. The historical experiments and report are held separately.

[GitHub repository](https://github.com/Hiraz-cipher/AI-Attendance-system)  
The application is in `01_Software_Project`. The separate research source is in
`02_Research_and_Models`.

## Run the Windows camera station

1. Clone or download this repository and open `01_Software_Project` in Command Prompt.
2. Use a working Python 3.12 environment. For a new environment, run:

   ```bat
   py -3.12 -m venv .venv
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

3. The station defaults to camera index 1. If it opens the wrong camera, run
   `set CAM_SOURCE=0` in the same Command Prompt for a typical built-in webcam.
   Use the camera index that works on your station.
4. Run `START_LOCAL_STATION.bat` and open `http://127.0.0.1:5000`.
   The first run may require internet access for pretrained model assets.
   An empty install creates a local SQLite database and displays test-account
   details in the terminal. Use the supplied user-management script to change
   starter passwords before making the app available beyond local testing.
5. Register a consenting test user through the application to build a fresh local
   gallery. Restart verification from a clear camera view for each attempt.

For optional cloud sync, run `START_WITH_FIREBASE.bat` with your Firebase project
ID and a service-account file stored outside this source folder. Local recording
works with SQLite, and Firebase credentials are supplied by the operator.

This software folder contains application code, templates, static assets,
dependency specifications and tests. Source files exclude participant images, signed consent forms,
attendance databases, model caches and Firebase service-account files.

## Pilot source checks

The source was checked for Python and JavaScript syntax. Eighteen bundled
hardware-independent tests passed. A live camera or Firestore run was outside
the packaging checks.
