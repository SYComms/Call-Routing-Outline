# Call Routing Outline (SY Communications)

Turns a Grandstream UCM / GCC phone system's routing into a customer-friendly outline and an A4 PDF.

It has two parts:

1. **Collector** (`collector/`): reads the phone system's routing (read-only) and saves one `.json` file.
2. **App** (`app.py`): runs on Streamlit Cloud. You upload that `.json`, tidy the names, and download the PDF.

## 1. Collect the routing: browser collector (recommended)
1. Log into the customer's phone system in **Chrome** and open any page of it.
2. Press **F12** and open the **Console** tab.
3. Paste the contents of `collector/browser_collector.js` (the app shows it with a copy button) and press **Enter**.
   - The first time, Chrome may ask you to type `allow pasting`.
4. Enter the customer name when asked. The file downloads to **Downloads**.

It's read-only and uses the web login you're already signed in with, so it sees everything: ring groups, voicemail groups, days and holidays.

## 2. Alternative: API collector (Python)
`Run collector.bat` / `pbx_collector.py` logs in through the HTTPS API (Integrations → API Configuration, with your office IP on the allowlist). It finds the right port and path by itself. **On some systems (for example the GCC6010) the API isn't allowed to read ring groups, voicemail groups or opening days**, so use the browser collector there.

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
