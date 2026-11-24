# Product validation — 24 November 2026

53 unit/integration tests passed: 17 core tests, 13 analytics tests, 11 cloud-portal tests, 11 student-profile tests and one roster-metadata sync test. A Flask smoke check and 33 scoped application checks also passed on disposable synthetic data. The camera, recognition, liveness and cloud transports are simulated where identified by the harness.

Six JavaScript DOM interaction checks passed with simulated API responses: current-gallery defaults and clickable cards; search and scope filters; profile facts and date/export consistency; empty periods; safe text rendering; and disabling stale exports after network failure. Directory and profile layouts were also inspected using a static HTML renderer. These checks do not establish live browser or mobile rendering.

Student checks cover manager-only access, role restrictions, actual details and history, date validation, private photos, path containment, historical names, exact profile links, CSV exports, unknown profiles, cloud metadata and read-only browsing. Firestore sync sends photo counts and names, not gallery image bytes.

The update/restore installer was exercised on a temporary working-project copy: it preserved the database and existing research file, added each registration hook once, removed research-pilot routes, and restored the affected files exactly. Camera, face-engine and liveness module bytes match the supplied source. All retained original application function bodies match the working liveness-speed revision. See CAMERA_PRESERVATION.json.

Python compilation, JavaScript syntax and the publishable-source scan were checked. This clean product source includes no research experiments, research results, personal database, registration photos, private Firebase keys or fitted weights.

Still requiring checks on the user's laptop/account: the final live browser/mobile layout, real camera and recognition/liveness operation, actual Firestore permissions and event delivery, and any deployment. No cloud deployment or database migration was performed during package preparation.
