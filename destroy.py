import boto3
from botocore.exceptions import ClientError

REGION = "us-east-1"
BUCKET_NAME = "clouddoc-academico-bucket-1795724064"
TABLE_NAME = "clouddoc-academico-tabla"
LAMBDA_NAME = "clouddoc-academico-procesador"
API_ID = "dmwvbh6t42"

s3 = boto3.resource("s3", region_name=REGION)
dynamodb = boto3.client("dynamodb", region_name=REGION)
lambda_client = boto3.client("lambda", region_name=REGION)
apigw = boto3.client("apigatewayv2", region_name=REGION)

print("=== INICIANDO LIMPIEZA DE RECURSOS AWS ===")

# 1. Eliminar API Gateway
try:
    apigw.delete_api(ApiId=API_ID)
    print(f"[OK] API Gateway '{API_ID}' eliminado.")
except ClientError as e:
    print(f"[AVISO] API Gateway: {e}")

# 2. Eliminar Función Lambda
try:
    lambda_client.delete_function(FunctionName=LAMBDA_NAME)
    print(f"[OK] Función Lambda '{LAMBDA_NAME}' eliminada.")
except ClientError as e:
    print(f"[AVISO] Lambda: {e}")

# 3. Eliminar Tabla DynamoDB
try:
    dynamodb.delete_table(TableName=TABLE_NAME)
    print(f"[OK] Tabla DynamoDB '{TABLE_NAME}' eliminada.")
except ClientError as e:
    print(f"[AVISO] DynamoDB: {e}")

# 4. Vaciar y eliminar Bucket S3
try:
    bucket = s3.Bucket(BUCKET_NAME)
    bucket.objects.all().delete()
    bucket.delete()
    print(f"[OK] Bucket S3 '{BUCKET_NAME}' vaciado y eliminado.")
except ClientError as e:
    print(f"[AVISO] S3: {e}")

print("\n=== LIMPIEZA COMPLETADA ===")
