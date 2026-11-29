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

GitHub Pages from this directory (site root = /website on main):
Settings → Pages → Deploy from a branch → `main` → `/website`.
