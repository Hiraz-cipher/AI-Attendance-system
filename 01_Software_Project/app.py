import os
os.environ.setdefault("TF_NUM_INTRAOP_THREADS", "2")
os.environ.setdefault("TF_NUM_INTEROP_THREADS", "1")
import atexit
import logging
import cv2
import sqlite3
import csv
import io
import os
import re
import time
import secrets
import numpy as np
from datetime import datetime, timedelta
from flask import Flask, render_template, Response, jsonify, send_file, request, session, redirect, url_for

from face_engine import FaceEngine
from challenge_liveness import ChallengeLivenessDetector as LivenessDetector
from camera_stream import CameraStream, parse_source
from auth import init_users_table, seed_default_users, verify_login, login_required, role_required
from firebase_sync import init_firebase, status as sync_status, stop_sync
from storage import initialize, record
from verification import VerificationGuard, VerificationSchedule
from analysis_worker import AnalysisWorker
from analysis_status import AnalysisStatus
from analysis_frames import prepare_analysis_frame, detection_min_size, source_face_crop

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)
app = Flask(__name__)
UI_VERSION = "2026.12.08-active-challenge3-turn-feedback"
analysis_status = AnalysisStatus()

@app.after_request
def version_response(response):
    response.headers["X-Attendance-Version"] = UI_VERSION
    if response.mimetype in ("text/html", "multipart/x-mixed-replace"):
        response.headers["Cache-Control"] = "no-store"
    return response


# Session cookies need a secret key to be signed. Falls back to a randomly
# generated key if FLASK_SECRET_KEY isn't set — which works fine for a single
# long-running process, but means everyone gets logged out if you restart the
# app without setting FLASK_SECRET_KEY explicitly. For anything beyond local
# testing, set a fixed value: set FLASK_SECRET_KEY=<random-string> (Windows)
# before running python app.py.
app.secret_key = os.environ.get("FLASK_SECRET_KEY", secrets.token_hex(32))

# --- Configuration ---
DATASET_DIR = "dataset"
DB_FILE = "attendance.db"
MODEL_NAME = "VGG-Face"
RECOGNITION_INTERVAL = 2.0  # seconds between recognition attempts per stream
ANALYSIS_MAX_EDGE = int(os.environ.get("ATTENDANCE_ANALYSIS_MAX_EDGE", "640"))

# Camera source: either an integer index for a locally plugged-in webcam (0, 1, 2...),
# or a string URL to stream from a phone camera app (e.g. IP Webcam on Android).
#   Local webcam example: CAM_SOURCE = 0
#   Phone stream example: CAM_SOURCE = "http://192.168.1.42:8080/video"
CAM_SOURCE = parse_source(os.environ.get("CAM_SOURCE", os.environ.get("ATTENDANCE_CAMERA_INDEX", "1")))

engine = FaceEngine(dataset_dir=DATASET_DIR, model_name=MODEL_NAME)

# One shared camera reader for the whole app — the dashboard's live feed and
# the registration page's preview both read from this instead of each
# opening their own connection to the camera (see camera_stream.py for why).
camera = CameraStream(CAM_SOURCE, backend=os.environ.get("CAMERA_BACKEND", "auto"))
atexit.register(camera.stop)
camera.start()


# --- Database ---
def init_db():
    initialize(DB_FILE)

init_db()
init_users_table()
seed_default_users()
init_firebase(DB_FILE)
atexit.register(stop_sync)


def mark_attendance(name):
    return record(DB_FILE, name)


@app.route("/api/sync/status")
@role_required("management")
def get_sync_status():
    return jsonify(sync_status())


@app.route("/api/verification/status")
@role_required("security", "management")
def get_verification_status():
    return jsonify(analysis_status.snapshot())


