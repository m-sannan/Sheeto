"""
Automatic tests for Sheeto. They need no Google account and no internet:
Google's libraries are replaced by stand-ins, so they check Sheeto's own logic.

Run from the repo root:

    python -m unittest discover -s tests -v
"""
import ast
import importlib.util
import io
import os
import sys
import types
import unittest
from contextlib import redirect_stdout
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, 'tests', 'samples')

SHEET = 'application/vnd.google-apps.spreadsheet'
DOC = 'application/vnd.google-apps.document'
SLIDES = 'application/vnd.google-apps.presentation'

# What each sample should become, and the start of the link Sheeto opens.
EXPECTED = {
    '.xlsx': (SHEET, 'https://docs.google.com/spreadsheets/d/'),
    '.xlsm': (SHEET, 'https://docs.google.com/spreadsheets/d/'),
    '.xls':  (SHEET, 'https://docs.google.com/spreadsheets/d/'),
    '.ods':  (SHEET, 'https://docs.google.com/spreadsheets/d/'),
    '.csv':  (SHEET, 'https://docs.google.com/spreadsheets/d/'),
    '.tsv':  (SHEET, 'https://docs.google.com/spreadsheets/d/'),
    '.docx': (DOC, 'https://docs.google.com/document/d/'),
    '.doc':  (DOC, 'https://docs.google.com/document/d/'),
    '.odt':  (DOC, 'https://docs.google.com/document/d/'),
    '.rtf':  (DOC, 'https://docs.google.com/document/d/'),
    '.html': (DOC, 'https://docs.google.com/document/d/'),
    '.htm':  (DOC, 'https://docs.google.com/document/d/'),
    '.md':   (DOC, 'https://docs.google.com/document/d/'),
    '.txt':  (DOC, 'https://docs.google.com/document/d/'),
    '.pptx': (SLIDES, 'https://docs.google.com/presentation/d/'),
    '.ppt':  (SLIDES, 'https://docs.google.com/presentation/d/'),
    '.odp':  (SLIDES, 'https://docs.google.com/presentation/d/'),
}


def load_main():
    """ Import main.py with Google's libraries replaced by stand-ins """
    stubs = {
        'google': None, 'google.auth': None, 'google.auth.transport': None,
        'google.auth.exceptions': {'RefreshError': type('RefreshError', (Exception,), {})},
        'google.auth.transport.requests': {'Request': object},
        'google.oauth2': None, 'google.oauth2.credentials': {'Credentials': object},
        'google_auth_oauthlib': None, 'google_auth_oauthlib.flow': {'InstalledAppFlow': object},
        'googleapiclient': None, 'googleapiclient.discovery': {'build': None},
        'googleapiclient.http': {'MediaFileUpload': FakeMedia},
    }
    saved = {name: sys.modules.get(name) for name in stubs}
    try:
        for name, attrs in stubs.items():
            module = types.ModuleType(name)
            for key, value in (attrs or {}).items():
                setattr(module, key, value)
            sys.modules[name] = module
        spec = importlib.util.spec_from_file_location('sheeto_main', os.path.join(ROOT, 'main.py'))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        for name, original in saved.items():
            if original is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = original


class FakeMedia:
    last = None

    def __init__(self, path, mimetype, resumable):
        FakeMedia.last = {'path': path, 'mimetype': mimetype, 'resumable': resumable}


class FakeRequest:
    def __init__(self, value):
        self.value = value

    def execute(self):
        if isinstance(self.value, Exception):
            raise self.value
        return self.value


class FakeDrive:
    """ Stands in for the Drive service and records what Sheeto sends """

    def __init__(self, import_formats=None, about_error=None, create_error=None):
        self.import_formats = import_formats if import_formats is not None else {}
        self.about_error = about_error
        self.create_error = create_error
        self.created = []

    def about(self):
        return self

    def get(self, fields):
        return FakeRequest(self.about_error or {'importFormats': self.import_formats})

    def files(self):
        return self

    def create(self, body, media_body, fields):
        self.created.append(body)
        return FakeRequest(self.create_error or {'id': 'FILE123'})


main = load_main()


