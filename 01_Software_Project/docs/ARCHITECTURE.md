# Product architecture

The camera station runs the unchanged Haar/VGG-Face recognition and live liveness
logic on your laptop. SQLite preserves local events and offline retries. Firestore
stores shared online name/date/time records and registered-name/photo-count metadata.
Face images stay on the station and require Management access for profile previews.

The product navigation contains Overview, Mark attendance, Add student, Students,
Attendance log, Analytics dashboard, Attendance threshold and Reports. Students is
a dedicated searchable directory; each profile has attendance/history/CSV and local
registered-photo previews. Historical names are available only in explicit directory
views, rather than a persistent sidebar list. No student IDs or contact fields are
invented: the profile reflects actual stored registration and attendance facts.

The challenge pilot and experiment scripts/results are not part of this clean
product source. They remain in the earlier research package. Applying the product
update does not delete research files already on your laptop. Pilot URLs return 404.

Spark mode keeps the complete working camera app on the laptop with Firestore sync.
The optional future Cloud Run portal reads Firestore and links camera operations to
the station. Cloud deployment needs Blaze billing; Spark does not run Cloud Run.
Online profiles receive name/photo-count metadata and initials, never face images.

All profile and photo APIs require Management. Gallery traversal and symlink checks
prevent reading arbitrary files. Photo responses are private/no-store. A current
gallery entry and a historical attendance-only name remain separate identities.

The camera/model/thresholds are unchanged. New routes are read-only and no attendance
records or registered photos are changed by browsing profiles.
