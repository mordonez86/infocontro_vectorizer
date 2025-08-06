#!/usr/bin/env python3
"""
Script para subir un PDF específico a Azure Blob Storage.
"""

import os
import sys
from azure.storage.blob import BlobServiceClient
from dotenv import load_dotenv

load_dotenv()

def upload_pdf_file(pdf_path):
    """Sube un archivo PDF específico a Azure Blob Storage."""
    
    if not os.path.exists(pdf_path):
        print(f"❌ ERROR: El archivo {pdf_path} no existe")
        return False
    
    # Verificar variables de entorno
    connection_string = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
    if not connection_string:
        print("❌ ERROR: AZURE_STORAGE_CONNECTION_STRING no está configurado en .env")
        return False
    
    container_name = os.getenv("AZURE_STORAGE_CONTAINER_NAME", "documents")
    
    try:
        # Inicializar cliente
        blob_service_client = BlobServiceClient.from_connection_string(connection_string)
        
        # Leer el archivo PDF
        with open(pdf_path, 'rb') as file:
            pdf_content = file.read()
        
        # Nombre del blob (usar solo el nombre del archivo)
        blob_name = os.path.basename(pdf_path)
        
        # Subir archivo
        blob_client = blob_service_client.get_blob_client(
            container=container_name, 
            blob=blob_name
        )
        
        print(f"📤 Subiendo {pdf_path} a Azure...")
        blob_client.upload_blob(pdf_content, overwrite=True)
        
        # Obtener URL del archivo
        blob_url = blob_client.url
        print(f"✅ PDF subido exitosamente!")
        print(f"📍 URL del archivo: {blob_url}")
        print(f"📦 Container: {container_name}")
        print(f"📄 Blob name: {blob_name}")
        print(f"📊 Tamaño: {len(pdf_content)} bytes")
        
        # Generar JSON de prueba
        print(f"\n📋 JSON para probar el vectorizer:")
        print("=" * 50)
        print(f'''echo '{{
  "request_recieved": {{
    "SupplierId": "TESTPDF001",
    "Documents": [
      {{
        "DocumentId": "pdf-test-001",
        "DocumentUrl": "{blob_url}",
        "DocumentName": "{blob_name}",
        "Identifier": "PDF/TEST/001"
      }}
    ]
  }}
}}' | python main.py''')
        
        return blob_url
        
    except Exception as e:
        print(f"❌ Error subiendo archivo: {str(e)}")
        return False

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Uso: python upload_pdf_to_azure.py <ruta_al_pdf>")
        print("Ejemplo: python upload_pdf_to_azure.py ./mi_documento.pdf")
        sys.exit(1)
    
    pdf_path = sys.argv[1]
    print(f"🚀 Subiendo PDF a Azure Blob Storage")
    print("=" * 40)
    
    upload_pdf_file(pdf_path)
