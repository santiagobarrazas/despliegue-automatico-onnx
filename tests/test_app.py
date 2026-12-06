import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import crear_app


@pytest.fixture
def servicio(ruta_modelo, tmp_path):
    registro = tmp_path / "predicciones.txt"
    return TestClient(crear_app(ruta_modelo, str(registro))), registro


def test_cada_prediccion_agrega_una_linea(servicio, datos):
    cliente, registro = servicio
    imagenes, _ = datos
    for _ in range(2):
        respuesta = cliente.post("/predecir", json={"pixeles": imagenes[0].flatten().tolist()})
        assert respuesta.status_code == 200
        assert respuesta.json()["digito"] == 7
        assert respuesta.json()["registrada"]
    lineas = registro.read_text().splitlines()
    assert len(lineas) == 2
    assert "prediccion=7" in lineas[-1]


def test_predice_desde_dibujo_y_foto(servicio, datos):
    cliente, _ = servicio
    imagenes, _ = datos
    dibujo = Image.fromarray(imagenes[1]).resize((280, 280))
    foto = Image.fromarray(255 - imagenes[1]).resize((400, 400))
    for imagen in (dibujo, foto):
        png = io.BytesIO()
        imagen.save(png, "PNG")
        respuesta = cliente.post("/predecir/imagen", files={"archivo": ("d.png", png.getvalue(), "image/png")})
        assert respuesta.json()["digito"] == 2


def test_rechaza_entradas_invalidas(servicio):
    cliente, _ = servicio
    assert cliente.post("/predecir", json={"pixeles": [0] * 10}).status_code == 422
    assert cliente.post("/predecir", json={"pixeles": [300] * 784}).status_code == 422
    archivo = {"archivo": ("x.png", b"no es una imagen", "image/png")}
    assert cliente.post("/predecir/imagen", files=archivo).status_code == 400
