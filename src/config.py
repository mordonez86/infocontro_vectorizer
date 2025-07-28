# src/config.py
import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

@dataclass(frozen=True)
class AppConfig:
    """Clase para gestionar la configuración de la aplicación."""
    # --- Configuración de GCP ---
    GCP_PROJECT_ID: str = os.getenv("GCP_PROJECT_ID", "infotrack-0522")
    GCP_LOCATION: str = os.getenv("GCP_LOCATION", "us-central1")
    GCS_BUCKET_NAME: str = os.getenv("GCS_BUCKET_NAME", "files_achiles")

    # --- Configuración de Vertex AI ---
    GENERATIVE_MODEL_NAME: str = "gemini-1.5-pro"
    EMBEDDING_MODEL_NAME: str = "text-multilingual-embedding-002"
    VECTOR_DIMENSION: int = 768

    # --- Configuración de Qdrant ---
    QDRANT_URL: str = os.getenv("QDRANT_URL")
    QDRANT_API_KEY: str = os.getenv("QDRANT_API_KEY")

    # --- Configuración de Procesamiento ---
    IMAGE_DPI: int = 300

config = AppConfig()