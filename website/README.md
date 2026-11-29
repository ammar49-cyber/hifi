# hifi website

The official site for **hifi — an alternative of git**.
Static HTML/CSS, zero build tools, zero dependencies. What you write is what ships.

## Structure

```
website/
├── index.html        # landing page
├── css/hifi.css      # the one stylesheet
├── docs/             # rendered docs pages (grow with the project)
└── assets/           # icons, og-images, release notes
```

## Local preview

```bash
python3 -m http.server -d website 8000
# open http://localhost:8000
```

## Deploy

The site lives in `website/`, which the "Deploy from a branch" picker
does not offer (it only allows `/` root or `/docs`). So hifi uses
**workflow-based deployment**:

1. The workflow at `.github/workflows/pages.yml` uploads `website/`
   and deploys it on every push to `main` that touches the site.
2. In **Settings → Pages → Build and deployment → Source**, pick
   **GitHub Actions** (not "Deploy from a branch").

Site URL once live: `https://ammar49-cyber.github.io/hifi/`

See `docs/deploy-pages.md` for the full write-up.
