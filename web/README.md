# Cross Annotator website

The website does the same conversion as the `cross_annotator` command-line tool, inside the web browser. You choose an abundance matrix, the sequence type and the two databases, and you download the converted CSV and the summary. The file never leaves your computer: nothing is uploaded.

## Open it on your computer

Double-click `index.html`. It works straight from the folder, with no server and no internet connection.

The `web` folder must stay together: `index.html`, `style.css`, `core.js`, `app.js` and the `data` folder.

## Put it online (GitHub Pages, free)

The whole project is in one GitHub repository. The workflow `.github/workflows/pages.yml` publishes only this `web` folder.

1. In the repository, open **Settings → Pages**.
2. Under **Build and deployment → Source**, choose **GitHub Actions**. You only do this once.
3. Push to `main`. Each push that changes `web/` publishes the site again. Progress is shown in the repository's **Actions** tab.
4. After about a minute the site is live at `https://<github-user-name>.github.io/<repository-name>/`.

## Files

| File | What it is |
|---|---|
| `index.html` | The page. |
| `style.css` | Colours and layout, including light and dark mode. |
| `core.js` | The conversion logic. It follows `src/cross_annotator/core.py` and `registry.py` step for step, so the website and the command-line tool give the same results. |
| `app.js` | Connects the page to `core.js`: reading the file, the database menus and the downloads. |
| `data/` | The 12 mapping files, stored as JavaScript so the page can load them without a server. |
| `build_data.py` | Rebuilds `data/` from the package's mapping files. |

## After changing a mapping file

The mapping files in `src/cross_annotator/data/` are the originals. After changing one, rebuild the website's copy from the project folder:

```
python web/build_data.py
```

## If you change the conversion rules

Change both `src/cross_annotator/core.py` (the command-line tool) and `web/core.js` (the website), so the two keep giving the same results.