# --- Video stream: Mark Attendance (dashboard live feed) ---
def camera_placeholder(message="Camera unavailable - check phone connection"):
    frame = np.full((360, 640, 3), (36, 27, 18), dtype=np.uint8)
    cv2.putText(frame, message, (16, 180), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (230, 230, 230), 1)
    ok, buffer = cv2.imencode(".jpg", frame)
    return b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + buffer.tobytes() + b"\r\n" if ok else b""


def attendance_prompt(detector, prompt):
    """Show when a prompted action can be accepted by the existing challenge."""
    challenge = detector.challenge
    if getattr(challenge, "phase", None) != "action":
        return prompt
    label, separator, instruction = prompt.partition(": ")
    if not separator or not instruction:
        return prompt
    if getattr(challenge, "action_armed", None) is True:
        return f"{label}: READY — {instruction}"
    return f"{label}: GET READY — look straight, eyes open"


def generate_analysis_frames():
    """Analyse fresh frames; the separate preview handles all JPEG rendering.

    After initial identification, sample liveness without repeated CNN stalls.
    A completed random challenge triggers identity confirmation. This preserves
    VerificationGuard: liveness collected for a changed/unknown face never
    becomes an accepted attendance decision for the old identity.
    """
    liveness = None
    camera.start()
    analysis_status.update("Starting liveness analysis", result="")
    guard = VerificationGuard()
    schedule = VerificationSchedule(RECOGNITION_INTERVAL)
    captured_at = None

    try:
        while True:
            frame, fresh_at = camera.get_frame_since(captured_at)
            if frame is None and camera.is_open():
                time.sleep(0.01)
                continue
            captured_at = fresh_at
            if frame is None:
                if liveness is not None:
                    guard.clear(liveness)
                schedule.reset()
                analysis_status.update("Camera unavailable; check phone connection", result="")
                yield b""
                time.sleep(0.5)
                continue

            analysis_frame = prepare_analysis_frame(frame, ANALYSIS_MAX_EDGE)
            faces = engine.detect_faces(
                analysis_frame, min_size=detection_min_size(frame, analysis_frame))
            # Do not spend a landmark pass on absent/ambiguous faces. The
            # registered-identity and fresh-liveness state must both be reset.
            if len(faces) != 1:
                if liveness is not None:
                    guard.clear(liveness)
                schedule.reset()
                analysis_status.update("No face detected - face the camera" if len(faces) == 0 else "Only one person should be in view", result="")
                yield b""
                continue

            if liveness is None:
                try:
                    liveness = LivenessDetector()
                except Exception:
                    analysis_status.update("Liveness failed to start - see terminal", result="")
                    logging.exception("Liveness initialization failed")
                    yield b""
                    time.sleep(2)
                    continue

            live_status = liveness.process(frame)
            if schedule.due(live_status, time.monotonic()):
                analysis_status.update("Recognising face - please wait")
                name = engine.identify(source_face_crop(frame, analysis_frame, faces[0]))
                verified = guard.check(name, live_status, liveness)
                schedule.completed(name, verified, time.monotonic())
                recognition_error = getattr(engine, "last_error", None)
                if name and verified:
                    inserted = mark_attendance(name)
                    result = "Attendance saved" if inserted else "Already recorded today"
                    analysis_status.update("Face check completed", result=f"{name}: {result}")
                    # A completed interaction authorizes exactly one decision.
                    guard.clear(liveness)
                elif name:
                    analysis_status.update(attendance_prompt(liveness, liveness.challenge.prompt()), result=f"Recognised: {name}; challenge not yet verified")
                elif recognition_error:
                    analysis_status.update("Recognition error - see terminal", result=recognition_error)
                else:
                    analysis_status.update("No registered match found", result="Unknown person; attendance not recorded")
            elif guard.identity:
                analysis_status.update(attendance_prompt(liveness, live_status['challenge_prompt']))
            # AnalysisWorker consumes this control yield. The user always sees
            # generate_frames(), which reads and encodes the fresh raw preview.
            yield b""
    finally:
        if liveness is not None:
            liveness.close()


