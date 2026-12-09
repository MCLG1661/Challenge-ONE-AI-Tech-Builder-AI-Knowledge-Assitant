import io
import unittest
from prime_knowledge.ingest import extract_chunks

class IngestTests(unittest.TestCase):
    def test_text_overlap(self):
        words=[str(i) for i in range(500)]
        chunks=extract_chunks("a.txt"," ".join(words).encode())
        self.assertEqual(len(chunks),2)
        self.assertEqual(chunks[1].split()[0],"370")

    def test_docx(self):
        from docx import Document
        doc=Document()
        doc.add_paragraph("Operational decision")
        buf=io.BytesIO()
        doc.save(buf)
        self.assertEqual(extract_chunks("a.docx",buf.getvalue()),["Operational decision"])

    def test_pdf(self):
        from reportlab.pdfgen import canvas
        buf=io.BytesIO()
        c=canvas.Canvas(buf)
        c.drawString(50,700,"Operational decision")
        c.save()
        self.assertIn("[Página 1] Operational decision",extract_chunks("a.pdf",buf.getvalue())[0])

    def test_invalid(self):
        for name,raw in [("a.exe",b"x"),("a.txt",b" "),("a.txt",b"x"*180001)]:
            with self.assertRaises(ValueError):
                extract_chunks(name,raw)
