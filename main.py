import os
import sys
import webbrowser
from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = ['https://www.googleapis.com/auth/drive.file']

# Google file types Sheeto can create, with the link that opens each one.
GOOGLE_TARGETS = {
    'sheet':  ('application/vnd.google-apps.spreadsheet',
               'https://docs.google.com/spreadsheets/d/{id}/edit'),
    'doc':    ('application/vnd.google-apps.document',
               'https://docs.google.com/document/d/{id}/edit'),
    'slides': ('application/vnd.google-apps.presentation',
               'https://docs.google.com/presentation/d/{id}/edit'),
}

# File types Google Drive converts on upload.
# Keys are lowercase file extensions, values are (upload MIME type, Google target).
SUPPORTED_FORMATS = {
    # Google Sheets
    '.xlsx': ('application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'sheet'),
    '.xlsm': ('application/vnd.ms-excel.sheet.macroenabled.12', 'sheet'),
    '.xls':  ('application/vnd.ms-excel', 'sheet'),
    '.ods':  ('application/vnd.oasis.opendocument.spreadsheet', 'sheet'),
    '.csv':  ('text/csv', 'sheet'),
    '.tsv':  ('text/tab-separated-values', 'sheet'),
    # Google Docs
    '.docx': ('application/vnd.openxmlformats-officedocument.wordprocessingml.document', 'doc'),
    '.doc':  ('application/msword', 'doc'),
    '.odt':  ('application/vnd.oasis.opendocument.text', 'doc'),
    '.rtf':  ('application/rtf', 'doc'),
    '.html': ('text/html', 'doc'),
    '.htm':  ('text/html', 'doc'),
    '.md':   ('text/markdown', 'doc'),
    '.txt':  ('text/plain', 'doc'),
    # Google Slides
    '.pptx': ('application/vnd.openxmlformats-officedocument.presentationml.presentation', 'slides'),
    '.ppt':  ('application/vnd.ms-powerpoint', 'slides'),
    '.odp':  ('application/vnd.oasis.opendocument.presentation', 'slides'),
}

# --- CONFIGURATION ---
# Optional: set this to open links in a specific Google account (adds ?authuser=...).
# Leave it empty to use whichever Google account your browser is signed in to.
PRIMARY_EMAIL = ""
PLACEHOLDER_EMAIL = "your.email@gmail.com"
# ---------------------

TOKEN_PATH = os.path.expanduser('~/.quicksheets_token.json')

def get_resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

def find_credentials():
    """ Find credentials.json: bundled inside the app, next to the app, or in ~/.quicksheets/ """
    candidates = [get_resource_path('credentials.json')]
    if getattr(sys, 'frozen', False):
        app_dir = os.path.dirname(sys.executable)
        candidates.append(os.path.join(app_dir, 'credentials.json'))
        # macOS .app: the executable is in Contents/MacOS, resources are in Contents/Resources
        candidates.append(os.path.join(app_dir, '..', 'Resources', 'credentials.json'))
        # also next to the .app itself
        candidates.append(os.path.join(app_dir, '..', '..', '..', 'credentials.json'))
    candidates.append(os.path.join(os.path.expanduser('~'), '.quicksheets', 'credentials.json'))
    for path in candidates:
        if os.path.exists(path):
            return os.path.abspath(path)
    return candidates[0]

def authenticate_google_drive():
    try:
        creds = None
        if token_exists():
            try:
                creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
            except ValueError:
                pass  # Malformed session. Keep it until sign-in succeeds.
        if creds and creds.valid:
            return build('drive', 'v3', credentials=creds)
        if creds and creds.refresh_token:
            try:
                creds.refresh(Request())
            except RefreshError as error:
                # Network failures and client configuration errors cannot be fixed by signing in.
                if not any(isinstance(arg, dict) and arg.get('error') == 'invalid_grant'
                           for arg in error.args) and not str(error).startswith('invalid_grant'):
                    raise
                creds = None
        else:
            creds = None
        if not creds:
            flow = InstalledAppFlow.from_client_secrets_file(find_credentials(), SCOPES)
            creds = flow.run_local_server(port=0, timeout_seconds=300, prompt='consent')
        if not creds or not creds.valid:
            return None
        service = build('drive', 'v3', credentials=creds)
        import tempfile
        with tempfile.TemporaryDirectory(dir=os.path.dirname(TOKEN_PATH)) as staging:
            temporary = os.path.join(staging, 'session.json')
            with open(temporary, 'w', encoding='utf-8') as token:
                token.write(creds.to_json())
            os.replace(temporary, TOKEN_PATH)
        return service
    except Exception as error:
        print(f'Google sign-in failed ({type(error).__name__})', file=sys.stderr)
        return None

def get_format(file_path):
    """ Return (upload MIME type, Google target) for a supported file, or None """
    extension = os.path.splitext(file_path)[1].lower()
    return SUPPORTED_FORMATS.get(extension)

def drive_can_convert(service, upload_mimetype, google_mimetype):
    """ Ask Drive whether it converts this file type. If Drive doesn't say no, try the upload. """
    try:
        import_formats = service.about().get(fields='importFormats').execute().get('importFormats', {})
    except Exception:
        return True
    if upload_mimetype not in import_formats:
        return True
    return google_mimetype in import_formats[upload_mimetype]

def build_url(url_template, file_id):
    """ Link to the new Google file. Adds ?authuser= only when a real email is configured. """
    url = url_template.format(id=file_id)
    email = (PRIMARY_EMAIL or '').strip()
    if email and email != PLACEHOLDER_EMAIL:
        url += f"?authuser={email}"
    return url

def upload_and_convert(service, file_path):
    if not os.path.exists(file_path):
        return None

    file_format = get_format(file_path)
    if file_format is None:
        print(f"Unsupported file type: {file_path}")
        return None
    upload_mimetype, target = file_format
    google_mimetype, url_template = GOOGLE_TARGETS[target]

    if not drive_can_convert(service, upload_mimetype, google_mimetype):
        print(f"Google Drive can't convert this file type: {file_path}")
        return None

    filename = os.path.basename(file_path)
    file_metadata = {
        'name': filename,
        'mimeType': google_mimetype
    }
    media = MediaFileUpload(
        file_path,
        mimetype=upload_mimetype,
        resumable=True
    )

    try:
        file = service.files().create(body=file_metadata, media_body=media, fields='id').execute()
        file_id = file.get('id')
        return build_url(url_template, file_id)
    except Exception:
        return None

APP_TITLE = 'Sheeto'

HOW_TO_USE = {
    'darwin': ("How to use Sheeto:\n"
               "Right-click any .csv, .xlsx, .docx or .pptx file, then choose Get Info > Open with > Sheeto > Change All...\n"
               "Or just drag a file onto Sheeto.app."),
    'win32': ("How to use Sheeto:\n"
              "Right-click any supported file, then choose Open with > Choose another app > Sheeto > Always."),
}
HOW_TO_USE_OTHER = "How to use Sheeto:\nRun: python main.py <file>  (for example a .csv, .xlsx, .docx or .pptx)."

def how_to_use():
    return HOW_TO_USE.get(sys.platform, HOW_TO_USE_OTHER)

def credentials_found():
    return os.path.exists(find_credentials())

def token_exists():
    return os.path.exists(TOKEN_PATH)

def show_dialog(message, action=None, title=APP_TITLE):
    """ Show a native message box. With `action`, there is a second button with that label.
        Returns True when the user picked the action button. Uses no extra libraries. """
    if sys.platform == 'darwin':
        import subprocess
        buttons = '{"Close", "%s"}' % action if action else '{"OK"}'
        default = '"%s"' % action if action else '"OK"'
        script = ['on run argv',
                  'display dialog (item 1 of argv) with title (item 2 of argv) buttons %s default button %s' % (buttons, default),
                  'end run']
        command = ['osascript']
        for line in script:
            command += ['-e', line]
        result = subprocess.run(command + [message, title], capture_output=True, text=True)
        return bool(action) and result.returncode == 0 and ('button returned:' + action) in result.stdout
    if sys.platform == 'win32':
        import ctypes
        MB_OK, MB_YESNO, MB_ICONINFORMATION, IDYES = 0x0, 0x4, 0x40, 6
        flags = (MB_YESNO if action else MB_OK) | MB_ICONINFORMATION
        return ctypes.windll.user32.MessageBoxW(0, message, title, flags) == IDYES and bool(action)
    print(message)
    return False

def missing_credentials_message():
    return ("Sheeto can't find credentials.json yet.\n"
            "Put your credentials.json file next to Sheeto, or in this folder:\n"
            + os.path.join(os.path.expanduser('~'), '.quicksheets') + "\n"
            "Then open Sheeto again.")

def run_onboarding():
    """ What happens when Sheeto is opened without a file (for example by double-clicking it) """
    if token_exists():
        if not authenticate_google_drive():
            show_dialog("Google sign-in failed. Check your connection and reopen Sheeto to retry.")
            return 1
        show_dialog("Sheeto is ready and connected to Google.\n\n" + how_to_use())
        return 0
    if not credentials_found():
        show_dialog(missing_credentials_message() + "\n\n" + how_to_use())
        return 0
    wants_sign_in = show_dialog("Welcome to Sheeto!\n\nSign in to Google once so Sheeto can open your files in Google Sheets, Docs and Slides.\n\n"
                                + how_to_use() + "\n\nSign in to Google now?",
                                action='Sign in to Google')
    if wants_sign_in:
        if authenticate_google_drive():
            show_dialog("You're connected to Google.\n\n" + how_to_use())
        else:
            show_dialog("Google sign-in didn't finish. Open Sheeto again to retry.")
    return 0

def run_check(require_client=False):
    """ Start-up self test for the built app (used by CI): loads everything Sheeto needs and exits """
    try:
        if require_client:
            # Check the packaged client itself, ignoring saved sessions and sidecar files.
            import json
            with open(get_resource_path('credentials.json'), encoding='utf-8') as f:
                client = json.load(f)['installed']
            if not client.get('client_id') or not client.get('client_secret'):
                raise ValueError('Incomplete Google desktop client')
            if client.get('token_uri') != 'https://oauth2.googleapis.com/token' or client.get('auth_uri') not in (
                'https://accounts.google.com/o/oauth2/auth', 'https://accounts.google.com/o/oauth2/v2/auth'
            ):
                raise ValueError('Unexpected OAuth endpoints')
            flow = InstalledAppFlow.from_client_config({'installed': client}, SCOPES)
            flow.authorization_url()
        import ssl  # noqa: F401
        import cryptography.exceptions  # noqa: F401
        from cryptography.hazmat.primitives import hashes
        import google.auth.transport.requests  # noqa: F401
        digest = hashes.Hash(hashes.SHA256())
        digest.update(b'sheeto')
        digest.finalize()
        if not SUPPORTED_FORMATS or '.csv' not in SUPPORTED_FORMATS:
            raise RuntimeError('SUPPORTED_FORMATS is empty')
    except Exception as error:
        print(f"Sheeto check failed: {error!r}", file=sys.stderr)
        return 1
    print('Sheeto OK')
    return 0

def main(argv):
    args = [a for a in argv if not a.startswith('-psn')]  # old macOS Finder launch flag
    if '--check-client' in args:
        return run_check(require_client=True)
    if '--check' in args:
        return run_check()
    if not args:
        return run_onboarding()

    target_file = args[0]
    if not token_exists() and not credentials_found():
        show_dialog(missing_credentials_message())
        return 1
    drive_service = authenticate_google_drive()

    if not drive_service:
        show_dialog("Google sign-in failed. Check your connection and open the file again.")
        return 1
    file_url = upload_and_convert(drive_service, target_file)
    if file_url:
        webbrowser.open(file_url)
    return 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
