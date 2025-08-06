# src/processor.py
import os
import uuid
import logging
from typing import Dict, Any, Optional
from google.cloud import storage
from google.api_core import exceptions
from qdrant_client.http.models import PointStruct

from .ai_services import AIService
from .vector_store import VectorStore
from .file_readers import FileReaderFactory
from .azure_storage import AzureBlobStorageService

logger = logging.getLogger(__name__)

class DocumentProcessor:
    """
    Orquesta el proceso completo de digitalización y vectorización de un documento.
    """
    def __init__(self, ai_service: AIService, vector_store: VectorStore, image_dpi: int, 
                 azure_connection_string: Optional[str] = None):
        self.ai_service = ai_service
        self.vector_store = vector_store
        self.image_dpi = image_dpi
        self.reader_factory = FileReaderFactory()
        
        # GCS Client (mantener compatibilidad)
        self.storage_client = storage.Client()
        
        # Azure Blob Storage Client (nuevo)
        self.azure_storage = None
        if azure_connection_string:
            self.azure_storage = AzureBlobStorageService(azure_connection_string)
            logger.info("Azure Blob Storage configurado")
        else:
            logger.warning("Azure Blob Storage no configurado (connection string no proporcionado)")

    def _download_gcs_blob(self, bucket_name: str, blob_name: str) -> bytes:
        """Descarga un archivo de Google Cloud Storage como bytes."""
        try:
            bucket = self.storage_client.bucket(bucket_name)
            blob = bucket.blob(blob_name)
            logger.info(f"Descargando archivo GCS: gs://{bucket_name}/{blob_name}")
            return blob.download_as_bytes()
        except exceptions.NotFound:
            logger.error(f"Archivo GCS no encontrado: gs://{bucket_name}/{blob_name}")
            raise
        except exceptions.Forbidden as e:
            logger.error(f"Sin permisos para acceder a GCS: {e}")
            raise

    def _download_azure_blob(self, blob_url: str) -> bytes:
        """Descarga un archivo de Azure Blob Storage usando su URL."""
        if not self.azure_storage:
            raise ValueError("Azure Blob Storage no está configurado")
        
        return self.azure_storage.download_blob_as_bytes(blob_url)

    def _detect_storage_type(self, uri_or_url: str) -> str:
        """
        Detecta si la URI es de GCS o Azure Blob Storage.
        
        Returns:
            str: 'gcs', 'azure', o 'unknown'
        """
        uri_lower = uri_or_url.lower()
        
        if uri_lower.startswith('gs://'):
            return 'gcs'
        elif 'blob.core.windows.net' in uri_lower and uri_lower.startswith('https://'):
            return 'azure'
        else:
            return 'unknown'

    def process_file_from_uri(self, file_uri: str, extra_payload: Dict[str, Any], collection_name: str):
        """
        Procesa un archivo desde una URI, detectando automáticamente si es GCS o Azure.
        
        Args:
            file_uri: URI del archivo (gs://bucket/file.pdf o https://account.blob.core.windows.net/container/file.pdf)
            extra_payload: Metadatos adicionales
            collection_name: Nombre de la colección de Qdrant
        """
        logger.info(f"\n--- Iniciando procesamiento para: {file_uri} ---")
        
        # Detectar tipo de storage
        storage_type = self._detect_storage_type(file_uri)
        
        try:
            if storage_type == 'gcs':
                file_bytes, file_name = self._handle_gcs_file(file_uri)
            elif storage_type == 'azure':
                file_bytes, file_name = self._handle_azure_file(file_uri)
            else:
                raise ValueError(f"Tipo de URI no soportado: {file_uri}")
            
            # Procesar el archivo descargado
            self._process_file_content(file_bytes, file_name, file_uri, extra_payload, collection_name)
            
        except Exception as e:
            logger.error(f"Error procesando archivo {file_uri}: {str(e)}")
            raise

    def _handle_gcs_file(self, gcs_uri: str) -> tuple[bytes, str]:
        """Maneja archivos de Google Cloud Storage."""
        bucket_name, blob_name = gcs_uri[5:].split("/", 1)
        file_bytes = self._download_gcs_blob(bucket_name, blob_name)
        return file_bytes, blob_name

    def _handle_azure_file(self, azure_url: str) -> tuple[bytes, str]:
        """Maneja archivos de Azure Blob Storage."""
        file_bytes = self._download_azure_blob(azure_url)
        
        # Extraer nombre del archivo de la URL
        from urllib.parse import urlparse
        parsed_url = urlparse(azure_url)
        file_name = os.path.basename(parsed_url.path)
        
        return file_bytes, file_name

    def _process_file_content(self, file_bytes: bytes, file_name: str, source_uri: str, 
                            extra_payload: Dict[str, Any], collection_name: str):
        """
        Procesa el contenido de un archivo ya descargado.
        """
        # Seleccionar el lector apropiado
        reader = self.reader_factory.get_reader(file_name)
        if not reader:
            logger.warning(f"No hay lector disponible para: {file_name}")
            return

        # Convertir archivo a páginas (imágenes)
        document_pages = reader.read(file_bytes, self.image_dpi)
        
        points_to_upsert = []
        for page in document_pages:
            try:
                # Extraer texto con IA
                logger.info(f"  Página {page.page_number}: Procesando con Storage...")
                markdown_content = self.ai_service.get_markdown_from_image(
                    image_bytes=page.image_bytes,
                    file_name=file_name,
                    page_number=page.page_number
                )
                
                # Vectorizar contenido
                logger.info(f"  Página {page.page_number}: Vectorizando contenido...")
                vector = self.ai_service.get_embedding(markdown_content)
                
                # Preparar payload
                full_payload = {
                    "source_file": source_uri,
                    "file_name": file_name,
                    "page": page.page_number,
                    "content": markdown_content,
                    **extra_payload  # Merge con metadatos adicionales
                }

                # Crear punto para Qdrant
                point = PointStruct(
                    id=str(uuid.uuid4()),
                    vector=vector,
                    payload=full_payload
                )
                points_to_upsert.append(point)
                logger.info(f"  Página {page.page_number}: Procesamiento completado.")

            except Exception as e:
                logger.error(f"Error procesando página {page.page_number} de {file_name}: {str(e)}")
        
        # Subir puntos a Qdrant
        if points_to_upsert:
            self.vector_store.upsert(collection_name=collection_name, points=points_to_upsert)
            logger.info(f"--- Finalizado procesamiento para: {source_uri} ---")
        else:
            logger.warning(f"No se generaron puntos para: {source_uri}")

    # Mantener método anterior para compatibilidad
    def process_gcs_file(self, gcs_uri: str, extra_payload: Dict[str, Any], collection_name: str):
        """Método legacy para compatibilidad con GCS."""
        self.process_file_from_uri(gcs_uri, extra_payload, collection_name)