attendance_analysis = AnalysisWorker(generate_analysis_frames, on_error=lambda: analysis_status.update("Analysis failed - see terminal", result=""))
atexit.register(attendance_analysis.close)


def generate_frames():
    """Fresh camera preview, independent of expensive model processing.
    Never labels a raw/unverified frame as Live. One shared analysis worker
    retains the original identity + liveness gate and database writes.
    """
    camera.start()
    attendance_analysis.acquire()
    try:
        while True:
            # Always render a fresh camera frame. Show processing feedback as
            # historical text, never a stale green image of a different person.
            frame = camera.get_frame()
            if frame is None:
                yield camera_placeholder()
            else:
                if frame.shape[1] > 960:
                    height = round(frame.shape[0] * 960 / frame.shape[1])
                    frame = cv2.resize(frame, (960, height))
                state = analysis_status.snapshot()
                message = state["message"]
                if message.startswith("Recognising"):
                    message += f" ({state['age_seconds']:.0f}s)"
                elif state["age_seconds"] > 10:
                    message += f" - last update {state['age_seconds']:.0f}s ago"
                cv2.rectangle(frame, (0, 0), (frame.shape[1], 78), (24, 24, 24), -1)
                cv2.putText(frame, message[:100], (12, 27), cv2.FONT_HERSHEY_SIMPLEX,
                            0.53, (0, 215, 255), 1)
                if state["last_result"]:
                    label = f"Last check ({state['result_age_seconds']:.0f}s ago): {state['last_result']}"
                    cv2.putText(frame, label[:115], (12, 57), cv2.FONT_HERSHEY_SIMPLEX,
                                0.48, (240, 240, 240), 1)
                ok, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
                if ok:
                    yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + buffer.tobytes() + b"\r\n"
            time.sleep(0.05)  # preview target <=20 FPS; actual driver/CPU may be lower
    finally:
        attendance_analysis.release()


