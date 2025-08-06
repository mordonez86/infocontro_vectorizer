# main.py
import sys
import json
import logging

from src.config import config
from src.ai_services import AIService
from src.vector_store import QdrantVectorStore
from src.processor import DocumentProcessor

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

def validate_input_data(data: dict) -> bool:
    """Valida la estructura del JSON de entrada."""
    required_fields = ["SupplierId", "Documents"]
    
    for field in required_fields:
        if field not in data:
            raise ValueError(f"Campo requerido faltante: {field}")
    
    if not isinstance(data["Documents"], list):
        raise ValueError("'Documents' debe ser una lista")
    
    for i, doc in enumerate(data["Documents"]):
        if "DocumentName" not in doc:
            raise ValueError(f"Documento {i} debe tener 'DocumentName'")
        
        # Nuevo: Verificar que tenga DocumentUrl O que use el formato legacy
        if "DocumentUrl" not in doc and not doc.get("DocumentName"):
            raise ValueError(f"Documento {i} debe tener 'DocumentUrl' o 'DocumentName' para legacy GCS")
    
    return True

def main():
    """Punto de entrada principal del script de consola."""
    
    try:
        # Inicializar servicios
        logger.info("Inicializando servicios...")

        ai_service = AIService(
            project_id=config.GCP_PROJECT_ID,
            location=config.GCP_LOCATION,
            gen_model_name=config.GENERATIVE_MODEL_NAME,
            embed_model_name=config.EMBEDDING_MODEL_NAME
        )
        
        vector_store = QdrantVectorStore(
            url=config.QDRANT_URL,
            api_key=config.QDRANT_API_KEY
        )

        processor = DocumentProcessor(
            ai_service=ai_service,
            vector_store=vector_store,
            image_dpi=config.IMAGE_DPI,
            azure_connection_string=config.AZURE_STORAGE_CONNECTION_STRING
        )

        # Leer y validar entrada
        logger.info("Leyendo JSON desde stdin...")
        data = json.load(sys.stdin)
        data = data.get("request_recieved", {})
        
        validate_input_data(data)

        supplier_id = data.get("SupplierId")
        collection_name = str(supplier_id)
        logger.info(f"Usando colección de Qdrant: '{collection_name}'")

        # Asegurar que la colección existe
        vector_store.ensure_collection_exists(
            collection_name=collection_name,
            vector_dim=config.VECTOR_DIMENSION
        )

        documents_to_process = data.get("Documents", [])
        logger.info(f"Se encontraron {len(documents_to_process)} documentos para procesar.")

        # Procesar cada documento
        for i, doc in enumerate(documents_to_process):
            try:
                logger.info(f"\n=== Procesando documento {i+1}/{len(documents_to_process)} ===")
                
                # Preparar metadatos extra
                extra_payload = {
                    "supplier_id": supplier_id,
                    "document_id": doc.get("DocumentId"),
                    "question_identifier": doc.get("Identifier")
                }

                # Determinar la URI del archivo
                if "DocumentUrl" in doc:
                    # Nuevo formato: Azure Blob Storage URL
                    file_uri = doc["DocumentUrl"]
                    logger.info(f"Usando Azure Blob URL: {file_uri}")
                else:
                    # Formato legacy: GCS
                    doc_name = doc.get("DocumentName")
                    file_uri = f"gs://{config.GCS_BUCKET_NAME}/{doc_name}"
                    logger.info(f"Usando GCS legacy: {file_uri}")

                # Procesar archivo
                processor.process_file_from_uri(
                    file_uri=file_uri,
                    extra_payload=extra_payload,
                    collection_name=collection_name
                )

                logger.info(f"✅ Documento {i+1} procesado exitosamente")

            except Exception as e:
                logger.error(f"❌ Error procesando documento {i+1}: {str(e)}")
                # Continuar con el siguiente documento en lugar de fallar todo

        logger.info(f"\n🎉 Procesamiento completado. {len(documents_to_process)} documentos procesados.")

    except json.JSONDecodeError:
        logger.error("❌ Error: La entrada no es un JSON válido.")
        sys.exit(1)
    except ValueError as ve:
        logger.error(f"❌ Error en los datos de entrada: {ve}")
        sys.exit(1)
    except Exception as e:
        logger.error(f"❌ Error fatal: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()