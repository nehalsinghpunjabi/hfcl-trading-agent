# Upload To GitHub

## Before Upload

Check that secrets are ignored:

```powershell
git status --short
git check-ignore -v .env
```

`.env`, `logs/`, and `__pycache__/` should not be committed.

## First Commit

```powershell
git add .gitignore .dockerignore .env.example AGENTS.md README.md DEPLOY.md DISCLAIMER.md SECURITY.md LICENSE Dockerfile requirements.txt requirements-angelone.txt *.py *.ps1 .github
git commit -m "Initial HFCL trading monitor setup"
```

## Create GitHub Repo

Create an empty repository on GitHub, then connect it:

```powershell
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/hfcl-trading-agent.git
git push -u origin main
```

Replace `YOUR_USERNAME` with your GitHub username.

## After Upload

Do not upload `.env`.

If using GitHub Actions, the included workflow only runs syntax checks. It does not run the live monitor and does not need secrets.
