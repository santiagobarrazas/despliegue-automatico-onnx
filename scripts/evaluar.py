"""Calcula la accuracy del modelo descargado y la deja en artefactos/metricas.json."""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from app.modelo import ModeloMNIST

RAIZ = Path(__file__).resolve().parents[1]
ARTEFACTOS = RAIZ / "artefactos"


def leer_config() -> dict[str, str]:
    lineas = (RAIZ / "config" / "modelo.env").read_text(encoding="utf-8").splitlines()
    return dict(linea.split("=", 1) for linea in lineas if linea.strip() and not linea.startswith("#"))


def nombre_modelo(uri: str) -> str:
    return uri.rsplit("/", 1)[-1].removesuffix(".onnx")


def main() -> None:
    config = leer_config()
    with np.load(ARTEFACTOS / "mnist_test.npz") as datos:
        imagenes, etiquetas = datos["imagenes"], datos["etiquetas"]
    accuracy = ModeloMNIST(str(ARTEFACTOS / "modelo.onnx")).accuracy(imagenes, etiquetas)

    metricas = {
        "modelo": nombre_modelo(config["MODELO_URI"]),
        "modelo_uri": config["MODELO_URI"],
        "accuracy": round(accuracy, 4),
        "muestras": int(len(etiquetas)),
        "commit": os.environ.get("GITHUB_SHA", "local"),
        "fecha": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    (ARTEFACTOS / "metricas.json").write_text(json.dumps(metricas, indent=2), encoding="utf-8")

    ruta_baseline = ARTEFACTOS / "baseline.json"
    baseline = json.loads(ruta_baseline.read_text()) if ruta_baseline.exists() else None
    tabla = [
        "| | Modelo | Accuracy |",
        "|---|---|---|",
        f"| Candidato | {metricas['modelo']} | {metricas['accuracy']:.4f} |",
    ]
    if baseline:
        tabla.append(f"| Desplegado | {baseline['modelo']} | {baseline['accuracy']:.4f} |")
    tabla.append(f"\nMinimo: {config['ACCURACY_MINIMA']}, caida maxima permitida: {config['CAIDA_MAXIMA']}")
    resumen = "\n".join(tabla)
    print(resumen)
    if "GITHUB_STEP_SUMMARY" in os.environ:
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as archivo:
            archivo.write("## Evaluacion del modelo\n\n" + resumen + "\n")


if __name__ == "__main__":
    main()
