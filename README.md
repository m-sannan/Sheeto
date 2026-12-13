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

The default branch targets Google Sheets and sends the Excel workbook MIME type. For this example, use an actual `.xlsx` workbook. [PR #1](https://github.com/m-sannan/Sheeto/pull/1) adds format detection and Docs and Slides conversion. Its 17 extensions count `.htm` and `.html` separately. Check which version you have before relying on those changes.

1. Enable the Google Drive API in your Google Cloud project and configure a desktop OAuth client. If the project is in Testing, add your Google account as a test user.
2. Save the downloaded client file as `credentials.json` in the project root. Set `PRIMARY_EMAIL` in your local `main.py` to the account you’ll use in your browser.
3. Run from the repository root. The first login saves credentials in `~/.quicksheets_token.json`. Keep both credential files private.

```bash
git clone https://github.com/m-sannan/Sheeto.git
cd Sheeto
python -m pip install -r requirements.txt
# After configuring the OAuth client and PRIMARY_EMAIL
python main.py "/path/to/example.xlsx"
```

## Building Executables
You can use PyInstaller to build the app for Windows or Mac:
```bash
pyinstaller --onefile main.py
```
*(You may use the included `.spec` files depending on your needs).*

## Author & Support
**Sannan**

If you have any questions, want to suggest improvements, or just want to connect, feel free to reach out to me on LinkedIn!
👉 [Connect with me on LinkedIn](https://www.linkedin.com/in/mohammedsannan/)
