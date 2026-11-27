"""Extract text with source locations. PDF extraction is text-only, no OCR."""
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import re
import zipfile
from pypdf import PdfReader
from docx import Document
from docx.text.paragraph import Paragraph
from docx.table import Table

MAX_BYTES = 20 * 1024 * 1024
MAX_PAGES = 250
MAX_CHARS = 2_000_000
ALLOWED = {'.pdf', '.txt', '.text', '.md', '.markdown', '.docx', ''}

class DocumentError(ValueError):
    pass

@dataclass(frozen=True)
class Section:
    text: str
    kind: str
    number: int

def clean_text(text: str, markdown: bool = False) -> str:
    text = text.replace('\r\n','\n').replace('\r','\n').replace('\x00','')
    if markdown:
        # Remove standalone MkDocs directives while preserving original line numbers.
        # Fenced code is left unchanged, because those examples can be literal text.
        result=[]; fence=None
        for line in text.splitlines(keepends=True):
            body=line.rstrip('\n')
            mark=re.match(r'^ {0,3}(`{3,}|~{3,})',body)
            if mark:
                token=mark.group(1)
                if fence is None:fence=(token[0],len(token))
                elif token[0]==fence[0] and len(token)>=fence[1]:fence=None
                result.append(line);continue
            directive=(re.fullmatch(r'\s*\{\*[^\n]*\*\}\s*',body) or
                       re.fullmatch(r'\s*///\s*(?:note|tip|warning|info|danger|details)?[^\n]*',body))
            if fence is None and directive:
                result.append('\n' if line.endswith('\n') else '')
            else:result.append(line)
        text=''.join(result)
    return text

def parse_document(name: str, data: bytes):
    ext = Path(name).suffix.lower()
    if ext not in ALLOWED:
        raise DocumentError('Supported formats: PDF, TXT, MD and DOCX. Save plain text as .txt.')
    if not data: raise DocumentError('The file is empty.')
    if len(data) > MAX_BYTES: raise DocumentError('The file exceeds the 20 MB limit.')
    sections = []
    try:
        if ext in ('.txt','.text','.md','.markdown',''):
            try: text=data.decode('utf-8-sig')
            except UnicodeDecodeError as e: raise DocumentError('Text files must use UTF-8 encoding.') from e
            sections=[Section(clean_text(text, ext in ('.md','.markdown')),'line',1)]
        elif ext == '.pdf':
            reader=PdfReader(BytesIO(data), strict=False)
            if reader.is_encrypted: raise DocumentError('Password-protected PDFs are not supported. Unlock a copy first.')
            if len(reader.pages)>MAX_PAGES: raise DocumentError('PDF exceeds 250 pages.')
            for i,p in enumerate(reader.pages,1):
                text=clean_text(p.extract_text() or '')
                if text.strip(): sections.append(Section(text,'page',i))
        else:
            with zipfile.ZipFile(BytesIO(data)) as archive:
                if sum(x.file_size for x in archive.infolist()) > 80*1024*1024:
                    raise DocumentError('DOCX uncompressed size exceeds 80 MB.')
            doc=Document(BytesIO(data)); number=0
            for block in doc.iter_inner_content():
                if isinstance(block,Paragraph):
                    number+=1
                    if block.text.strip(): sections.append(Section(clean_text(block.text),'paragraph',number))
                elif isinstance(block,Table):
                    for row in block.rows:
                        number+=1
                        line=' | '.join(cell.text.replace('\n',' / ') for cell in row.cells)
                        if line.strip(' |'):sections.append(Section(clean_text(line),'paragraph',number))
    except DocumentError: raise
    except Exception as e: raise DocumentError('Could not read this file. Check that it is valid and not encrypted.') from e
    if sum(len(s.text) for s in sections)>MAX_CHARS: raise DocumentError('Extracted text exceeds 2 million characters; split the document.')
    if not any(s.text.strip() for s in sections):
        raise DocumentError('No readable text found. Scanned PDFs need OCR before upload.')
    return sections

def make_chunks(sections, size=1200, overlap=160):
    """Character offsets refer to the normalized extracted section, not file bytes."""
    for section in sections:
        text=section.text
        start=0
        while start<len(text):
            end=min(start+size,len(text))
            if end<len(text):
                boundary=max(text.rfind('\n',start+size//2,end),text.rfind('. ',start+size//2,end))
                if boundary > start: end=boundary+1
            fragment=text[start:end]
            if fragment.strip():
                if section.kind=='line':
                    first=text.count('\n',0,start)+1; last=text.count('\n',0,end-(1 if end>start and text[end-1]=='\n' else 0))+1
                    label=f'Lines {first}–{last}' if first!=last else f'Line {first}'
                elif section.kind=='page': label=f'Page {section.number}'
                else: label=f'Paragraph {section.number}'
                yield {'text':fragment,'location':label,'section':section.number,'start':start,'end':end}
            if end>=len(text):break
            start=max(start+1,end-overlap)
