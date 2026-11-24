# Two-folder handover verification

The archive opens directly into 01_Software_Project and 02_Research_and_Models. No wrapper directory or extra top-level files are required.

691 original research image/result files were compared byte-for-byte with the supplied source and match. No evaluation was rerun to invent new metrics. A saved-detector inventory-only invocation completed successfully from the relocated folder, without loading models or measuring performance; its temporary inventory output is not included.

A temporary Git repository was initialised and staged from the two-folder root. Nested ignore rules excluded private assets; 122 source/configuration files were selected before these final documentation edits. The bundle checker passed and then correctly rejected a deliberately force-staged participant image. All packaged Python files parsed successfully.

Existing product validation is in VALIDATION.md. Browser, camera and real Firebase delivery remain on-device/account checks. Optional GitHub Actions must be copied to the repository-root .github as documented in GITHUB_START_HERE.md. No repository push or Firebase deployment occurred during packaging.
