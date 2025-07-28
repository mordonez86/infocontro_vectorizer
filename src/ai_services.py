# src/ai_services.py
import time
from typing import List
from vertexai.generative_models import GenerativeModel, Part
from vertexai.language_models import TextEmbeddingModel
from google.cloud import aiplatform

class AIService:
    """Gestiona la inicialización y uso de los modelos de Vertex AI."""
    def __init__(self, project_id: str, location: str, gen_model_name: str, embed_model_name: str):
        print("Inicializando Vertex AI SDK...")
        aiplatform.init(project=project_id, location=location)
        
        print(f"Cargando modelo generativo: {gen_model_name}...")
        self.generative_model = GenerativeModel(gen_model_name)
        
        print(f"Cargando modelo de embedding: {embed_model_name}...")
        self.embedding_model = TextEmbeddingModel.from_pretrained(embed_model_name)
        
        print("Modelos de IA cargados exitosamente.")

    def _clean_markdown_response(self, text: str) -> str:
        """
        Limpia la respuesta del LLM, eliminando los bloques de código Markdown.
        """
        # Elimina espacios en blanco al inicio y al final
        cleaned_text = text.strip()
        # Si la respuesta está envuelta en ```markdown ... ```, lo elimina.
        if cleaned_text.startswith("```markdown") and cleaned_text.endswith("```"):
            # Elimina la primera línea ("```markdown") y la última ("```")
            lines = cleaned_text.split('\n')
            cleaned_text = '\n'.join(lines[1:-1])
        
        # A veces el modelo solo usa ``` sin 'markdown'
        elif cleaned_text.startswith("```") and cleaned_text.endswith("```"):
             lines = cleaned_text.split('\n')
             cleaned_text = '\n'.join(lines[1:-1])

        return cleaned_text.strip()


    def get_markdown_from_image(self, image_bytes: bytes, file_name: str, page_number: int) -> str:
        """
        Envía una imagen al modelo multimodal y extrae el contenido como Markdown.
        """
        image_part = Part.from_data(data=image_bytes, mime_type="image/png")
        prompt = f"""
        Analiza la imagen de esta página de documento (página {page_number} del archivo '{file_name}').
        Extrae todo el texto que contiene (OCR) y formatea el resultado final en Markdown.
        Mantén la estructura original del documento (títulos, listas, párrafos, tablas) tanto como sea posible.
        No incluyas comentarios adicionales ni texto que no esté en la imagen, solo el contenido extraído en Markdown.
        """
        
        response = self.generative_model.generate_content([image_part, prompt])
        
        # Añadimos un pequeño retardo para no saturar las APIs
        time.sleep(1.5) 
        
        # --- CAMBIO AÑADIDO ---
        # Limpiamos la respuesta antes de devolverla
        cleaned_markdown = self._clean_markdown_response(response.text)
        return cleaned_markdown

    def get_embedding(self, text: str) -> List[float]:
        """
        Genera un vector de embedding para un texto dado.
        """
        embeddings = self.embedding_model.get_embeddings([text])
        return embeddings[0].values
        """
        Genera un vector de embedding para un texto dado.
        """
        embeddings = self.embedding_model.get_embeddings([text])
        return embeddings[0].values