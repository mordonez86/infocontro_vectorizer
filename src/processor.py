# src/processor.py
import os
import uuid
from typing import Dict, Any
from google.cloud import storage
from google.api_core import exceptions
from qdrant_client.http.models import PointStruct

from .ai_services import AIService
from .vector_store import VectorStore
from .file_readers import FileReaderFactory

class DocumentProcessor:
    """
    Orquesta el proceso completo de digitalización y vectorización de un documento.
    """
    def __init__(self, ai_service: AIService, vector_store: VectorStore, image_dpi: int):
        self.ai_service = ai_service
        self.vector_store = vector_store
        self.image_dpi = image_dpi
        self.reader_factory = FileReaderFactory()
        self.storage_client = storage.Client()

    def _download_blob(self, bucket_name: str, blob_name: str) -> bytes:
        """Descarga un archivo de Google Cloud Storage como bytes."""
        try:
            bucket = self.storage_client.bucket(bucket_name)
            blob = bucket.blob(blob_name)
            print(f"Descargando archivo 'gs://{bucket_name}/{blob_name}'...")
            return blob.download_as_bytes()
        except exceptions.NotFound:
            print(f"ERROR: El archivo 'gs://{bucket_name}/{blob_name}' no fue encontrado.")
            raise
        except exceptions.Forbidden as e:
            print(f"ERROR DE PERMISOS: Asegúrate de tener los permisos necesarios. Error: {e}")
            raise

    def process_gcs_file(self, gcs_uri: str, extra_payload: Dict[str, Any], collection_name: str):
        """
        Procesa un único archivo de GCS, lo vectoriza y lo guarda en la colección especificada.
        
        Args:
            gcs_uri (str): La URI completa del archivo en GCS (ej: gs://mi-bucket/doc.pdf).
            extra_payload (dict): Metadatos adicionales para incluir en el payload de Qdrant.
            collection_name (str): El nombre de la colección de Qdrant donde se guardarán los vectores.
        """
        if not gcs_uri.startswith("gs://"):
            raise ValueError("La URI debe empezar con 'gs://'")
            
        bucket_name, blob_name = gcs_uri[5:].split("/", 1)
        print(f"\n--- Iniciando procesamiento para: {gcs_uri} ---")

        # 1. Seleccionar el lector de archivos apropiado según la extensión.
        reader = self.reader_factory.get_reader(blob_name)
        if not reader:
            print(f"Omitiendo: No hay un lector disponible para el tipo de archivo de '{blob_name}'.")
            return

        # 2. Descargar el contenido del archivo.
        file_bytes = self._download_blob(bucket_name, blob_name)
        
        # 3. Leer el archivo y convertir sus páginas a imágenes.
        document_pages = reader.read(file_bytes, self.image_dpi)
        
        points_to_upsert = []
        for page in document_pages:
            try:
                # 4. Enviar cada página al modelo multimodal para extraer texto en Markdown (OCR).
                print(f"  Página {page.page_number}: Procesando con Vertex AI...")
                markdown_content = self.ai_service.get_markdown_from_image(
                    image_bytes=page.image_bytes,
                    file_name=blob_name,
                    page_number=page.page_number
                )
                
                # 5. Vectorizar el contenido extraído.
                print(f"  Página {page.page_number}: Vectorizando contenido...")
                vector = self.ai_service.get_embedding(markdown_content)
                
                # 6. Preparar el payload completo con metadatos.
                full_payload = {
                    "source_file": gcs_uri,
                    "page": page.page_number,
                    "content": markdown_content,
                    **extra_payload
                }

                # 7. Crear el objeto PointStruct para Qdrant.
                point = PointStruct(
                    id=str(uuid.uuid4()),
                    vector=vector,
                    payload=full_payload
                )
                points_to_upsert.append(point)
                print(f"  Página {page.page_number}: Procesamiento local completado.")

            except Exception as e:
                print(f"  ERROR al procesar la página {page.page_number} de '{blob_name}': {e}")
        
        # 8. Subir todos los puntos procesados del documento a la colección del cliente.
        self.vector_store.upsert(collection_name=collection_name, points=points_to_upsert)
        print(f"--- Finalizado el procesamiento para: {gcs_uri} ---")