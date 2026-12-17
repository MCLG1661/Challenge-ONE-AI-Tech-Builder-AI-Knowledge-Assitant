"""Extract local pilot documents; not a sandbox for hostile files."""
import io
import zipfile
from pathlib import PurePath

def extract_chunks(name, raw):
    if not raw or len(raw)>180000:
        raise ValueError("File size outside pilot limits")
    suffix=PurePath(name).suffix.lower()
    if suffix in (".txt",".md"):
        sections=[raw.decode("utf-8-sig")]
    elif suffix==".pdf":
        from pypdf import PdfReader
        reader=PdfReader(io.BytesIO(raw))
        if reader.is_encrypted or len(reader.pages)>100:
            raise ValueError("Encrypted or oversized PDF")
        sections=[f"[Página {i}] {t}" for i,p in enumerate(reader.pages,1)
                  if (t:=p.extract_text() or "").strip()]
    elif suffix==".docx":
        from docx import Document
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            if sum(i.file_size for i in archive.infolist())>5000000 or len(archive.infolist())>500:
                raise ValueError("Expanded DOCX exceeds limits")
        sections=[p.text for p in Document(io.BytesIO(raw)).paragraphs]
    else:
        raise ValueError("Unsupported format")
    if sum(map(len,sections))>500000:
        raise ValueError("Extracted text exceeds limits")
    chunks=[]
    for section in sections:
        words=section.split()
        for i in range(0,len(words),370):
            chunks.append(" ".join(words[i:i+450]))
            if i+450>=len(words):
                break
    if not chunks:
        raise ValueError("No extractable text")
    return chunks
