# Louis Schatzki — personal website

## First publication

1. Create a public repository named `LSchatzki.github.io` under your LSchatzki account, with `main` as the default branch. If it exists already, use that repository.
2. In **Settings → Pages → Build and deployment → Source**, choose **GitHub Actions**. If Pages settings are unavailable on the empty repository, do this after your first commit.
3. Unzip the download. Upload the contents together, preserving folders. Both `papers.csv` and `index.html` belong at the top level. Include the hidden `.github/workflows/pages.yml` file. In Finder, press **Command + Shift + .** to reveal it. GitHub Desktop or Git will also include it when you commit all the files.
4. Commit to `main`. Check **Actions → Publish paper wall** for a successful build and deployment. If you enabled Pages after uploading, choose **Run workflow** on `main`. Check https://lschatzki.github.io/ when the run finishes.

If the workflow is missing after a browser upload, use **Add file → Create new file**, enter `.github/workflows/pages.yml`, paste the YAML from the bottom of this guide and commit it. No personal access token or repository secret is needed for this workflow.

## Add a paper

Open [papers.csv](papers.csv) in GitHub, select the pencil and append a line. Keep the header. For example, this is the format of one existing entry. Do not add it twice.

```csv
2607.02444,learning theory
```

Use one topic per row. Choose `algorithms`, `learning theory` or `miscellaneous`. Spaces after commas and capitalization are fine. Use the numeric arXiv identifier, not a URL. To pin a particular revision, append a version such as `v2` to the ID. Replace the existing row when changing versions.

Commit your edit to `main`. The workflow retrieves titles from arXiv, renders the first page at two sizes and publishes the result. The order of the rows does not matter. Change a topic to move the paper or delete its row to hide it. Keep IDs as plain text to preserve trailing zeros.

The 16 original papers are bundled. New titles and images are stored in the GitHub Actions cache and the deployed site, not written back to the repository. A missing cache is rebuilt automatically. To pick up a revised paper immediately, change its ID to the explicit new version. Opening the source HTML directly shows the original wall. The published wall reflects the CSV.

## Published versions

Keep adding papers to papers.csv as usual. On first download the build checks arXiv for a publisher DOI. When a paper is published later or arXiv has no publisher DOI, add one row to [publications.csv](publications.csv). Use the unversioned ID, the venue name and the HTTPS publication URL. For example, this row is already included.

```csv
2410.12684,STACS 2025,https://doi.org/10.4230/LIPIcs.STACS.2025.11
```

These rows override detected links. To correct a link, edit its row. Leave the venue field empty for a button labeled “Published version”. Do not duplicate IDs. Papers with no publication link retain their arXiv PDF button.

## Add notes

For a local file, open [notes/files](notes/files/) on GitHub, select **Add file → Upload files**, and commit the file to main. That is the only step. For example, a file named `Quantum Learning Theory.pdf` will appear as **Quantum Learning Theory**. Spaces work and underscores become spaces. To update a PDF without changing its URL, replace the file with the same name.

For a document hosted elsewhere, add a row to [notes.csv](notes.csv) with a title and an HTTPS link. Keep the header. Quote any title containing a comma.

```csv
title,url
"Representations, examples and exercises",https://example.org/representations.pdf
```

Both kinds of links appear together in alphabetical order after deployment. Remove a file or a CSV row to remove the link. Only share material intended for public access. Test external sharing permissions in a signed-out browser.

## Edit other text

- Edit [index.html](index.html) for the introduction, interests, contact line and selected research.
- Keep the NOTE LINKS marker in notes/index.html for the automatic list.
- Leave the data markers in [wall/index.html](wall/index.html) intact.

If a build fails, the last successful deployment stays online. In **Actions**, open the failed build and inspect **Build site from papers.csv**. Correct any highlighted line and commit again. If arXiv is temporarily unavailable, retry later with **Run workflow**.

For local builds use Python 3.10 or newer with Pillow 9.1+ and Poppler's pdftoppm installed. Run `python3 scripts/build.py` followed by `python3 -m http.server 8000 --directory _site` and visit http://localhost:8000/. These local steps are optional.

## Workflow backup for manual installation

```yaml
name: Publish paper wall
on:
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read
concurrency:
  group: pages
  cancel-in-progress: false

jobs:
  build:
    runs-on: ubuntu-latest
    timeout-minutes: 25
    steps:
      - uses: actions/checkout@v6
        with:
          persist-credentials: false
      - name: Install PDF renderer
        run: |
          sudo apt-get update -qq
          sudo apt-get install -y poppler-utils python3-pil
      - uses: actions/cache@v4
        with:
          path: .paper-cache
          key: ${{ runner.os }}-wall-v1-${{ hashFiles('papers.csv') }}
          restore-keys: |
            ${{ runner.os }}-wall-v1-
      - name: Build site from papers.csv
        run: /usr/bin/python3 scripts/build.py
      - uses: actions/upload-pages-artifact@v4
        with:
          path: _site
  deploy:
    needs: build
    runs-on: ubuntu-latest
    permissions:
      pages: write
      id-token: write
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - name: Publish to GitHub Pages
        id: deployment
        uses: actions/deploy-pages@v4
```
