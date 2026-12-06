#!/usr/bin/env bash
# Sube al bucket los modelos del ONNX Model Zoo y el set de prueba de MNIST. Se corre una sola vez.
set -euo pipefail
cd "$(dirname "$0")/.."

BUCKET="${BUCKET:-mlops-onnx-sjb}"
ZOO=https://github.com/onnx/models/raw/main/validated/vision/classification/mnist/model
MNIST=https://storage.googleapis.com/cvdf-datasets/mnist
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

for modelo in mnist-8 mnist-12 mnist-12-int8; do
  curl -fsSL -o "$TMP/$modelo.onnx" "$ZOO/$modelo.onnx"
done
curl -fsSL -o "$TMP/imagenes.gz" "$MNIST/t10k-images-idx3-ubyte.gz"
curl -fsSL -o "$TMP/etiquetas.gz" "$MNIST/t10k-labels-idx1-ubyte.gz"

python3 - "$TMP" <<'PY'
import gzip, sys
import numpy as np
tmp = sys.argv[1]
with gzip.open(f"{tmp}/imagenes.gz") as f:
    imagenes = np.frombuffer(f.read(), np.uint8, offset=16).reshape(-1, 28, 28)
with gzip.open(f"{tmp}/etiquetas.gz") as f:
    etiquetas = np.frombuffer(f.read(), np.uint8, offset=8)
np.savez_compressed(f"{tmp}/mnist_test.npz", imagenes=imagenes, etiquetas=etiquetas)
PY

gcloud storage cp "$TMP"/*.onnx "gs://$BUCKET/modelos/"
gcloud storage cp "$TMP/mnist_test.npz" "gs://$BUCKET/datos/mnist_test.npz"
gcloud storage ls -l "gs://$BUCKET/**"
