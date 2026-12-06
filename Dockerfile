FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /servicio

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ app/

# El modelo no esta en el repositorio: la etapa build lo descarga del bucket a artefactos/
COPY artefactos/modelo.onnx modelo/modelo.onnx

ARG MODELO_NOMBRE=desconocido
ARG VERSION=local
ENV MODELO_PATH=/servicio/modelo/modelo.onnx \
    MODELO_NOMBRE=$MODELO_NOMBRE \
    VERSION=$VERSION \
    PORT=8080

RUN useradd --create-home --uid 1000 servicio
USER servicio

EXPOSE 8080

CMD exec uvicorn app.main:crear_app --factory --host 0.0.0.0 --port $PORT