class TestSupportedFormats(unittest.TestCase):

    def test_every_expected_format_is_supported(self):
        self.assertEqual(set(main.SUPPORTED_FORMATS), set(EXPECTED))

    def test_every_format_has_a_sample(self):
        for extension in main.SUPPORTED_FORMATS:
            with self.subTest(extension=extension):
                self.assertTrue(os.path.exists(os.path.join(SAMPLES, 'sample' + extension)))

    def test_extensions_are_lowercase(self):
        for extension in main.SUPPORTED_FORMATS:
            self.assertEqual(extension, extension.lower())

    def test_extension_case_is_ignored(self):
        self.assertEqual(main.get_format('REPORT.CSV'), main.get_format('report.csv'))

    def test_unknown_extension_is_unsupported(self):
        self.assertIsNone(main.get_format('scan.pdf'))
        self.assertIsNone(main.get_format('no_extension'))


class TestUpload(unittest.TestCase):

    def test_each_sample_becomes_the_right_google_file(self):
        for extension, (google_type, link_start) in EXPECTED.items():
            with self.subTest(extension=extension):
                drive = FakeDrive()
                path = os.path.join(SAMPLES, 'sample' + extension)
                url = main.upload_and_convert(drive, path)
                self.assertIsNotNone(url)
                self.assertTrue(url.startswith(link_start + 'FILE123/edit'), url)
                self.assertEqual(drive.created[0]['mimeType'], google_type)
                self.assertEqual(drive.created[0]['name'], 'sample' + extension)
                self.assertEqual(FakeMedia.last['mimetype'], main.SUPPORTED_FORMATS[extension][0])
                self.assertTrue(FakeMedia.last['resumable'])

    def test_missing_file_uploads_nothing(self):
        drive = FakeDrive()
        self.assertIsNone(main.upload_and_convert(drive, os.path.join(SAMPLES, 'missing.csv')))
        self.assertEqual(drive.created, [])

    def test_unsupported_file_uploads_nothing(self):
        drive = FakeDrive()
        path = os.path.join(ROOT, 'LICENSE')
        self.assertIsNone(main.upload_and_convert(drive, path))
        self.assertEqual(drive.created, [])

    def test_skips_file_when_drive_says_it_cannot_convert(self):
        drive = FakeDrive(import_formats={'text/markdown': [SHEET]})
        self.assertIsNone(main.upload_and_convert(drive, os.path.join(SAMPLES, 'sample.md')))
        self.assertEqual(drive.created, [])

    def test_uploads_when_drive_confirms_it_can_convert(self):
        drive = FakeDrive(import_formats={'text/markdown': [DOC]})
        self.assertIsNotNone(main.upload_and_convert(drive, os.path.join(SAMPLES, 'sample.md')))

    def test_still_uploads_when_drive_format_check_fails(self):
        drive = FakeDrive(about_error=RuntimeError('network down'))
        self.assertIsNotNone(main.upload_and_convert(drive, os.path.join(SAMPLES, 'sample.docx')))

    def test_returns_none_when_upload_fails(self):
        drive = FakeDrive(create_error=RuntimeError('quota'))
        self.assertIsNone(main.upload_and_convert(drive, os.path.join(SAMPLES, 'sample.csv')))


class TestLinks(unittest.TestCase):
    URL = 'https://docs.google.com/spreadsheets/d/{id}/edit'

    def test_placeholder_email_is_not_added_to_links(self):
        with mock.patch.object(main, 'PRIMARY_EMAIL', 'your.email@gmail.com'):
            self.assertEqual(main.build_url(self.URL, 'ABC'), 'https://docs.google.com/spreadsheets/d/ABC/edit')

    def test_empty_email_is_not_added_to_links(self):
        for empty in ('', '  ', None):
            with self.subTest(value=empty), mock.patch.object(main, 'PRIMARY_EMAIL', empty):
                self.assertNotIn('authuser', main.build_url(self.URL, 'ABC'))

    def test_real_email_is_added_to_links(self):
        with mock.patch.object(main, 'PRIMARY_EMAIL', 'me@example.com'):
            self.assertEqual(main.build_url(self.URL, 'ABC'),
                             'https://docs.google.com/spreadsheets/d/ABC/edit?authuser=me@example.com')

    def test_uploaded_file_link_has_no_placeholder_email(self):
        url = main.upload_and_convert(FakeDrive(), os.path.join(SAMPLES, 'sample.csv'))
        self.assertNotIn('your.email@gmail.com', url)
        self.assertNotIn('authuser', url)
        self.assertEqual(main.PRIMARY_EMAIL, '')


