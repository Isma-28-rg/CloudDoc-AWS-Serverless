import boto3
import json
import zipfile
import io
import time
from botocore.exceptions import ClientError

# ==========================================
# CONFIGURACIÓN DEL PROYECTO
# ==========================================
REGION = "us-east-1"
PROJECT_NAME = "clouddoc-academico"
BUCKET_NAME = f"{PROJECT_NAME}-bucket-{int(time.time())}"
TABLE_NAME = f"{PROJECT_NAME}-tabla"
LAMBDA_NAME = f"{PROJECT_NAME}-procesador"
API_NAME = f"{PROJECT_NAME}-api"

# Inicializar clientes de AWS
iam_client = boto3.client("iam", region_name=REGION)
s3_client = boto3.client("s3", region_name=REGION)
dynamodb_client = boto3.client("dynamodb", region_name=REGION)
lambda_client = boto3.client("lambda", region_name=REGION)
apigw_client = boto3.client("apigatewayv2", region_name=REGION)
sts_client = boto3.client("sts", region_name=REGION)


def obtener_lab_role_arn():
    """Obtiene el ARN del rol preexistente LabRole de AWS Academy."""
    print("1. Buscando el ARN de 'LabRole'...")
    try:
        response = iam_client.get_role(RoleName="LabRole")
        role_arn = response["Role"]["Arn"]
        print(f"   [OK] Rol encontrado: {role_arn}")
        return role_arn
    except ClientError as e:
        print(f"   [ERROR] No se pudo obtener LabRole: {e}")
        raise


def crear_bucket_s3(bucket_name):
    """Crea un bucket privado en S3."""
    print(f"2. Creando bucket S3: '{bucket_name}'...")
    try:
        if REGION == "us-east-1":
            s3_client.create_bucket(Bucket=bucket_name)
        else:
            s3_client.create_bucket(
                Bucket=bucket_name,
                CreateBucketConfiguration={"LocationConstraint": REGION},
            )
        print(f"   [OK] Bucket S3 '{bucket_name}' creado.")
    except ClientError as e:
        print(f"   [ERROR] Fallo al crear bucket S3: {e}")
        raise


def crear_tabla_dynamodb(table_name):
    """Crea una tabla DynamoDB en modo bajo demanda."""
    print(f"3. Creando tabla DynamoDB: '{table_name}'...")
    try:
        dynamodb_client.create_table(
            TableName=table_name,
            KeySchema=[{"AttributeName": "documento_id", "KeyType": "HASH"}],
            AttributeDefinitions=[
                {"AttributeName": "documento_id", "AttributeType": "S"}
            ],
            BillingMode="PAY_PER_REQUEST",
        )
        print("   Esperando a que la tabla esté activa...")
        waiter = dynamodb_client.get_waiter("table_exists")
        waiter.wait(TableName=table_name)
        print(f"   [OK] Tabla DynamoDB '{table_name}' activa.")
    except ClientError as e:
        if e.response["Error"]["Code"] == "ResourceInUseException":
            print(f"   [AVISO] La tabla '{table_name}' ya existe.")
        else:
            print(f"   [ERROR] Fallo al crear tabla DynamoDB: {e}")
            raise


def generar_codigo_lambda_zip():
    """Genera el archivo ZIP en memoria con soporte para peticiones HTTP POST y CORS."""
    codigo_python = """
import json
import os
import boto3
import uuid
from datetime import datetime

dynamodb = boto3.resource('dynamodb')
TABLE_NAME = os.environ['TABLE_NAME']

def lambda_handler(event, context):
    headers_cors = {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Methods': 'POST, OPTIONS',
        'Access-Control-Allow-Headers': 'Content-Type'
    }
    
    try:
        # Extraer el cuerpo JSON enviado desde API Gateway (si existe)
        body_recibido = {}
        if 'body' in event and event['body']:
            body_recibido = json.loads(event['body'])
            
        nombre_archivo = body_recibido.get('nombre_archivo', 'sin_nombre.pdf')
        
        table = dynamodb.Table(TABLE_NAME)
        doc_id = str(uuid.uuid4())
        
        item = {
            'documento_id': doc_id,
            'nombre_archivo': nombre_archivo,
            'fecha_procesamiento': datetime.utcnow().isoformat(),
            'estado': 'PROCESADO'
        }
        table.put_item(Item=item)
        
        return {
            'statusCode': 200,
            'headers': headers_cors,
            'body': json.dumps({
                'mensaje': 'Documento registrado vía API Gateway',
                'datos': item
            })
        }
    except json.JSONDecodeError:
        return {
            'statusCode': 400,
            'headers': headers_cors,
            'body': json.dumps({'error': 'El cuerpo de la petición no es un JSON válido'})
        }
    except Exception as e:
        return {
            'statusCode': 500,
            'headers': headers_cors,
            'body': json.dumps({'error': f'Error interno controlado: {str(e)}'})
        }
"""
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
        zip_file.writestr("lambda_function.py", codigo_python.strip())
    zip_buffer.seek(0)
    return zip_buffer.read()


