import json
from pathlib import Path

import numpy as np
import pytest

from app.modelo import ModeloMNIST

ARTEFACTOS = Path(__file__).resolve().parents[1] / "artefactos"


@pytest.fixture(scope="session")
def ruta_modelo() -> str:
    ruta = ARTEFACTOS / "modelo.onnx"
    if not ruta.exists():
        pytest.fail("Falta artefactos/modelo.onnx: corre scripts/descargar.sh prueba <entorno>")
    return str(ruta)


@pytest.fixture(scope="session")
def modelo(ruta_modelo):
    return ModeloMNIST(ruta_modelo)


@pytest.fixture(scope="session")
def datos():
    with np.load(ARTEFACTOS / "mnist_test.npz") as archivo:
        return archivo["imagenes"], archivo["etiquetas"]


@pytest.fixture(scope="session")
def accuracy(modelo, datos):
    return modelo.accuracy(*datos)


@pytest.fixture(scope="session")
def baseline():
    ruta = ARTEFACTOS / "baseline.json"
    return json.loads(ruta.read_text()) if ruta.exists() else None
