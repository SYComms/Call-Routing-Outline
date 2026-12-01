# Call Routing Outline (SY Communications)

Turns a Grandstream UCM / GCC phone system's routing into a customer-friendly outline and an A4 PDF.

It has two parts:

1. **Collector** (`collector/`): runs on the office PC, whose IP is on the phone system's API allowlist. It **only reads** settings and saves one `.json` file.
2. **App** (`app.py`): runs on Streamlit Cloud. You upload that `.json`, tidy the names, and download the PDF.

## 1. Turn on the API (once per customer system)
In the phone system's web page: **Integrations → API Configuration → HTTPS API Settings**
- Tick **Enable**
- Set a username and password (use a separate API user for this)
- Add your **office static IP** to the allowlist
- Save and Apply Changes
- The API uses port **8089** by default

> After several wrong passwords the system blocks your IP for a while, so type the password carefully.

## 2. Run the collector (office PC)
- You need Python 3 installed (python.org, with "Add to PATH" ticked when installing)
- Double-click **`Run collector.bat`**
- Enter the system address (for example `185.195.118.58`), the customer name, the API username and the password
- The file is saved in `collector/exports/`

## 3. Use the app
Upload the `.json` file, then:
- Pick the brand (SY Comms, SY Plus or SW Telecoms). This sets the support contacts shown on the outline
- In **Friendly names**, rename anything the customer sees (for example `Chester_OOH` → "Chester out-of-hours voicemail"). Use **Save these names** to keep them for next time
- **Things to check** is for you only and is never put on the PDF
- Click **Download PDF**

## Deploying to Streamlit Cloud
- Push this folder to a GitHub repo, then create a new app with `app.py` as the main file
- `packages.txt` installs the system libraries the PDF maker (WeasyPrint) needs
- Optional: add `APP_PASSWORD = "..."` in the app's Secrets to put a password on it