class TestSessionRecovery(unittest.TestCase):
    def setUp(self):
        import tempfile
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = os.path.join(directory.name, 'session.json')
        with open(self.path, 'w') as f:
            f.write('old')
        def replace(name, value):
            patch = mock.patch.object(main, name, value)
            self.addCleanup(patch.stop)
            return patch.start()
        replace('TOKEN_PATH', self.path)
        self.old = replace('Credentials', mock.Mock()).from_authorized_user_file.return_value
        self.old.valid = False
        self.old.refresh.side_effect = main.RefreshError('expired', {'error': 'invalid_grant'})
        self.login = replace('InstalledAppFlow', mock.Mock()).from_client_secrets_file.return_value.run_local_server
        self.login.return_value.to_json.return_value = 'new'
        self.login.return_value.valid = True
        replace('build', mock.Mock())
        self.dialog = replace('show_dialog', mock.Mock())

    def test_invalid_grant_reconnects_on_startup(self):
        self.assertEqual(main.main([]), 0)
        self.login.assert_called_once()
        with open(self.path) as f:
            self.assertEqual(f.read(), 'new')

    def test_cancelled_reconnect_keeps_existing_session(self):
        self.login.side_effect = TimeoutError()
        self.assertEqual(main.main(['sample.csv']), 1)
        self.dialog.assert_called_once()
        with open(self.path) as f:
            self.assertEqual(f.read(), 'old')

    def test_temporary_error_does_not_prompt(self):
        self.old.refresh.side_effect = main.RefreshError('temporarily_unavailable')
        self.assertEqual(main.main([]), 1)
        self.login.assert_not_called()

    def test_valid_session_does_not_prompt(self):
        self.old.valid = True
        self.assertEqual(main.main([]), 0)
        self.login.assert_not_called()
        self.old.refresh.assert_not_called()


