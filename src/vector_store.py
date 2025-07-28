# src/vector_store.py
from abc import ABC, abstractmethod
from typing import List
import qdrant_client
from qdrant_client.http import models
from qdrant_client.http.models import PointStruct, VectorParams, Distance

class VectorStore(ABC):
    @abstractmethod
    def ensure_collection_exists(self, collection_name: str, vector_dim: int):
        pass

    @abstractmethod
    def upsert(self, collection_name: str, points: List[PointStruct]):
        pass

class QdrantVectorStore(VectorStore):
    def __init__(self, url: str, api_key: str):
        print("Conectando a Qdrant...")
        self.client = qdrant_client.QdrantClient(url=url, api_key=api_key)
        print("Conexión con Qdrant exitosa.")

    def ensure_collection_exists(self, collection_name: str, vector_dim: int):
        """Verifica si la colección existe. Si no, la crea."""
        try:
            self.client.get_collection(collection_name=collection_name)
            print(f"Colección '{collection_name}' ya existe.")
        except Exception:
            print(f"Colección '{collection_name}' no encontrada. Creándola...")
            self.client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(size=vector_dim, distance=Distance.COSINE)
            )
            print(f"Colección '{collection_name}' creada exitosamente.")

    def upsert(self, collection_name: str, points: List[PointStruct]):
        """Sube los puntos a la colección especificada."""
        if not points:
            print("No hay puntos para subir a Qdrant.")
            return
        
        print(f"Subiendo {len(points)} puntos a la colección '{collection_name}'...")
        self.client.upsert(
            collection_name=collection_name,
            points=points,
            wait=True
        )
        print("Puntos subidos exitosamente.")