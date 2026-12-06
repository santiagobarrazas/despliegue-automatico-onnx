import io

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps

LADO = 28
LADO_DIGITO = 20
UMBRAL_TINTA = 30
MAX_PIXELES = 4096 * 4096


class ModeloMNIST:
    def __init__(self, ruta: str):
        self.sesion = ort.InferenceSession(ruta, providers=["CPUExecutionProvider"])
        self.entrada = self.sesion.get_inputs()[0].name

    def probabilidades(self, imagen: np.ndarray) -> np.ndarray:
        """Recibe una imagen 28x28 con valores 0-255 (digito claro sobre fondo oscuro)."""
        tensor = np.asarray(imagen, dtype=np.float32).reshape(1, 1, LADO, LADO)
        logits = self.sesion.run(None, {self.entrada: tensor})[0][0]
        exp = np.exp(logits - logits.max())
        return exp / exp.sum()

    def predecir(self, imagen: np.ndarray) -> tuple[int, np.ndarray]:
        probs = self.probabilidades(imagen)
        return int(np.argmax(probs)), probs

    def accuracy(self, imagenes: np.ndarray, etiquetas: np.ndarray) -> float:
        aciertos = sum(self.predecir(img)[0] == int(et) for img, et in zip(imagenes, etiquetas))
        return aciertos / len(etiquetas)


def imagen_a_mnist(datos: bytes) -> np.ndarray:
    """Lleva una imagen cualquiera (dibujo del canvas o foto) al formato de MNIST."""
    imagen = Image.open(io.BytesIO(datos))
    if imagen.width * imagen.height > MAX_PIXELES:
        raise ValueError("la imagen es demasiado grande")
    imagen = ImageOps.exif_transpose(imagen)
    if imagen.mode in ("RGBA", "LA", "P"):
        imagen = imagen.convert("RGBA")
        fondo = Image.new("RGBA", imagen.size, (0, 0, 0, 255))
        imagen = Image.alpha_composite(fondo, imagen)
    gris = np.asarray(imagen.convert("L"), dtype=np.float32)

    # MNIST es digito claro sobre fondo oscuro; una foto en papel viene al reves.
    borde = np.concatenate([gris[0], gris[-1], gris[:, 0], gris[:, -1]])
    if borde.mean() > 127:
        gris = 255 - gris

    filas, columnas = np.nonzero(gris > UMBRAL_TINTA)
    if filas.size == 0:
        raise ValueError("la imagen no tiene ningun trazo")
    recorte = gris[filas.min():filas.max() + 1, columnas.min():columnas.max() + 1]

    alto, ancho = recorte.shape
    escala = LADO_DIGITO / max(alto, ancho)
    nuevo = (max(1, round(ancho * escala)), max(1, round(alto * escala)))
    digito = np.asarray(Image.fromarray(recorte.astype(np.uint8)).resize(nuevo, Image.LANCZOS), dtype=np.float32)

    lienzo = np.zeros((LADO, LADO), dtype=np.float32)
    y0, x0 = (LADO - digito.shape[0]) // 2, (LADO - digito.shape[1]) // 2
    lienzo[y0:y0 + digito.shape[0], x0:x0 + digito.shape[1]] = digito
    return _centrar_por_masa(lienzo)


def _centrar_por_masa(imagen: np.ndarray) -> np.ndarray:
    # MNIST centra cada digito por su centro de masa, no por su caja.
    ys, xs = np.indices(imagen.shape)
    total = imagen.sum()
    dy = int(round(LADO / 2 - (ys * imagen).sum() / total))
    dx = int(round(LADO / 2 - (xs * imagen).sum() / total))
    return np.roll(imagen, (dy, dx), axis=(0, 1))
