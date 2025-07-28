# Usa una imagen base de Python oficial y ligera
FROM python:3.12

# Establece el directorio de trabajo dentro del contenedor
WORKDIR /app

# Copia primero el archivo de dependencias para aprovechar el cache de Docker
COPY requirements.txt .

# Instala las dependencias
RUN pip install --no-cache-dir -r requirements.txt

# Copia el resto del código de tu aplicación al directorio de trabajo
COPY . .

# Define el comando por defecto que se ejecutará cuando inicie el contenedor
# Esto ejecutará "python main.py" y le pasará los argumentos que le des al contenedor
ENTRYPOINT ["python", "main.py"]