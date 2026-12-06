import logging
from pathlib import Path

from google.api_core.exceptions import PreconditionFailed
from google.cloud import storage

log = logging.getLogger(__name__)

INTENTOS = 5


class RegistroPredicciones:
    """Agrega una linea por prediccion a un .txt en Cloud Storage (gs://) o en disco."""

    def __init__(self, uri: str):
        self.uri = uri
        if uri.startswith("gs://"):
            bucket, _, ruta = uri[len("gs://"):].partition("/")
            self.blob_nombre = ruta
            self.bucket = storage.Client().bucket(bucket)
        else:
            self.bucket = None
            self.ruta = Path(uri)

    def agregar(self, linea: str) -> None:
        if self.bucket is None:
            self.ruta.parent.mkdir(parents=True, exist_ok=True)
            with self.ruta.open("a", encoding="utf-8") as archivo:
                archivo.write(linea + "\n")
            return
        self._agregar_gcs(linea)

    def _agregar_gcs(self, linea: str) -> None:
        # Los objetos de GCS no admiten append: se reescribe el archivo con una
        # precondicion de generacion para no perder lineas si llegan dos peticiones a la vez.
        for _ in range(INTENTOS):
            try:
                actual = self.bucket.get_blob(self.blob_nombre)
                contenido = actual.download_as_bytes(if_generation_match=actual.generation) if actual else b""
                generacion = actual.generation if actual else 0
                self.bucket.blob(self.blob_nombre).upload_from_string(
                    contenido + (linea + "\n").encode("utf-8"),
                    content_type="text/plain; charset=utf-8",
                    if_generation_match=generacion,
                )
                return
            except PreconditionFailed:
                log.info("El archivo %s cambio mientras se escribia, reintentando", self.uri)
        raise RuntimeError(f"No se pudo escribir en {self.uri} despues de {INTENTOS} intentos")

    def ultimas(self, n: int) -> list[str]:
        if self.bucket is None:
            texto = self.ruta.read_text(encoding="utf-8") if self.ruta.exists() else ""
        else:
            blob = self.bucket.get_blob(self.blob_nombre)
            texto = blob.download_as_text(encoding="utf-8") if blob else ""
        return texto.splitlines()[-n:]
