import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated

import numpy as np
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from PIL import UnidentifiedImageError
from pydantic import BaseModel, Field

from app.modelo import LADO, ModeloMNIST, imagen_a_mnist
from app.registro import RegistroPredicciones

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("mnist")

MAX_BYTES_IMAGEN = 2_000_000
INDEX = Path(__file__).parent / "static" / "index.html"


class Pixeles(BaseModel):
    pixeles: list[Annotated[float, Field(ge=0, le=255)]] = Field(
        min_length=LADO * LADO,
        max_length=LADO * LADO,
        description="Imagen 28x28 aplanada, valores 0-255, digito claro sobre fondo oscuro",
    )


def crear_app(modelo_path: str | None = None, predicciones_uri: str | None = None) -> FastAPI:
    entorno = os.environ.get("ENTORNO", "local")
    nombre_modelo = os.environ.get("MODELO_NOMBRE", "desconocido")
    version = os.environ.get("VERSION", "local")[:7]
    modelo = ModeloMNIST(modelo_path or os.environ.get("MODELO_PATH", "artefactos/modelo.onnx"))
    registro = RegistroPredicciones(predicciones_uri or os.environ.get("PREDICCIONES_URI", f"predicciones_{entorno}.txt"))
    app = FastAPI(title="Clasificador de dígitos MNIST (ONNX)", version=version)

    def responder(imagen: np.ndarray, origen: str) -> dict:
        digito, probs = modelo.predecir(imagen)
        fecha = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        linea = (
            f"{fecha} entorno={entorno} modelo={nombre_modelo} version={version} "
            f"origen={origen} prediccion={digito} confianza={probs[digito]:.4f}"
        )
        try:
            registro.agregar(linea)
            registrada = True
        except Exception:
            log.exception("No se pudo registrar la prediccion en %s", registro.uri)
            registrada = False
        return {
            "digito": digito,
            "confianza": round(float(probs[digito]), 4),
            "probabilidades": [round(float(p), 4) for p in probs],
            "modelo": nombre_modelo,
            "entorno": entorno,
            "registrada": registrada,
        }

    @app.get("/", include_in_schema=False)
    def inicio() -> FileResponse:
        return FileResponse(INDEX)

    @app.get("/salud")
    def salud() -> dict:
        return {"estado": "ok", "entorno": entorno, "modelo": nombre_modelo, "version": version}

    @app.post("/predecir")
    def predecir(cuerpo: Pixeles, origen: str = Query("api", pattern="^[a-z-]{1,20}$")) -> dict:
        return responder(np.array(cuerpo.pixeles, dtype=np.float32).reshape(LADO, LADO), origen)

    @app.post("/predecir/imagen")
    def predecir_imagen(
        archivo: UploadFile = File(...),
        origen: str = Query("archivo", pattern="^[a-z-]{1,20}$"),
    ) -> dict:
        datos = archivo.file.read(MAX_BYTES_IMAGEN + 1)
        if len(datos) > MAX_BYTES_IMAGEN:
            raise HTTPException(413, "La imagen supera 2 MB")
        try:
            imagen = imagen_a_mnist(datos)
        except (UnidentifiedImageError, ValueError) as error:
            raise HTTPException(400, f"No se pudo usar la imagen: {error}") from error
        return responder(imagen, origen)

    @app.get("/predicciones")
    def predicciones(n: int = Query(20, ge=1, le=200)) -> dict:
        return {"archivo": registro.uri, "lineas": registro.ultimas(n)}

    return app
