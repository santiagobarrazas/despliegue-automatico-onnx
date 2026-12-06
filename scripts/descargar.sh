#!/usr/bin/env bash
# Descarga desde el bucket lo que necesita cada etapa del pipeline.
#   scripts/descargar.sh modelo             solo el .onnx (etapa build)
#   scripts/descargar.sh prueba <entorno>   .onnx, datos de prueba y metrica del modelo desplegado en <entorno>
set -euo pipefail
cd "$(dirname "$0")/.."
set -a
source config/modelo.env
set +a

mkdir -p artefactos
gcloud storage cp "$MODELO_URI" artefactos/modelo.onnx

if [ "${1:-}" = "prueba" ]; then
  entorno="${2:?Indica el entorno: dev o prod}"
  gcloud storage cp "$DATOS_URI" artefactos/mnist_test.npz
  baseline="gs://${GCS_BUCKET:?Falta la variable GCS_BUCKET}/metricas/${entorno}.json"
  rm -f artefactos/baseline.json
  if gcloud storage ls "$baseline" > /dev/null 2>&1; then
    gcloud storage cp "$baseline" artefactos/baseline.json
  else
    echo "Todavia no hay metrica del modelo desplegado en $baseline"
  fi
fi
