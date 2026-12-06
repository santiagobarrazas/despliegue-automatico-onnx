# Despliegue automático de un modelo ONNX

Sistema de CI/CD que lleva a producción nuevas versiones de un clasificador de dígitos escritos a mano (MNIST) en formato ONNX. Cada push a las ramas `dev` o `prod` prueba el modelo, construye un contenedor con él y actualiza el endpoint de esa rama en Google Cloud Run.

## Endpoints

| Rama | Endpoint | Predicciones |
|---|---|---|
| `dev` | https://mnist-dev-305153098673.us-central1.run.app | `gs://mlops-onnx-sjb/predicciones/predicciones_dev.txt` |
| `prod` | https://mnist-prod-305153098673.us-central1.run.app | `gs://mlops-onnx-sjb/predicciones/predicciones_prod.txt` |

## Arquitectura

```mermaid
flowchart LR
    dev[push a dev o prod] --> test
    subgraph Actions[GitHub Actions]
        test --> build --> promote
    end
    bucket[(Cloud Storage<br>gs://mlops-onnx-sjb)]
    bucket -- modelo, datos de prueba y metrica actual --> test
    bucket -- modelo --> build
    build -- imagen --> registry[Artifact Registry]
    promote -- despliega --> run[Cloud Run<br>mnist-dev / mnist-prod]
    registry --> run
    promote -- nueva metrica --> bucket
    usuario[Usuario] --> run
    run -- una línea por predicción --> bucket
```

GitHub Actions entra a GCP con Workload Identity Federation, así que no hay llaves de cuentas de servicio guardadas en el repositorio ni en los secretos.

## Modelo