def crear_funcion_lambda(lambda_name, role_arn, bucket_name, table_name):
    """Despliega la función Lambda asignando LabRole."""
    print(f"4. Creando función Lambda: '{lambda_name}'...")
    zip_bytes = generar_codigo_lambda_zip()

    try:
        response = lambda_client.create_function(
            FunctionName=lambda_name,
            Runtime="python3.11",
            Role=role_arn,
            Handler="lambda_function.lambda_handler",
            Code={"ZipFile": zip_bytes},
            Description="Procesador principal desplegado via Boto3",
            Timeout=15,
            MemorySize=128,
            Environment={
                "Variables": {
                    "BUCKET_NAME": bucket_name,
                    "TABLE_NAME": table_name,
                }
            },
        )
        print(f"   [OK] Función Lambda '{lambda_name}' creada.")
        return response["FunctionArn"]
    except ClientError as e:
        if e.response["Error"]["Code"] == "ResourceConflictException":
            print(f"   [AVISO] La función Lambda '{lambda_name}' ya existe. Actualizando...")
            response = lambda_client.update_function_code(
                FunctionName=lambda_name, ZipFile=zip_bytes
            )
            return response["FunctionArn"]
        else:
            print(f"   [ERROR] Fallo al crear función Lambda: {e}")
            raise


def crear_api_gateway(api_name, lambda_name, lambda_arn):
    """Crea un API Gateway HTTP, configura la ruta POST /procesar y otorga permisos a Lambda."""
    print(f"5. Creando API Gateway HTTP: '{api_name}'...")
    try:
        # 1. Crear la API HTTP con CORS habilitado para el frontend
        api_response = apigw_client.create_api(
            Name=api_name,
            ProtocolType="HTTP",
            CorsConfiguration={
                "AllowOrigins": ["*"],
                "AllowMethods": ["POST", "OPTIONS"],
                "AllowHeaders": ["Content-Type"],
            },
        )
        api_id = api_response["ApiId"]
        api_endpoint = api_response["ApiEndpoint"]

        # 2. Crear la integración entre API Gateway y Lambda (PayloadFormatVersion 2.0)
        integration_response = apigw_client.create_integration(
            ApiId=api_id,
            IntegrationType="AWS_PROXY",
            IntegrationUri=lambda_arn,
            PayloadFormatVersion="2.0",
        )
        integration_id = integration_response["IntegrationId"]

        # 3. Crear la ruta POST /procesar apuntando a la integración
        apigw_client.create_route(
            ApiId=api_id,
            RouteKey="POST /procesar",
            Target=f"integrations/{integration_id}",
        )

        # 4. Crear el stage '$default' con auto-despliegue activado
        apigw_client.create_stage(
            ApiId=api_id, StageName="$default", AutoDeploy=True
        )

        # 5. Dar permiso explícito a API Gateway para invocar la función Lambda
        account_id = sts_client.get_caller_identity()["Account"]
        source_arn = f"arn:aws:execute-api:{REGION}:{account_id}:{api_id}/*/*/procesar"

        lambda_client.add_permission(
            FunctionName=lambda_name,
            StatementId=f"apigateway-invoke-{int(time.time())}",
            Action="lambda:InvokeFunction",
            Principal="apigateway.amazonaws.com",
            SourceArn=source_arn,
        )

        url_completa = f"{api_endpoint}/procesar"
        print(f"   [OK] API Gateway configurado y desplegado.")
        return api_id, url_completa

    except ClientError as e:
        print(f"   [ERROR] Fallo al crear API Gateway: {e}")
        raise


if __name__ == "__main__":
    print("=== INICIANDO DESPLIEGUE DE INFRAESTRUCTURA AWS ===\n")
    try:
        lab_role = obtener_lab_role_arn()
        crear_bucket_s3(BUCKET_NAME)
        crear_tabla_dynamodb(TABLE_NAME)
        lambda_arn = crear_funcion_lambda(
            LAMBDA_NAME, lab_role, BUCKET_NAME, TABLE_NAME
        )
        api_id, endpoint_url = crear_api_gateway(API_NAME, LAMBDA_NAME, lambda_arn)

        print("\n=== DESPLIEGUE COMPLETADO EXITOSAMENTE ===")
        print(f"Bucket S3:      {BUCKET_NAME}")
        print(f"Tabla DynamoDB: {TABLE_NAME}")
        print(f"Lambda ARN:     {lambda_arn}")
        print(f"API Gateway ID: {api_id}")
        print(f"Endpoint POST:  {endpoint_url}")

        print("\n--- Prueba rápida con cURL ---")
        print(
            f'curl -X POST "{endpoint_url}" -H "Content-Type: application/json" -d \'{{"nombre_archivo": "factura_enero.pdf"}}\''
        )

    except Exception as error:
        print(f"\n[FALLO CRÍTICO] El despliegue se detuvo: {error}")