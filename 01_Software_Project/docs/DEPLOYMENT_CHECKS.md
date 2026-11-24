# Verify your real deployment

1. Open the Hosting URL. Sign in with the online account you created explicitly.
2. Check that anonymous/disabled accounts cannot access attendance APIs, and that
   security accounts cannot view management analytics or CSV exports.
3. Confirm the Firestore attendance count and a known name/date/time match the log.
4. Apply one student/date/weekday/time selection; verify charts and exported CSV
   follow it. Try an empty period and the previous-period comparison.
5. Open the camera station on your laptop with the same existing camera settings.
   Mark an unrecorded registered person with fresh liveness. Verify exactly one
   local row, then its stable document in Firestore and the hosted log.
6. Disconnect the laptop network, mark another valid trial, restart the station,
   reconnect, and check the queue drains and that document arrives exactly once.
   The hosted site cannot display a station event until its upload succeeds.
7. Register a consenting test student locally; verify the hosted gallery-name list
   updates. Face photos must remain on the station.
8. Confirm cloud camera pages clearly direct you to the station. Check the station
   link from each intended viewer device; a private address needs network reachability.
9. Verify desktop/mobile layouts, theme switching, charts and expired-session login
   through the actual Firebase Hosting URL. Check Cloud Run logs for errors without
   exposing private keys, passwords, camera images or raw credentials in screenshots.

These are required live checks, not claimed results. Automated cloud tests use
fake Firestore data and cannot establish real delivery, IAM or deployment success.