Se usa el modelo MNIST del [ONNX Model Zoo](https://github.com/onnx/models/tree/main/validated/vision/classification/mnist). Recibe una imagen de 28x28 en escala de grises (tensor `1x1x28x28`, valores de 0 a 255, dígito claro sobre fondo oscuro) y devuelve 10 logits, uno por dígito. La aplicación les aplica softmax para mostrar probabilidades.

El bucket tiene tres versiones. Su accuracy sobre las 10.000 imágenes de prueba de MNIST:

| Versión | Tamaño | Accuracy |
|---|---|---|
| `mnist-8` | 26 KB | 0.9891 |
| `mnist-12` | 26 KB | 0.9891 |
| `mnist-12-int8` (cuantizado) | 11 KB | 0.9892 |

El archivo `.onnx` no está en el repositorio. El repositorio solo guarda la referencia al modelo en [config/modelo.env](config/modelo.env):

```
MODELO_URI=gs://mlops-onnx-sjb/modelos/mnist-8.onnx
```

## Bucket

| Ruta | Contenido |
|---|---|
| `modelos/` | Versiones del modelo en ONNX |
| `datos/mnist_test.npz` | Set de prueba de MNIST: 10.000 imágenes y sus etiquetas |
| `metricas/dev.json`, `metricas/prod.json` | Accuracy del modelo desplegado en cada entorno |
| `predicciones/predicciones_dev.txt`, `predicciones/predicciones_prod.txt` | Una línea por cada predicción hecha en cada endpoint |

## Ramas

| Rama | Entorno | Servicio de Cloud Run |
|---|---|---|
| `dev` | Desarrollo | `mnist-dev` |
| `prod` | Producción | `mnist-prod` |

Para desplegar un modelo nuevo:

1. Subir el `.onnx` a `gs://mlops-onnx-sjb/modelos/`.
2. En `dev`, cambiar `MODELO_URI` en `config/modelo.env` y hacer push. El pipeline lo prueba y, si pasa, lo despliega en `mnist-dev`.
3. Abrir un pull request de `dev` a `prod` y hacer merge. El pipeline corre de nuevo contra la métrica de producción y lo despliega en `mnist-prod`.

## Pipeline

El workflow está en [.github/workflows/cicd.yml](.github/workflows/cicd.yml) y corre en cada push a `dev` o `prod`. El entorno sale del nombre de la rama.

| Etapa | Qué hace |
|---|---|
| `test` | Descarga del bucket el modelo, los datos de prueba y la métrica del modelo que está desplegado en ese entorno. Calcula la accuracy del modelo nuevo y corre las pruebas unitarias. |
| `build` | Descarga el modelo del bucket, construye la imagen de Docker con el modelo adentro y la sube a Artifact Registry con la etiqueta `<rama>-<commit>`. |
| `promote` | Despliega la imagen en el servicio de Cloud Run de la rama, hace una prueba de humo contra el endpoint y guarda la accuracy del modelo como la nueva métrica de referencia del entorno. |

Si una etapa falla, las siguientes no corren y el endpoint sigue sirviendo el modelo anterior. Una ejecución completa tarda unos 2 minutos.

## Pruebas

| Prueba | Qué valida |
|---|---|
| `test_responde_con_entradas_definidas` | Con las 5 primeras imágenes del set de prueba (7, 2, 1, 0, 4) el modelo devuelve 10 probabilidades que suman 1 y acierta el dígito |
| `test_responde_con_imagen_vacia` | Con una imagen en negro responde un dígito válido sin valores inválidos |
| `test_accuracy_supera_el_minimo` | La accuracy sobre las 10.000 imágenes es al menos `ACCURACY_MINIMA` (0.97) |
| `test_accuracy_no_cae_frente_al_modelo_desplegado` | La accuracy no cae más de `CAIDA_MAXIMA` (0.01) frente al modelo que está desplegado en el mismo entorno |
| `test_cada_prediccion_agrega_una_linea` | Cada llamada a la API agrega una línea al archivo de predicciones |
| `test_predice_desde_dibujo_y_foto` | Una imagen grande, en negativo o no, se lleva al formato de MNIST y se predice bien |
| `test_rechaza_entradas_invalidas` | Tamaños o valores fuera de rango y archivos que no son imágenes se rechazan |

Los umbrales están en `config/modelo.env`.

## Aplicación

Servicio en FastAPI con una página para dibujar un dígito o subir una foto.

| Ruta | Descripción |
|---|---|
| `GET /` | Interfaz web |
| `GET /salud` | Entorno, modelo y commit desplegados |
| `POST /predecir` | Predicción a partir de los 784 píxeles en JSON |
| `POST /predecir/imagen` | Predicción a partir de una imagen (PNG, JPG) |
| `GET /predicciones?n=20` | Últimas líneas del archivo de predicciones |
| `GET /docs` | Documentación interactiva de la API |

```bash
curl https://mnist-dev-305153098673.us-central1.run.app/salud
curl -X POST "https://mnist-dev-305153098673.us-central1.run.app/predecir/imagen" -F "archivo=@digito.png"
```

## Registro de predicciones

Cada predicción agrega una línea al archivo del entorno:

```
2026-12-06T18:14:42Z entorno=dev modelo=mnist-8 version=3f9c2a1 origen=dibujo prediccion=7 confianza=1.0000
```

El campo `origen` dice de dónde vino la petición: `dibujo` o `archivo` desde la página, `api` desde `POST /predecir` y `prueba-humo` cuando la hace el pipeline después de desplegar.

Como los objetos de Cloud Storage no se pueden modificar en sitio, la aplicación reescribe el archivo con una precondición sobre su generación y reintenta si otra petición lo cambió al mismo tiempo. Así no se pierden líneas con peticiones concurrentes.

## Estructura

| Ruta | Contenido |
|---|---|
| `app/` | Servicio FastAPI, carga del modelo ONNX, registro de predicciones e interfaz web |
| `tests/` | Pruebas del modelo y del servicio |
| `scripts/descargar.sh` | Descarga del bucket lo que necesita cada etapa |
| `scripts/evaluar.py` | Calcula la accuracy del modelo y la compara con la del modelo desplegado |
| `scripts/prueba_humo.py` | Verifica el endpoint después de desplegar |
| `scripts/configurar_gcp.sh` | Configuración inicial de GCP |
| `scripts/subir_artefactos.sh` | Sube los modelos y los datos de prueba al bucket |
| `config/modelo.env` | Referencia al modelo y umbrales de las pruebas |
| `Dockerfile` | Imagen del servicio con el modelo |

## Correr en local

Con `gcloud` autenticado y acceso al bucket:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
GCS_BUCKET=mlops-onnx-sjb scripts/descargar.sh prueba dev
python -m scripts.evaluar
python -m pytest -v
```

Para correr el contenedor:

```bash
docker build -t mnist-app --build-arg MODELO_NOMBRE=mnist-8 .
docker run -p 8080:8080 -e ENTORNO=local -e PREDICCIONES_URI=/tmp/predicciones.txt mnist-app
```

## Configuración inicial

Se hace una sola vez:

1. `scripts/configurar_gcp.sh`: habilita las APIs y crea el bucket, el repositorio de Artifact Registry, las cuentas de servicio con sus permisos y el proveedor de Workload Identity para este repositorio.
2. `scripts/subir_artefactos.sh`: descarga los modelos del ONNX Model Zoo y el set de prueba de MNIST y los sube al bucket.
3. En GitHub, crear las variables `GCP_PROJECT_ID`, `GCP_REGION`, `GCS_BUCKET`, `WIF_PROVIDER`, `DEPLOYER_SA` y `RUNTIME_SA` con los valores que imprime el primer script.

Todo cabe en el free tier de GCP: Cloud Run escala a cero, el bucket ocupa unos pocos MB y Artifact Registry conserva solo las imágenes más recientes.
