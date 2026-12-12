"""
Live check: uploads every sample in tests/samples/ to your Google Drive with Sheeto,
then confirms each one became the right Google file and still holds its test text.
The test files are deleted afterwards unless you pass --keep.

It needs credentials.json in the repo root, like main.py, and signs in the same way.

    python tests/live_check.py              # all 17 samples
    python tests/live_check.py --only docx  # one format
    python tests/live_check.py --keep       # leave the files in Drive to look at
"""
import argparse
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)  # main.py looks for credentials.json in the current folder

import main  # noqa: E402

SAMPLES = os.path.join(ROOT, 'tests', 'samples')
MARKER = 'SHEETO-TEST'

# How to read each kind of Google file back as text
EXPORT_AS = {
    'application/vnd.google-apps.spreadsheet': 'text/csv',
    'application/vnd.google-apps.document': 'text/plain',
    'application/vnd.google-apps.presentation': 'text/plain',
}


def check_sample(service, extension, keep):
    path = os.path.join(SAMPLES, 'sample' + extension)
    upload_mimetype, target = main.SUPPORTED_FORMATS[extension]
    expected_type = main.GOOGLE_TARGETS[target][0]

    url = main.upload_and_convert(service, path)
    if not url:
        return False, 'upload failed or skipped', None

    file_id = re.search(r'/d/([^/]+)/', url).group(1)
    try:
        info = service.files().get(fileId=file_id, fields='mimeType').execute()
        if info['mimeType'] != expected_type:
            return False, f"became {info['mimeType']}", url
        text = service.files().export(fileId=file_id, mimeType=EXPORT_AS[expected_type]).execute()
        if isinstance(text, bytes):
            text = text.decode('utf-8', errors='replace')
        if MARKER not in text:
            return False, 'test text missing after conversion', url
        return True, target, url
    finally:
        if not keep:
            try:
                service.files().delete(fileId=file_id).execute()
            except Exception as error:
                print(f'  could not delete test file {file_id}: {error}')


def main_cli():
    parser = argparse.ArgumentParser(description='Upload every sample to Drive and check the result.')
    parser.add_argument('--only', help='check one format, e.g. docx')
    parser.add_argument('--keep', action='store_true', help='keep the test files in Drive')
    args = parser.parse_args()

    extensions = sorted(main.SUPPORTED_FORMATS)
    if args.only:
        extension = '.' + args.only.lower().lstrip('.')
        if extension not in main.SUPPORTED_FORMATS:
            sys.exit(f'Unknown format: {args.only}')
        extensions = [extension]

    service = main.authenticate_google_drive()
    if not service:
        sys.exit('Could not sign in to Google Drive.')

    results = []
    for extension in extensions:
        try:
            passed, detail, url = check_sample(service, extension, args.keep)
        except Exception as error:
            passed, detail, url = False, f'error: {error}', None
        results.append((extension, passed, detail, url))
        line = f"{'PASS' if passed else 'FAIL'}  {extension:6} {detail}"
        if args.keep and url:
            line += f'  {url}'
        print(line, flush=True)

    failed = [r for r in results if not r[1]]
    print(f'\n{len(results) - len(failed)} of {len(results)} passed')
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main_cli()