class TestCheckFlag(unittest.TestCase):

    def test_customer_check_requires_bundled_client_even_when_signed_in(self):
        with mock.patch.object(main, 'get_resource_path', return_value='missing-client.json'), \
             mock.patch.object(main, 'token_exists', return_value=True), \
             mock.patch('sys.stderr', new_callable=io.StringIO):
            self.assertEqual(main.main(['--check-client']), 1)

    def test_customer_check_rejects_user_credentials(self):
        with mock.patch('builtins.open', mock.mock_open(read_data='{"refresh_token":"test"}')), \
             mock.patch('sys.stderr', new_callable=io.StringIO):
            self.assertEqual(main.main(['--check-client']), 1)

    def test_check_prints_ok_and_succeeds(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main.main(['--check'])
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue().strip(), 'Sheeto OK')

    def test_check_does_not_open_a_dialog_or_sign_in(self):
        with mock.patch.object(main, 'show_dialog') as dialog, \
             mock.patch.object(main, 'authenticate_google_drive') as sign_in, \
             redirect_stdout(io.StringIO()):
            main.main(['--check'])
        dialog.assert_not_called()
        sign_in.assert_not_called()

    def test_check_fails_when_a_library_is_missing(self):
        with mock.patch.dict(sys.modules, {'cryptography.exceptions': None}), \
             mock.patch('sys.stderr', new_callable=io.StringIO) as err:
            self.assertEqual(main.main(['--check']), 1)
        self.assertIn('Sheeto check failed', err.getvalue())

    def test_check_works_when_run_as_a_script(self):
        import subprocess
        result = subprocess.run([sys.executable, os.path.join(ROOT, 'main.py'), '--check'],
                                capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Sheeto OK', result.stdout)


class TestOnboarding(unittest.TestCase):
    """ Opening Sheeto without a file (double-click) should explain what to do, not just close """

    def run_without_file(self, token, credentials, sign_in_clicked=False, signed_in=True):
        with mock.patch.object(main, 'token_exists', return_value=token), \
             mock.patch.object(main, 'credentials_found', return_value=credentials), \
             mock.patch.object(main, 'show_dialog', return_value=sign_in_clicked) as dialog, \
             mock.patch.object(main, 'authenticate_google_drive',
                               return_value=object() if signed_in else None) as sign_in:
            code = main.main([])
        return code, dialog, sign_in

    def test_no_file_shows_a_dialog_and_exits_cleanly(self):
        code, dialog, _ = self.run_without_file(token=True, credentials=True)
        self.assertEqual(code, 0)
        self.assertEqual(dialog.call_count, 1)
        self.assertIn('How to use Sheeto', dialog.call_args[0][0])

    def test_missing_credentials_says_where_to_put_them(self):
        code, dialog, sign_in = self.run_without_file(token=False, credentials=False)
        message = dialog.call_args[0][0]
        self.assertEqual(code, 0)
        self.assertIn('credentials.json', message)
        self.assertIn('.quicksheets', message)
        self.assertIn('How to use Sheeto', message)
        sign_in.assert_not_called()

    def test_first_run_offers_google_sign_in(self):
        _, dialog, sign_in = self.run_without_file(token=False, credentials=True, sign_in_clicked=False)
        self.assertEqual(dialog.call_args.kwargs.get('action'), 'Sign in to Google')
        self.assertIn('How to use Sheeto', dialog.call_args[0][0])
        sign_in.assert_not_called()

    def test_clicking_sign_in_connects_to_google(self):
        _, dialog, sign_in = self.run_without_file(token=False, credentials=True, sign_in_clicked=True)
        sign_in.assert_called_once()
        self.assertEqual(dialog.call_count, 2)
        self.assertIn('connected', dialog.call_args[0][0])

    def test_failed_sign_in_is_explained(self):
        _, dialog, _ = self.run_without_file(token=False, credentials=True, sign_in_clicked=True, signed_in=False)
        self.assertIn("didn't finish", dialog.call_args[0][0])

    def test_instructions_match_the_platform(self):
        with mock.patch.object(sys, 'platform', 'darwin'):
            self.assertIn('Get Info > Open with > Sheeto > Change All', main.how_to_use())
        with mock.patch.object(sys, 'platform', 'win32'):
            self.assertIn('Choose another app > Sheeto > Always', main.how_to_use())

    def test_file_given_without_any_setup_explains_instead_of_crashing(self):
        with mock.patch.object(main, 'token_exists', return_value=False), \
             mock.patch.object(main, 'credentials_found', return_value=False), \
             mock.patch.object(main, 'show_dialog') as dialog, \
             mock.patch.object(main, 'authenticate_google_drive') as sign_in:
            self.assertEqual(main.main([os.path.join(SAMPLES, 'sample.csv')]), 1)
        self.assertIn('credentials.json', dialog.call_args[0][0])
        sign_in.assert_not_called()

    def test_file_is_uploaded_and_opened_when_set_up(self):
        with mock.patch.object(main, 'token_exists', return_value=True), \
             mock.patch.object(main, 'authenticate_google_drive', return_value=FakeDrive()), \
             mock.patch.object(main.webbrowser, 'open') as browser:
            self.assertEqual(main.main([os.path.join(SAMPLES, 'sample.csv')]), 0)
        self.assertTrue(browser.call_args[0][0].startswith('https://docs.google.com/spreadsheets/d/FILE123/edit'))

    def test_old_mac_launch_flag_is_ignored(self):
        code, dialog, _ = self.run_without_file(token=True, credentials=True)
        with mock.patch.object(main, 'token_exists', return_value=True), \
             mock.patch.object(main, 'authenticate_google_drive', return_value=object()), \
             mock.patch.object(main, 'show_dialog') as shown:
            self.assertEqual(main.main(['-psn_0_12345']), 0)
        shown.assert_called_once()


class TestDialogs(unittest.TestCase):

    def test_mac_dialog_uses_osascript_and_reports_the_button(self):
        result = types.SimpleNamespace(returncode=0, stdout='button returned:Sign in to Google, gave up:false\n')
        with mock.patch.object(sys, 'platform', 'darwin'), \
             mock.patch('subprocess.run', return_value=result) as run:
            self.assertTrue(main.show_dialog('Hello', action='Sign in to Google'))
        command = run.call_args[0][0]
        self.assertEqual(command[0], 'osascript')
        self.assertEqual(command[-2:], ['Hello', 'Sheeto'])

    def test_mac_dialog_close_button_is_not_the_action(self):
        result = types.SimpleNamespace(returncode=0, stdout='button returned:Close\n')
        with mock.patch.object(sys, 'platform', 'darwin'), mock.patch('subprocess.run', return_value=result):
            self.assertFalse(main.show_dialog('Hello', action='Sign in to Google'))

    def test_mac_dialog_cancelled_with_escape_is_not_the_action(self):
        result = types.SimpleNamespace(returncode=1, stdout='')
        with mock.patch.object(sys, 'platform', 'darwin'), mock.patch('subprocess.run', return_value=result):
            self.assertFalse(main.show_dialog('Hello', action='Sign in to Google'))

    def test_windows_dialog_uses_a_native_message_box(self):
        import ctypes
        box = mock.Mock(return_value=6)  # IDYES
        windll = types.SimpleNamespace(user32=types.SimpleNamespace(MessageBoxW=box))
        with mock.patch.object(sys, 'platform', 'win32'), mock.patch.object(ctypes, 'windll', windll, create=True):
            self.assertTrue(main.show_dialog('Hello', action='Sign in to Google'))
            self.assertFalse(main.show_dialog('Hello'))
        self.assertEqual(box.call_args[0][1:3], ('Hello', 'Sheeto'))


def read_spec(name):
    """ Return the parsed build file and its DOCUMENT_TYPES list """
    with open(os.path.join(ROOT, name), encoding='utf-8') as f:
        source = f.read()
    tree = ast.parse(source)
    document_types = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', None) == 'DOCUMENT_TYPES':
            document_types = ast.literal_eval(node.value)
    return source, document_types


class TestWindowsBuild(unittest.TestCase):
    def test_single_executable_includes_dependencies_and_client_data(self):
        source, _ = read_spec('Sheeto-windows.spec')
        self.assertNotIn('COLLECT(', source)
        self.assertIn('datas=CREDENTIALS', source)
        exe = source.split('exe = EXE(')[1]
        self.assertIn('a.binaries', exe)
        self.assertIn('a.datas', exe)
        self.assertNotIn('exclude_binaries=True', exe)


class TestMacBuildFiles(unittest.TestCase):
    SPECS = ['Sheeto-macos.spec']

    # Mac type identifiers that must be listed for Open With
    REQUIRED_TYPES = {
        'org.openxmlformats.spreadsheetml.sheet', 'com.microsoft.excel.xls',
        'org.oasis-open.opendocument.spreadsheet', 'public.comma-separated-values-text',
        'org.openxmlformats.wordprocessingml.document', 'com.microsoft.word.doc',
        'org.oasis-open.opendocument.text', 'public.plain-text',
        'org.openxmlformats.presentationml.presentation', 'com.microsoft.powerpoint.ppt',
        'org.oasis-open.opendocument.presentation',
    }

    def test_opened_file_is_passed_to_the_app(self):
        for spec in self.SPECS:
            with self.subTest(spec=spec):
                source, _ = read_spec(spec)
                self.assertIn('argv_emulation=True', source)
                self.assertIn("info_plist={'CFBundleDocumentTypes': DOCUMENT_TYPES}", source)

    def test_file_types_are_registered(self):
        for spec in self.SPECS:
            with self.subTest(spec=spec):
                _, document_types = read_spec(spec)
                self.assertIsNotNone(document_types)
                listed = {t for group in document_types for t in group['LSItemContentTypes']}
                self.assertTrue(self.REQUIRED_TYPES <= listed, self.REQUIRED_TYPES - listed)
                for group in document_types:
                    self.assertEqual(group['LSHandlerRank'], 'Alternate')


if __name__ == '__main__':
    unittest.main(verbosity=2)
