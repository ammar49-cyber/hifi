# Website deployment instructions

GitHub Pages "Deploy from a branch" only offers two folder options:
`/ (root)` and `/docs`. The hifi website lives in `website/`, and the
repo root contains the Python package, so neither option fits.

The professional fix: workflow-based deployment. This file documents
the one-time settings change; the workflow itself is
`.github/workflows/pages.yml`.

## One-time setup (repo owner, ~30 seconds)

1. Open the repo Settings page.
2. Go to Pages (sidebar).
3. Under "Build and deployment" set **Source** to **GitHub Actions**
   (NOT "Deploy from a branch").
4. Done — pushes to main that touch website/ deploy automatically.

## How it works

- `.github/workflows/pages.yml` triggers on pushes to main that modify
  `website/**` (or the workflow file itself), plus manual dispatch.
- It uploads the `website/` directory as the Pages artifact and deploys.
- No build step is needed: the site is hand-built static HTML/CSS.

## Verify

After merging the workflow and setting Source = GitHub Actions:

- Actions tab shows a green "Deploy hifi website to Pages" run.
- Site is live at https://ammar49-cyber.github.io/hifi/
