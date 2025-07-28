# main.py
import sys  # <--- AÑADIDO: para leer desde la entrada estándar
import json
# Se elimina 'argparse'

from src.config import config
from src.ai_services import AIService
from src.vector_store import QdrantVectorStore
from src.processor import DocumentProcessor

def main():
    """Punto de entrada principal del script de consola."""
    
    # --- 1. Autenticación e Inicialización ---
    # La autenticación se maneja automáticamente a través de la variable de entorno
    # GOOGLE_APPLICATION_CREDENTIALS que cargamos desde el archivo .env
    print("Inicializando servicios...")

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
        image_dpi=config.IMAGE_DPI
    )

    # --- 2. Lógica de Lectura y Procesamiento ---
    try:
        # <--- CAMBIO PRINCIPAL: Leer desde stdin en lugar de un archivo -->
        print("Leyendo JSON desde la entrada estándar (stdin)...")
        # json.load puede leer directamente de un stream como sys.stdin
        data = json.load(sys.stdin)
        data=data.get("request_recieved", {})

        supplier_id = data.get("SupplierId")
        if not supplier_id:
            raise ValueError("El campo 'SupplierId' es obligatorio en el JSON de entrada.")

        collection_name = str(supplier_id)
        print(f"Se usará la colección de Qdrant: '{collection_name}'")

        vector_store.ensure_collection_exists(
            collection_name=collection_name,
            vector_dim=config.VECTOR_DIMENSION
        )

        documents_to_process = data.get("Documents", [])
        if not documents_to_process:
            print("Advertencia: No se encontraron documentos en la clave 'Documents' del JSON.")
            return

        print(f"Se encontraron {len(documents_to_process)} documentos para procesar.")

        for doc in documents_to_process:
            doc_name = doc.get("DocumentName")
            if not doc_name:
                print(f"Omitiendo entrada de documento sin 'DocumentName': {doc}")
                continue

            gcs_uri = f"gs://{config.GCS_BUCKET_NAME}/{doc_name}"
            print(f"Procesando documento: {gcs_uri}")
            
            extra_payload = {
                "supplier_id": data.get("SupplierId"),
                "document_id": doc.get("DocumentId"),
                "question_identifier": doc.get("Identifier")
            }

            processor.process_gcs_file(
                gcs_uri=gcs_uri,
                extra_payload=extra_payload,
                collection_name=collection_name
            )

    except json.JSONDecodeError:
        print("Error: La entrada recibida no es un JSON válido.")
    except ValueError as ve:
        print(f"Error en los datos de entrada: {ve}")
    except Exception as e:
        print(f"\nOcurrió un error fatal durante el procesamiento: {e}")

if __name__ == "__main__":
    main()