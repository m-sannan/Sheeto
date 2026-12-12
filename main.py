import os
import sys
import webbrowser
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
PRIMARY_EMAIL = "your.email@gmail.com" 
# ---------------------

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
    creds = None
    # Use a user-specific folder for the token so it doesn't crash in Read-Only App folders
    token_path = os.path.expanduser('~/.quicksheets_token.json')
    credentials_path = find_credentials()

    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(credentials_path, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(token_path, 'w') as token:
            token.write(creds.to_json())
    try:
        return build('drive', 'v3', credentials=creds)
    except Exception as error:
        print(f"Authentication error: {error}")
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
        return url_template.format(id=file_id) + f"?authuser={PRIMARY_EMAIL}"
    except Exception:
        return None

if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(1)
        
    target_file = sys.argv[1]
    drive_service = authenticate_google_drive()
    
    if drive_service:
        file_url = upload_and_convert(drive_service, target_file)
        if file_url:
            webbrowser.open(file_url)