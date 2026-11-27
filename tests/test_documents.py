import base64
from pathlib import Path
import pytest
from app.documents import parse_document,make_chunks,DocumentError,clean_text
F=Path(__file__).parent/'fixtures'

def test_markdown_directives_removed():
    text='# Title\nUseful text\n{* ../../docs_src/example.py *}\n/// note\nActual note\n///\n'
    clean=clean_text(text,True)
    assert 'Useful text' in clean and 'Actual note' in clean
    assert '{*' not in clean and '///' not in clean

def test_pdf_page_locations():
    sections=parse_document('guide.pdf',base64.b64decode((F/'guide.pdf.b64').read_text()))
    assert len(sections)==2
    chunks=list(make_chunks(sections))
    assert chunks[0]['location']=='Page 1' and '25 dollars' in chunks[0]['text']
    assert chunks[1]['location']=='Page 2' and 'Monday' in chunks[1]['text']

def test_docx_paragraph_and_table():
    chunks=list(make_chunks(parse_document('guide.docx',base64.b64decode((F/'guide.docx.b64').read_text()))))
    assert any('remotely two days' in c['text'] and c['location'].startswith('Paragraph') for c in chunks)
    assert any('help desk' in c['text'] for c in chunks)

def test_plain_text_extensionless_and_unicode():
    chunks=list(make_chunks(parse_document('notes','Résumé: 20 days.'.encode())))
    assert chunks[0]['text']=='Résumé: 20 days.'
    assert chunks[0]['location']=='Line 1'

@pytest.mark.parametrize('name,data',[('x.pdf',b'bad pdf'),('x.docx',b'bad docx'),('x.exe',b'data'),('x.txt',b''),('x.txt',b'\xff')])
def test_invalid_documents(name,data):
    with pytest.raises(DocumentError):parse_document(name,data)

def test_chunk_offsets():
    sections=parse_document('x.txt',('word '*1000).encode())
    for c in make_chunks(sections):
        assert sections[0].text[c['start']:c['end']]==c['text']

def test_markdown_cleanup_preserves_line_numbers_and_fenced_code():
    text='# Heading\n{* broken *}\n/// note\nContent\n///\n```\n{* literal *}\n```\n'
    cleaned=clean_text(text,True)
    assert cleaned.count('\n')==text.count('\n')
    assert cleaned.splitlines()[3]=='Content'
    assert '{* literal *}' in cleaned
    assert '{* broken *}' not in cleaned

def test_trailing_newline_does_not_add_phantom_line():
    chunk=list(make_chunks(parse_document('x.txt',b'First line.\nSecond line.\n')))[0]
    assert chunk['location']=='Lines 1–2'
