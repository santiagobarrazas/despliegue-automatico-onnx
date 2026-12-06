import numpy as np
import pytest

from scripts.evaluar import leer_config

CONFIG = leer_config()

# Primeras imagenes del set de prueba de MNIST con su etiqueta real.
ENTRADAS_DEFINIDAS = {0: 7, 1: 2, 2: 1, 3: 0, 4: 4}


def test_responde_con_entradas_definidas(modelo, datos):
    imagenes, _ = datos
    for indice, esperado in ENTRADAS_DEFINIDAS.items():
        digito, probabilidades = modelo.predecir(imagenes[indice])
        assert probabilidades.shape == (10,)
        assert np.isclose(probabilidades.sum(), 1.0)
        assert digito == esperado


def test_responde_con_imagen_vacia(modelo):
    digito, probabilidades = modelo.predecir(np.zeros((28, 28)))
    assert 0 <= digito <= 9
    assert np.isfinite(probabilidades).all()


def test_accuracy_supera_el_minimo(accuracy):
    minimo = float(CONFIG["ACCURACY_MINIMA"])
    assert accuracy >= minimo, f"accuracy {accuracy:.4f} menor que el minimo {minimo}"


def test_accuracy_no_cae_frente_al_modelo_desplegado(accuracy, baseline):
    if baseline is None:
        pytest.skip("Todavia no hay un modelo desplegado en este entorno")
    limite = baseline["accuracy"] - float(CONFIG["CAIDA_MAXIMA"])
    assert accuracy >= limite, (
        f"accuracy {accuracy:.4f} cae mas de lo permitido frente a "
        f"{baseline['modelo']} ({baseline['accuracy']:.4f})"
    )
