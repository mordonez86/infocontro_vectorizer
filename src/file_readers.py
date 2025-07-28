# src/file_readers.py
import fitz  # PyMuPDF
import io
from abc import ABC, abstractmethod
from typing import List, Optional
from dataclasses import dataclass
from docx2pdf import convert
import tempfile
import os

@dataclass(frozen=True)
class DocumentPage:
    """Representa una única página de un documento como imagen."""
    page_number: int
    image_bytes: bytes

class FileReader(ABC):
    """Clase base abstracta para leer diferentes formatos de archivo."""
    @abstractmethod
    def read(self, file_bytes: bytes, dpi: int) -> List[DocumentPage]:
        """
        Lee los bytes de un archivo y lo convierte en una lista de páginas (imágenes).
        """
        pass

class PDFReader(FileReader):
    """Lector para archivos PDF."""
    def read(self, file_bytes: bytes, dpi: int) -> List[DocumentPage]:
        pages = []
        pdf_document = fitz.open(stream=file_bytes, filetype="pdf")
        for page_num in range(len(pdf_document)):
            page = pdf_document.load_page(page_num)
            pix = page.get_pixmap(dpi=dpi)
            img_bytes = pix.tobytes("png")
            pages.append(DocumentPage(page_number=page_num + 1, image_bytes=img_bytes))
        print(f"Archivo PDF procesado. {len(pages)} páginas encontradas.")
        return pages

class ImageReader(FileReader):
    """Lector para archivos de imagen (JPG, PNG)."""
    def read(self, file_bytes: bytes, dpi: int) -> List[DocumentPage]:
        # Un archivo de imagen se trata como un documento de una sola página.
        print("Archivo de imagen procesado. 1 página encontrada.")
        return [DocumentPage(page_number=1, image_bytes=file_bytes)]

class WordReader(FileReader):
    """
    Lector para archivos DOCX. Convierte el DOCX a PDF en memoria y luego lo procesa.
    NOTA: Requiere que LibreOffice esté instalado en el sistema/contenedor.
    """
    def read(self, file_bytes: bytes, dpi: int) -> List[DocumentPage]:
        print("Procesando archivo DOCX. Iniciando conversión a PDF...")
        with tempfile.TemporaryDirectory() as temp_dir:
            docx_path = os.path.join(temp_dir, "input.docx")
            pdf_path = os.path.join(temp_dir, "output.pdf")
            
            with open(docx_path, "wb") as f:
                f.write(file_bytes)
            
            # Realiza la conversión
            convert(docx_path, pdf_path)
            
            if not os.path.exists(pdf_path):
                raise RuntimeError("Falló la conversión de DOCX a PDF. Asegúrate que LibreOffice está instalado.")
            
            with open(pdf_path, "rb") as f:
                pdf_bytes = f.read()

        print("Conversión a PDF exitosa. Procesando el PDF resultante...")
        # Reutilizamos la lógica del PDFReader (Composición)
        pdf_reader = PDFReader()
        return pdf_reader.read(pdf_bytes, dpi)


class FileReaderFactory:
    """Fábrica para obtener el lector de archivos apropiado."""
    def __init__(self):
        self._readers = {
            ".pdf": PDFReader(),
            ".jpg": ImageReader(),
            ".jpeg": ImageReader(),
            ".png": ImageReader(),
            ".docx": WordReader(),
        }

    def get_reader(self, file_name: str) -> Optional[FileReader]:
        """Devuelve una instancia del lector basado en la extensión del archivo."""
        ext = os.path.splitext(file_name)[1].lower()
        return self._readers.get(ext)