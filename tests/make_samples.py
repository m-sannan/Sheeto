"""
Rebuild the sample files in tests/samples/.

You only need this if you want to change the samples. It needs
openpyxl, python-docx and python-pptx, plus LibreOffice (soffice)
for the older and OpenDocument formats.

    python tests/make_samples.py
"""
import os
import shutil
import subprocess

MARKER = 'SHEETO-TEST'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'samples')

# Formats LibreOffice makes from a base sample: (filter, source file)
SOFFICE_CONVERSIONS = [
    ('ods', 'sample.xlsx'),
    ('xls:MS Excel 97', 'sample.xlsx'),
    ('xlsm:Calc MS Excel 2007 VBA XML', 'sample.xlsx'),
    ('odt', 'sample.docx'),
    ('doc:MS Word 97', 'sample.docx'),
    ('rtf', 'sample.docx'),
    ('odp', 'sample.pptx'),
    ('ppt:MS PowerPoint 97', 'sample.pptx'),
]


def write_text_samples():
    def write(name, text):
        with open(os.path.join(OUT, name), 'w', newline='', encoding='utf-8') as f:
            f.write(text)

    write('sample.csv', f'marker,name,amount\n{MARKER},Alpha,10\n{MARKER},"Beta, with comma",20\n')
    write('sample.tsv', f'marker\tname\tamount\n{MARKER}\tAlpha\t10\n{MARKER}\tBeta\t20\n')
    write('sample.txt', f'Sheeto test text\n{MARKER} This line checks plain text conversion.\n')
    write('sample.md', f'# Sheeto test markdown\n\n{MARKER} This line checks **Markdown** conversion.\n\n- one\n- two\n')
    html = ('<!DOCTYPE html><html><head><meta charset="utf-8"><title>Sheeto test</title></head>'
            f'<body><h1>Sheeto test HTML</h1><p>{MARKER} This paragraph checks HTML conversion.</p></body></html>\n')
    write('sample.html', html)
    write('sample.htm', html)


def write_office_samples():
    import openpyxl
    import docx
    import pptx

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(['marker', 'name', 'amount'])
    ws.append([MARKER, 'Alpha', 10])
    ws.append([MARKER, 'Beta', 20])
    wb.save(os.path.join(OUT, 'sample.xlsx'))

    d = docx.Document()
    d.add_heading('Sheeto test document', 1)
    d.add_paragraph(f'{MARKER} This paragraph checks Word conversion.')
    d.save(os.path.join(OUT, 'sample.docx'))

    p = pptx.Presentation()
    slide = p.slides.add_slide(p.slide_layouts[1])
    slide.shapes.title.text = 'Sheeto test deck'
    slide.placeholders[1].text = f'{MARKER} This slide checks PowerPoint conversion.'
    p.save(os.path.join(OUT, 'sample.pptx'))


def convert_with_libreoffice():
    soffice = shutil.which('soffice') or shutil.which('libreoffice')
    if not soffice:
        print('LibreOffice not found: skipped .ods .xls .xlsm .odt .doc .rtf .odp .ppt')
        return
    for convert_filter, source in SOFFICE_CONVERSIONS:
        subprocess.run([soffice, '--headless', '--convert-to', convert_filter,
                        '--outdir', OUT, os.path.join(OUT, source)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    write_text_samples()
    write_office_samples()
    convert_with_libreoffice()
    print(f'Samples written to {OUT}')
