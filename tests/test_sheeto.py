"""
Automatic tests for Sheeto. They need no Google account and no internet:
Google's libraries are replaced by stand-ins, so they check Sheeto's own logic.

Run from the repo root:

    python -m unittest discover -s tests -v
"""
import ast
import importlib.util
import os
import sys
import types
import unittest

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


class TestMacBuildFiles(unittest.TestCase):
    SPECS = ['Sheeto-windows.spec', 'Sheeto-macos.spec']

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
