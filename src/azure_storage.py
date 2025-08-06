# src/azure_storage.py
import logging
from typing import Optional
from azure.storage.blob import BlobServiceClient, BlobClient
from azure.core.exceptions import ResourceNotFoundError
import requests
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

class AzureBlobStorageService:
    """Servicio para manejar archivos en Azure Blob Storage."""
    
    def __init__(self, connection_string: str):
        """
        Inicializa el servicio con la connection string de Azure.
        
        Args:
            connection_string: Connection string de Azure Storage Account
        """
        self.blob_service_client = BlobServiceClient.from_connection_string(connection_string)
        logger.info("Azure Blob Storage client inicializado correctamente")
    
    def download_blob_as_bytes(self, blob_url: str) -> bytes:
        """
        Descarga un blob desde Azure usando su URL completa.
        
        Args:
            blob_url: URL completa del blob (ej: https://account.blob.core.windows.net/container/file.pdf)
            
        Returns:
            bytes: Contenido del archivo como bytes
            
        Raises:
            ValueError: Si la URL no es válida
            ResourceNotFoundError: Si el blob no existe
            Exception: Para otros errores de Azure
        """
        try:
            # Parsear la URL para extraer container y blob name
            container_name, blob_name = self._parse_blob_url(blob_url)
            
            logger.info(f"Descargando blob: {container_name}/{blob_name}")
            
            # Obtener cliente del blob específico
            blob_client = self.blob_service_client.get_blob_client(
                container=container_name, 
                blob=blob_name
            )
            
            # Verificar que existe
            if not blob_client.exists():
                raise ResourceNotFoundError(f"El blob no existe: {blob_url}")
            
            # Descargar contenido
            blob_data = blob_client.download_blob()
            file_bytes = blob_data.readall()
            
            logger.info(f"Blob descargado exitosamente: {len(file_bytes)} bytes")
            return file_bytes
            
        except ResourceNotFoundError:
            logger.error(f"Blob no encontrado: {blob_url}")
            raise
        except Exception as e:
            logger.error(f"Error descargando blob {blob_url}: {str(e)}")
            raise
    
    def _parse_blob_url(self, blob_url: str) -> tuple[str, str]:
        """
        Parsea una URL de Azure Blob para extraer container y blob name.
        
        Formatos soportados:
        - https://account.blob.core.windows.net/container/path/to/file.pdf
        - https://account.blob.core.windows.net/container/file.pdf
        
        Args:
            blob_url: URL completa del blob
            
        Returns:
            tuple: (container_name, blob_name)
            
        Raises:
            ValueError: Si la URL no tiene el formato esperado
        """
        try:
            parsed_url = urlparse(blob_url)
            
            # Verificar que es una URL de Azure Blob Storage
            if not parsed_url.hostname or 'blob.core.windows.net' not in parsed_url.hostname:
                raise ValueError(f"URL no es de Azure Blob Storage: {blob_url}")
            
            # El path debe empezar con /container/blob_name
            path_parts = parsed_url.path.strip('/').split('/', 1)
            
            if len(path_parts) < 2:
                raise ValueError(f"URL debe incluir container y blob name: {blob_url}")
            
            container_name = path_parts[0]
            blob_name = path_parts[1]
            
            logger.debug(f"URL parseada: container='{container_name}', blob='{blob_name}'")
            return container_name, blob_name
            
        except Exception as e:
            raise ValueError(f"Error parseando URL de blob: {blob_url}. Error: {str(e)}")
    
    def blob_exists(self, blob_url: str) -> bool:
        """
        Verifica si un blob existe en Azure Storage.
        
        Args:
            blob_url: URL completa del blob
            
        Returns:
            bool: True si existe, False si no
        """
        try:
            container_name, blob_name = self._parse_blob_url(blob_url)
            blob_client = self.blob_service_client.get_blob_client(
                container=container_name, 
                blob=blob_name
            )
            return blob_client.exists()
        except Exception as e:
            logger.error(f"Error verificando existencia del blob {blob_url}: {str(e)}")
            return False
    
    def upload_bytes_to_blob(self, file_bytes: bytes, container_name: str, blob_name: str, overwrite: bool = True) -> str:
        """
        Sube bytes a Azure Blob Storage.
        
        Args:
            file_bytes: Contenido del archivo como bytes
            container_name: Nombre del container
            blob_name: Nombre del blob (path dentro del container)
            overwrite: Si sobrescribir el archivo si ya existe
            
        Returns:
            str: URL completa del blob subido
        """
        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=container_name, 
                blob=blob_name
            )
            
            # Subir el archivo
            blob_client.upload_blob(file_bytes, overwrite=overwrite)
            
            # Retornar la URL completa
            blob_url = blob_client.url
            logger.info(f"Archivo subido exitosamente a: {blob_url}")
            return blob_url
            
        except Exception as e:
            logger.error(f"Error subiendo archivo a {container_name}/{blob_name}: {str(e)}")
            raise
