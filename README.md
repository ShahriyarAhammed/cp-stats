# My CP Stats Dashboard

A simple, static dashboard that shows my competitive programming stats (rating + solved count) from:

- **Codeforces**
- **CodeChef**
- **AtCoder**
- **CSES Problem Set**

The page is a plain static site (`index.html`) that reads from `data/stats.json`. A GitHub Action runs a Python script periodically to fetch fresh stats and commit the updated JSON.

## Setup (first time)

1. **Add your handles** in `config.json`:

   ```json
   {
     "codeforces": "your_codeforces_handle",
     "codechef": "your_codechef_handle",
     "atcoder": "your_atcoder_handle",
     "cses": "your_cses_user_id"
   }
   ```

   > For CSES, use your **numeric user ID** (the number in your profile URL, e.g. `https://cses.fi/user/12345` → `12345`). Also make sure your CSES profile is set to public so the solved count can be read.

2. **Push this project to a GitHub repository** (see commands below).

3. **Enable GitHub Pages** in your repo:
   - Go to **Settings → Pages**
   - Under "Build and deployment", set **Source** to **Deploy from a branch**
   - Select branch **`main`** and folder **`/ (root)`**
   - Save. Your site will be live at `https://<your-username>.github.io/<repo-name>/`

4. **Enable Actions write permission** (so the bot can commit stats):
   - Go to **Settings → Actions → General**
   - Under "Workflow permissions", select **Read and write permissions**
   - Save.

5. **Run the workflow once manually**:
   - Go to the **Actions** tab → **Update CP Stats** → **Run workflow**
   - After it finishes, `data/stats.json` will be updated and your page will show real numbers.

## How it works

- `scripts/fetch_stats.py` reads `config.json`, fetches stats from public APIs/pages, and writes `data/stats.json`.
- `.github/workflows/update-stats.yml` runs the script every 6 hours (and on manual trigger / config changes) and commits the result.
- `index.html` loads `data/stats.json` and renders the dashboard.

## Local preview

You can test locally (no build step needed):

```bash
# 1. Edit config.json with your real handles
# 2. Fetch stats
python3 scripts/fetch_stats.py

# 3. Serve the folder and open in browser
python3 -m http.server 8000
# then open http://localhost:8000
```

## Deploy to GitHub (commands)

If this folder is not a git repo yet, run these (replace with your repo URL):

```bash
git init
git add .
git commit -m "Initial commit: CP stats dashboard"
git branch -M main
git remote add origin https://github.com/<your-username>/<repo-name>.git
git push -u origin main
```

After that, enable Pages and Actions permissions as described above.

## Notes / limitations

- **Codeforces**: uses the official Codeforces API (reliable).
- **AtCoder**: rating comes from AtCoder's history JSON; solved count uses the community API from kenkoooo (widely used, but unofficial).
- **CodeChef**: uses an unofficial public API with a page-scrape fallback; may occasionally break if sources change.
- **CSES**: solved count is scraped from the public profile page. Your CSES profile must be public. CSES has no rating system, so rating is shown as `—`.

## Customizing

- Edit `index.html` to change colors, layout, or add more platforms.
- Edit `scripts/fetch_stats.py` to adjust how stats are fetched.
- Change the schedule in `.github/workflows/update-stats.yml` (the `cron` line).