# --- Video stream: Add Student (registration preview, no recognition/marking) ---
def generate_register_frames():
    while True:
        frame = camera.get_frame()
        if frame is None:
            time.sleep(0.05)
            continue

        display_frame = frame.copy()
        faces = engine.detect_faces(frame)

        if len(faces) == 1:
            x, y, w, h = faces[0]
            cv2.rectangle(display_frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
            cv2.putText(display_frame, "Ready to capture", (x, y - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        elif len(faces) > 1:
            for (x, y, w, h) in faces:
                cv2.rectangle(display_frame, (x, y), (x + w, y + h), (0, 0, 255), 2)
            cv2.putText(display_frame, "Only one person at a time", (20, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
        else:
            cv2.putText(display_frame, "No face detected", (20, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 165, 255), 2)

        ret, buffer = cv2.imencode(".jpg", display_frame)
        yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + buffer.tobytes() + b"\r\n")


# --- Auth ---
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        role = verify_login(username, password)

        if role:
            session["username"] = username
            session["role"] = role
            next_url = request.args.get("next")
            if next_url:
                return redirect(next_url)
            return redirect(url_for("mark_attendance_page") if role == "security" else url_for("index"))

        return render_template("login.html", error="Incorrect username or password.")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/mark-attendance")
@role_required("security", "management")
def mark_attendance_page():
    # Security gets a stripped-down, sidebar-free page (mark_attendance.html)
    # so they can't see or navigate to pages they don't have access to.
    # Management gets the same live feed inside the full dashboard layout.
    if session.get("role") == "management":
        return render_template("mark_attendance_admin.html", active_page="mark")
    return render_template("mark_attendance.html")








@app.errorhandler(403)
def forbidden(e):
    return render_template("403.html"), 403


# --- Routes ---
@app.route("/")
@role_required("management")
def index():
    return render_template("overview.html", active_page="overview")


@app.route("/log")
@role_required("management")
def log_page():
    return render_template("log.html", active_page="log")


@app.route("/analytics")
@role_required("management")
def analytics_page():
    return render_template("analytics.html", active_page="analytics")


@app.route("/eligibility")
@role_required("management")
def eligibility_page():
    return render_template("eligibility.html", active_page="eligibility")


@app.route("/reports")
@role_required("management")
def reports_page():
    return render_template("reports.html", active_page="reports")


@app.route("/video_feed")
@role_required("security", "management")
def video_feed():
    return Response(generate_frames(), mimetype="multipart/x-mixed-replace; boundary=frame")


# --- Add Student (registration) ---
def _safe_student_dirname(name):
    """Turns a display name into a safe folder name: letters, numbers,
    spaces and underscores only, collapsed and trimmed. Prevents path
    traversal (e.g. someone typing '../../etc') and filesystem-illegal
    characters from ever reaching os.path.join."""
    name = name.strip()
    name = re.sub(r"[^A-Za-z0-9 _-]", "", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name


@app.route("/register")
@role_required("security", "management")
def register_page():
    return render_template("register.html", active_page="register")


@app.route("/register_feed")
@role_required("security", "management")
def register_feed():
    return Response(generate_register_frames(), mimetype="multipart/x-mixed-replace; boundary=frame")


@app.route("/api/register/capture", methods=["POST"])
@role_required("security", "management")
def register_capture():
    data = request.get_json(silent=True) or {}
    raw_name = data.get("name", "")
    name = _safe_student_dirname(raw_name)

    if not name:
        return jsonify({"ok": False, "error": "Please enter a valid student name."}), 400

    frame = camera.get_frame()
    if frame is None:
        return jsonify({"ok": False, "error": "Camera not ready yet — try again in a moment."}), 503

    faces = engine.detect_faces(frame)
    if len(faces) == 0:
        return jsonify({"ok": False, "error": "No face detected. Make sure your face is clearly visible."}), 422
    if len(faces) > 1:
        return jsonify({"ok": False, "error": "Multiple faces detected. Only one person should be in frame."}), 422

    x, y, w, h = faces[0]
    roi = frame[y:y + h, x:x + w]
    roi_resized = cv2.resize(roi, (160, 160))

    student_dir = os.path.join(DATASET_DIR, name)
    os.makedirs(student_dir, exist_ok=True)

    existing = [f for f in os.listdir(student_dir) if f.lower().endswith((".jpg", ".jpeg", ".png"))]
    next_index = len(existing)
    filename = os.path.join(student_dir, f"{name}_{next_index:02d}.jpg")
    cv2.imwrite(filename, roi_resized)

    return jsonify({"ok": True, "count": next_index + 1})


@app.route("/api/register/finish", methods=["POST"])
@role_required("security", "management")
def register_finish():
    data = request.get_json(silent=True) or {}
    name = _safe_student_dirname(data.get("name", ""))
    student_dir = os.path.join(DATASET_DIR, name)

    photo_count = 0
    if os.path.isdir(student_dir):
        photo_count = len([f for f in os.listdir(student_dir) if f.lower().endswith((".jpg", ".jpeg", ".png"))])

    if photo_count < 5:
        return jsonify({"ok": False, "error": "Capture at least five photos before saving this student."}), 400

    # Refresh pretrained-model gallery embeddings for registered students.
    if not engine.rebuild_embeddings():
        return jsonify({"ok": False, "error": engine.last_error or "Registration embedding refresh failed."}), 503

    return jsonify({"ok": True, "photo_count": photo_count})


@app.route("/api/attendance")
@role_required("management")
def get_attendance():
    """Attendance log rows. Accepts ?date=YYYY-MM-DD (defaults to today) so
    the Attendance Log page can look back at any past day, not just today."""
    date_str = request.args.get("date") or datetime.now().strftime("%Y-%m-%d")
    with sqlite3.connect(DB_FILE) as conn:
        rows = conn.execute(
            "SELECT name, time FROM attendance WHERE date=? ORDER BY time DESC", (date_str,)
        ).fetchall()
    return jsonify([{"name": r[0], "time": r[1]} for r in rows])


@app.route("/api/attendance/summary")
@role_required("management")
def get_summary():
    """Per-person total attendance days — feeds a chart on the dashboard (Layer 7)."""
    with sqlite3.connect(DB_FILE) as conn:
        rows = conn.execute(
            "SELECT name, COUNT(DISTINCT date) as days FROM attendance GROUP BY name ORDER BY days DESC"
        ).fetchall()
    return jsonify([{"name": r[0], "days": r[1]} for r in rows])


@app.route("/api/attendance/stats")
@role_required("management")
def get_stats():
    """KPI numbers for the dashboard home: total registered, present/absent,
    and attendance percentage — matches the project spec's Dashboard Home
    requirements. Accepts ?range=today|week|month (default today), driven by
    the Today/This Week/This Month pill tabs on the dashboard.
    'Present' means at least one verified check-in somewhere in that window,
    not present on every single day of it."""
    total_registered = 0
    if os.path.isdir(DATASET_DIR):
        total_registered = sum(
            1 for entry in os.listdir(DATASET_DIR)
            if os.path.isdir(os.path.join(DATASET_DIR, entry))
        )

    range_param = request.args.get("range", "today")
    lookback_days = {"today": 0, "week": 6, "month": 29}
    if range_param not in lookback_days:
        range_param = "today"
    today = datetime.now().date()
    first_day = today - timedelta(days=lookback_days[range_param])

    with sqlite3.connect(DB_FILE) as conn:
        present = conn.execute(
            "SELECT COUNT(DISTINCT name) FROM attendance WHERE date BETWEEN ? AND ?",
            (first_day.isoformat(), today.isoformat()),
        ).fetchone()[0]

    absent = max(total_registered - present, 0)
    percentage = round((present / total_registered) * 100, 1) if total_registered else 0.0

    return jsonify({
        "range": range_param,
        "total_registered": total_registered,
        "present_today": present,
        "absent_today": absent,
        "attendance_percentage": percentage,
    })


@app.route("/api/attendance/trends")
@role_required("management")
def get_trends():
    """Daily present-count for the last 14 days — feeds the weekly/monthly
    trend chart the spec calls for under Analytics."""
    with sqlite3.connect(DB_FILE) as conn:
        rows = conn.execute(
            """
            SELECT date, COUNT(DISTINCT name) as present
            FROM attendance
            WHERE date >= date('now', '-13 days')
            GROUP BY date
            ORDER BY date ASC
            """
        ).fetchall()
    return jsonify([{"date": r[0], "present": r[1]} for r in rows])


def _compute_eligibility(threshold):
    """Shared by the JSON endpoint and the CSV export so both always agree.
    'Attendance %' here = (days this student was marked present) / (total
    distinct days ANYONE was marked present, i.e. how many sessions the
    system has actually recorded) * 100. Registered students who never
    attended a single session still appear, at 0%."""
    all_students = []
    if os.path.isdir(DATASET_DIR):
        all_students = sorted(
            entry for entry in os.listdir(DATASET_DIR)
            if os.path.isdir(os.path.join(DATASET_DIR, entry))
        )

    with sqlite3.connect(DB_FILE) as conn:
        total_days = conn.execute("SELECT COUNT(DISTINCT date) FROM attendance").fetchone()[0]
        present_by_name = dict(conn.execute(
            "SELECT name, COUNT(DISTINCT date) FROM attendance GROUP BY name"
        ).fetchall())

    results = []
    for name in all_students:
        present_days = present_by_name.get(name, 0)
        percentage = round((present_days / total_days) * 100, 1) if total_days else 0.0
        results.append({
            "name": name,
            "present_days": present_days,
            "total_days": total_days,
            "percentage": percentage,
            "eligible": percentage >= threshold,
        })

    results.sort(key=lambda r: r["percentage"], reverse=True)
    return results, total_days


@app.route("/api/attendance/eligibility")
@role_required("management")
def get_eligibility():
    """Exam-eligibility list: every registered student's attendance %, and
    whether they clear the given threshold (?threshold=80, default 80)."""
    threshold = request.args.get("threshold", 80, type=float)
    results, total_days = _compute_eligibility(threshold)
    return jsonify({"threshold": threshold, "total_days": total_days, "students": results})


@app.route("/api/attendance/eligibility/export")
@role_required("management")
def export_eligibility():
    """CSV of the eligibility list — for handing to the exams office."""
    threshold = request.args.get("threshold", 80, type=float)
    results, total_days = _compute_eligibility(threshold)

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Name", "Present Days", "Total Days", "Attendance %", f"Prototype threshold (>= {threshold}%; recorded dates only)"])
    for r in results:
        writer.writerow([r["name"], r["present_days"], r["total_days"], r["percentage"], "Meets prototype threshold" if r["eligible"] else "Below prototype threshold"])
    buf.seek(0)

    mem = io.BytesIO(buf.getvalue().encode("utf-8"))
    filename = f"prototype_attendance_threshold_{int(threshold)}pct_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    return send_file(mem, mimetype="text/csv", as_attachment=True, download_name=filename)


@app.route("/api/attendance/weekday-pattern")
@role_required("management")
def get_weekday_pattern():
    """Average number of students present, broken down by day of the week —
    surfaces patterns like 'Mondays consistently run low', which the raw
    14-day trend line doesn't show on its own."""
    with sqlite3.connect(DB_FILE) as conn:
        rows = conn.execute("SELECT date, COUNT(DISTINCT name) FROM attendance GROUP BY date").fetchall()

    from collections import defaultdict
    by_weekday = defaultdict(list)
    for date_str, present_count in rows:
        weekday_index = datetime.strptime(date_str, "%Y-%m-%d").weekday()  # 0=Monday
        by_weekday[weekday_index].append(present_count)

    day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    result = []
    for i, label in enumerate(day_names):
        values = by_weekday.get(i, [])
        avg = round(sum(values) / len(values), 1) if values else 0.0
        result.append({"day": label, "average_present": avg, "sessions_recorded": len(values)})

    return jsonify(result)


@app.route("/api/attendance/export")
@role_required("management")
def export_attendance():
    """CSV export of attendance records — the 'Export Reports' box in Layer 7.
    Optional ?start=YYYY-MM-DD&end=YYYY-MM-DD narrows the export to a date
    range; omitted, it exports the full history (unchanged default behavior)."""
    start = request.args.get("start")
    end = request.args.get("end")

    query = "SELECT name, date, time FROM attendance"
    params = []
    if start and end:
        query += " WHERE date BETWEEN ? AND ?"
        params = [start, end]
    elif start:
        query += " WHERE date >= ?"
        params = [start]
    elif end:
        query += " WHERE date <= ?"
        params = [end]
    query += " ORDER BY date DESC, time DESC"

    with sqlite3.connect(DB_FILE) as conn:
        rows = conn.execute(query, params).fetchall()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Name", "Date", "Time"])
    writer.writerows(rows)
    buf.seek(0)

    mem = io.BytesIO(buf.getvalue().encode("utf-8"))
    filename = f"attendance_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    return send_file(mem, mimetype="text/csv", as_attachment=True, download_name=filename)

# BEGIN ATTEND ANALYTICS EXTENSION
from dashboard_analytics import register_dashboard
register_dashboard(app, db_path=DB_FILE, dataset_dir=DATASET_DIR)
# END ATTEND ANALYTICS EXTENSION

from students import register_students
register_students(app, db_path=DB_FILE, dataset_dir=DATASET_DIR)

if __name__ == "__main__":
    try:
        print(f"Attendance build: {UI_VERSION} | folder: {BASE_DIR}")
        print(f"Recognition: pretrained {engine.model_name} via DeepFace; comparison classifiers are not used by this app.")
        app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)
    finally:
        camera.stop()
