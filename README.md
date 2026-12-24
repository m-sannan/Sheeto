# Sheeto

Double-click an Excel or CSV file to open it in Google Sheets. Sheeto uploads the file to Google Drive, creates a new spreadsheet and opens it in your browser. Changes in the sheet don’t sync back to the original file.

[Download Sheeto for Mac or Windows](https://6014760986164.gumroad.com/l/sheeto) · [Why I built it](https://msannan.vercel.app/work/sheeto)

## Open your first spreadsheet

1. Install the download for your platform. Right-click a spreadsheet, choose **Open With** and select Sheeto.
2. Sign in to the Google account where you want to create the sheet. Conversion needs an internet connection.
3. Check the new sheet in your browser. If you’d like to double-click next time, make Sheeto the default for that file type. On Mac, use **Get Info → Open with → Change All**. On Windows, use **Open with → Choose another app → Always**.

## Google sign-in and the unverified-app warning

Google may show **“Google hasn’t verified this app”** during sign-in. Review the app’s identity, where you downloaded it and the requested permission before deciding whether to continue. Cancel if anything is unexpected. If access is blocked on a managed account, ask your Workspace administrator.

Sheeto requests [Google’s per-file Drive permission](https://developers.google.com/workspace/drive/api/guides/api-specific-auth) (`drive.file`). This covers files it creates and those you explicitly share with the app. Opening a file sends it to Google for conversion. You can revoke access in your Google account’s third-party connections settings.

## Run from source

This branch adds document and presentation conversion. Published packages may support fewer file types.

- **Sheets** — `.xlsx`, `.xlsm`, `.xls`, `.ods`, `.csv`, `.tsv`
- **Docs** — `.docx`, `.doc`, `.odt`, `.rtf`, `.html`, `.htm`, `.md`, `.txt`
- **Slides** — `.pptx`, `.ppt`, `.odp`

On macOS you can also drag a file onto the app icon.

1. Enable the Google Drive API in your Google Cloud project and configure a desktop OAuth client. If the project is in Testing, add your Google account as a test user.
2. Save the downloaded client file as `credentials.json` in the project root. Optionally set `PRIMARY_EMAIL` in your local `main.py` to the account you’ll use in your browser.
3. Run from the repository root. The first login saves credentials in `~/.quicksheets_token.json`. Keep both credential files private.

```bash
git clone https://github.com/m-sannan/Sheeto.git
cd Sheeto
python -m pip install -r requirements.txt
# After configuring the OAuth client and PRIMARY_EMAIL
python main.py "/path/to/example.xlsx"
```

## Testing

**Automatic tests** (no Google account needed, about a second):
```bash
python -m unittest discover -s tests -v
```
These also run on GitHub for Mac, Windows and Linux on every push (see the Actions tab).

**Live check** (uploads each sample in `tests/samples/` to your Drive, checks the result, then deletes it):
```bash
python tests/live_check.py
python tests/live_check.py --only docx   # one format
python tests/live_check.py --keep        # keep the files in Drive to look at
```
It needs `credentials.json` like `main.py`, and prints PASS or FAIL for each format.

## Build the app

Install PyInstaller in the same environment. Run `pyinstaller Sheeto-windows.spec` on Windows or `pyinstaller Sheeto-macos.spec` on Mac.

### Customer builds

Place Sheeto's Google OAuth Desktop app configuration in the ignored `credentials.json`
before building locally. The app distributes this client configuration. Never include
a user token, service account key or web client.

Windows produces one file, `dist/Sheeto.exe`. Run it with `--check-client` to verify
embedded sign-in configuration. On Mac use `dist/Sheeto.app/Contents/MacOS/Sheeto --check-client`.
This does not sign anyone in.

Set the GitHub Actions secret `SHEETO_DESKTOP_CLIENT_JSON` to the desktop client JSON
and manually run Build on a trusted revision for customer artifacts. On `feat/more-formats`, include
`[customer build]` in the tip commit message to request a customer build on push.
Other pushes and pull requests produce development builds. Test sign-in and conversion with a fresh account
before distributing. If Google OAuth is in Testing, add each tester as a test user.

## Author & Support
**Sannan**

If you have any questions, want to suggest improvements, or just want to connect, feel free to reach out to me on LinkedIn!
👉 [Connect with me on LinkedIn](https://www.linkedin.com/in/mohammedsannan/)
