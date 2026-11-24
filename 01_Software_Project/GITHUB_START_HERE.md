# Upload the two-folder project to GitHub

Extract the ZIP. Use the directory containing BOTH 01_Software_Project and 02_Research_and_Models as the Git repository root. Create an empty GitHub repository first. Keep the private key outside this whole directory.

Open PowerShell at that two-folder root:

```powershell
git init
git add .
git status --short
py -3.12 01_Software_Project/tools/check_bundle_git.py
git commit -m "Organise attendance software and separate research"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPOSITORY.git
git push -u origin main
```

The nested .gitignore files apply to their own folders. They exclude local databases, face galleries, model caches/weights, keys, backups and participant research data/results. Never use git add -f for those files. If using an existing repository, copy the folders into a clean branch and review the staged changes instead of replacing its Git history. Ignore rules do not remove files already committed.

Use 01_Software_Project as the application directory for commands and any future build context. Do not build/deploy the two-folder root or research folder. Firebase instructions: FIREBASE_SPARK_START_HERE.md.

The downloadable package is a private working handover containing captured research data. Do not post the ZIP itself in a public repository/release; commit the allowed source files using Git and the included ignore rules.

## Optional GitHub Actions

The package initially has exactly two top-level folders. GitHub reads workflows only from the repository-root .github folder. To enable the supplied checks, from the two-folder root run this before git add/commit:

```powershell
Copy-Item -Recurse 01_Software_Project/.github .github
```

This intentionally adds the hidden GitHub configuration folder after extraction. The supplied workflow runs commands inside 01_Software_Project and checks both folders for staged private artifacts. Skip the copy if you do not want automated GitHub checks.
