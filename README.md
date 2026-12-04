# 🤝 SBDC Co-Counseling Finder

A Streamlit app for the South-West Texas Border SBDC network. Advisors upload
the results file from the **Advisor Competency Self-Assessment** app, choose
their SBDC, and the app keeps **only their strengths** (topics at level 2–4).
Anyone in the network can then search by client need and find an advisor to
co-counsel with.

## What's in the app

| Tab | What it does |
|---|---|
| 🔎 Find a co-counselor | Filter by client need, tier, keyword, topic, center and level. View results by topic or by advisor. Email one advisor, or all advisors for a topic. |
| ⬆️ Share my strengths | Upload your CSV (or Excel report), add your name, email and SBDC, preview what will be shared, then share. Re-uploading with the same email replaces your old entry. |
| 🗺️ Network coverage | Topic × center grid showing where the network is strong, plus the topics nobody covers yet. |
| 🏢 Centers | Contact card for each center, with how many advisors have shared. |
| ℹ️ How it works | Level meanings, privacy, tips. |

### Levels

A topic's level is the average of its rated skills (at least 3 of 5 must be rated):

| Average | Level |
|---|---|
| 3.5 – 4.0 | 4 · Can teach |
| 3.0 – 3.4 | 3 · Uses regularly |
| 2.0 – 2.9 | 2 · Some experience |
| below 2.0 | **not saved or shared** |

## Files

| File | Folder | Purpose |
|---|---|---|
| `app.py` | main folder | The app screens |
| `strengths.py` | main folder | Reads the uploaded file and works out each topic's level |
| `storage.py` | main folder | Saves to the Google Sheet |
| `requirements.txt` | main folder | Packages Streamlit installs |
| `.gitignore` | main folder | Keeps private files out of GitHub |
| `secrets_TEMPLATE.toml` | main folder | Template for the Streamlit Secrets (no real keys in it) |
| `.streamlit/config.toml` | `.streamlit` | Colors / theme |
| `data/competencies.yaml` | `data` | The 45 topics (same file as the self-assessment app) |
| `data/centers.yaml` | `data` | The 10 centers in the dropdown: edit names, phones, emails here |
| `data/need_areas.yaml` | `data` | The "What does your client need?" list: edit which topics belong to each need |

---

## Setup, step by step

### Step 1: Create the new GitHub repo
1. Go to <https://github.com/new>.
2. Repository name: `SBDC-Co-Counseling-Finder`. Choose **Public** (Streamlit's free plan needs public, or connect a private repo).
3. Click **Create repository**, then click **uploading an existing file**.
4. Unzip the package on your computer. Open the `sbdc-cocounseling-finder` folder and drag in **`app.py`, `strengths.py`, `storage.py`, `requirements.txt`, `README.md`, `secrets_TEMPLATE.toml`** and the **`data` folder** (drag the whole folder so the 3 files land inside `data/`). Click **Commit changes**.
5. Check: the repo's main page should show a `data` folder. Open it and you should see `centers.yaml`, `competencies.yaml` and `need_areas.yaml`.
6. Hidden files don't drag-upload from a Mac, so create them by hand:
   - **Add file → Create new file**, type the name `.streamlit/config.toml`, paste the contents of that file, and click **Commit changes**.
   - **Add file → Create new file**, type the name `.gitignore`, paste its contents, and click **Commit changes**.

### Step 2: Create the Google Sheet (where strengths are saved)
1. Go to <https://sheets.new>. Name it **SBDC Co-Counseling Strengths**.
2. Copy the URL from the address bar. You'll need it in Step 4.

### Step 3: Create a Google "robot account" that can write to the sheet
The app needs its own Google login (called a *service account*).
1. Go to <https://console.cloud.google.com>. At the top, click the project picker, then **New project**. Name it `sbdc-cocounseling` and click **Create**, then select it.
2. In the search bar, type **Google Sheets API**, open it, and click **Enable**. Do the same for **Google Drive API**.
3. In the menu, go to **IAM & Admin → Service Accounts**, then **+ Create service account**. Name it `cocounseling-app`, then click **Create and continue**, then **Done**. No roles are needed.
4. Click the new service account, open the **Keys** tab, choose **Add key → Create new key → JSON**, and click **Create**. A `.json` file downloads. **Keep it private and never upload it to GitHub.**
5. Open the `.json` file with TextEdit or Notepad and copy the `client_email` (it ends in `iam.gserviceaccount.com`).
6. Back in your Google Sheet, click **Share**, paste that email, set it to **Editor**, untick "Notify", and click **Share**.

> If Google says your organization doesn't allow service-account keys (common with university accounts), do Steps 2–3 with a personal Gmail account instead.

### Step 4: Deploy on Streamlit
1. Go to <https://share.streamlit.io> and click **Create app**, then **Deploy a public app from GitHub**.
2. Repository: `your-username/SBDC-Co-Counseling-Finder`. Branch: `main`. Main file path: `app.py`.
3. Click **Advanced settings**. In **Secrets**, paste everything from `secrets_TEMPLATE.toml`, then fill it in:
   - `spreadsheet_url`: the sheet URL from Step 2.
   - each `PASTE`: the matching value from the `.json` file. For `private_key`, copy the whole long value, including `-----BEGIN…` and `…END PRIVATE KEY-----\n`.
4. Click **Save**, then **Deploy**.
5. Check: the orange **"Test mode"** box on the *Share my strengths* tab should be **gone**. If it's still there, the Secrets aren't being read.

### Optional: password
In Streamlit, go to **Manage app → ⋮ → Settings → Secrets** and add a line `app_password = "your-password"`. Everyone must enter it to open the app. Delete the line to turn the password off.

---

## Everyday admin

- **Remove an advisor:** open the Google Sheet and delete their rows (filter by email). The app updates within about a minute.
- **Add or rename a center:** edit `data/centers.yaml` in GitHub (open the file, click the ✏️ pencil, then **Commit**).
- **Change what a "client need" includes:** edit `data/need_areas.yaml` the same way. Topic names must match exactly. The app shows a warning if one doesn't.
- **If the topics change** in the self-assessment app, copy its new `data/competencies.yaml` here too.
- If a change doesn't show up: **Manage app** (bottom right) → **⋮** → **Reboot app**.

## Run locally (optional)
```bash
pip install -r requirements.txt
streamlit run app.py
```
Without Secrets the app runs in **test mode** and saves to `data/submissions.csv`.
