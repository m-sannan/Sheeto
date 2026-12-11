# Sheeto

Sheeto (formerly Local-to-Sheets) is a Python utility to authenticate and sync files to Google Drive.

## 🚀 Download Ready-to-Use Software
Don't want to deal with the hassle of installing Python, managing dependencies, and setting up environments? 
You can download the pre-packaged executable software for Mac and Windows directly from Gumroad:
👉 **[Download Sheeto on Gumroad](https://6014760986164.gumroad.com/l/sheeto)**

## Features
- Google Drive OAuth2 authentication flow.
- Ensures the application only has access to the files it creates (`drive.file` scope).
- Converts spreadsheets (`.xlsx`, `.xlsm`, `.xls`, `.ods`, `.csv`, `.tsv`) to Google Sheets.
- Converts documents (`.docx`, `.doc`, `.odt`, `.rtf`, `.html`, `.md`, `.txt`) to Google Docs.
- Converts presentations (`.pptx`, `.ppt`, `.odp`) to Google Slides.
- On macOS, open a file with the app (Open With, or drag it onto the app icon).

## Getting Started

1. Clone the repository:
   ```bash
   git clone https://github.com/m-sannan/Sheeto.git
   cd Sheeto
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Setup Google Credentials:
   - Go to Google Cloud Console.
   - Create a project and enable the **Google Drive API**.
   - Create OAuth 2.0 Client IDs and download the JSON file.
   - Save it as `credentials.json` in the root of the project.

4. Run the application:
   ```bash
   python main.py
   ```
   The first time you run this, a browser window will open asking you to authenticate. After authenticating, a `token.json` file will be created automatically.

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

## Building Executables
You can use PyInstaller to build the app for Windows or Mac:
```bash
pyinstaller --onefile main.py
```
*(You may use the included `.spec` files depending on your needs).*

## Author & Support
**Mohammed Sannan**

If you have any questions, want to suggest improvements, or just want to connect, feel free to reach out to me on LinkedIn!
👉 [Connect with me on LinkedIn](https://www.linkedin.com/in/mohammedsannan/)
