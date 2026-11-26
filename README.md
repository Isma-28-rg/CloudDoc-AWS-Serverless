# CloudDoc AWS - Sistema Serverless de Procesamiento Documental

**Autores:**
* Ismael Garcia
* Luis Campos

Aplicación web con arquitectura **100% Serverless** desplegada automáticamente en **Amazon Web Services (AWS)** mediante Infraestructura como Código (Python + Boto3), sin intervención manual en la consola web.

## Arquitectura del Sistema
El flujo de datos opera bajo un modelo orientado a eventos:
1. **Frontend (`index.html`):** Interfaz web moderna desarrollada en HTML5, TailwindCSS y JavaScript que envía peticiones HTTP POST y mide la latencia en tiempo real.
2. **Amazon API Gateway (HTTP API):** Expone el endpoint público `POST /procesar` con configuración CORS habilitada.
3. **AWS Lambda (`Python 3.11`):** Función sin servidor que recibe la carga útil, valida la estructura JSON, maneja excepciones y genera identificadores únicos (UUID).
4. **Amazon DynamoDB:** Base de datos NoSQL en modo bajo demanda (`PAY_PER_REQUEST`) donde se almacenan los metadatos y el historial de procesamiento.
5. **Amazon S3:** Bucket privado de almacenamiento de objetos y respaldo ante contingencias.

## Estructura del Repositorio

* `deploy.py` — Script de aprovisionamiento automático que crea el Bucket S3, la tabla DynamoDB, empaqueta y sube la función Lambda usando `LabRole` y configura API Gateway.
* `index.html` — Aplicación web cliente para interactuar en vivo con la API de AWS y visualizar métricas de respuesta.
* `pruebas_resiliencia.py` — Suite automatizada de pruebas de resistencia que valida el manejo controlado de JSON corruptos (`HTTP 400`) y ejecuta pruebas de estrés con 50 peticiones concurrentes.
* `destroy.py` — Script de limpieza automática para vaciar y eliminar todos los recursos aprovisionados en AWS al finalizar las pruebas.

## Cómo Clonar y Desplegar el Proyecto desde Cero

1. **Clonar este repositorio:**
   ```bash
   git clone [https://github.com/Isma-28-rg/CloudDoc-AWS-Serverless.git](https://github.com/Isma-28-rg/CloudDoc-AWS-Serverless.git)
   cd CloudDoc-AWS-Serverless
