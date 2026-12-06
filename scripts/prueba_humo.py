"""Verifica que el endpoint recien desplegado sirve la version y el modelo esperados."""

import json
import os
import sys
import time
import urllib.request


def pedir(url: str, cuerpo: dict | None = None) -> dict:
    datos = json.dumps(cuerpo).encode() if cuerpo else None
    peticion = urllib.request.Request(url, data=datos, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(peticion, timeout=30) as respuesta:
        return json.load(respuesta)


def main(url: str) -> None:
    version = os.environ["GITHUB_SHA"][:7]
    modelo = os.environ["MODELO_NOMBRE"]

    for intento in range(5):
        salud = pedir(f"{url}/salud")
        if salud["version"] == version:
            break
        time.sleep(5)
    print("salud:", salud)
    assert salud["version"] == version, f"el endpoint sirve {salud['version']}, se esperaba {version}"
    assert salud["modelo"] == modelo, f"el endpoint sirve {salud['modelo']}, se esperaba {modelo}"

    # Un trazo vertical en el centro: el modelo debe leerlo como un 1.
    uno = [255.0 if 4 <= fila < 24 and 13 <= columna < 16 else 0.0 for fila in range(28) for columna in range(28)]
    prediccion = pedir(f"{url}/predecir?origen=prueba-humo", {"pixeles": uno})
    print("prediccion:", prediccion)
    assert prediccion["digito"] == 1
    assert prediccion["registrada"], "la prediccion no quedo en el archivo de predicciones"


if __name__ == "__main__":
    main(sys.argv[1].rstrip("/"))
