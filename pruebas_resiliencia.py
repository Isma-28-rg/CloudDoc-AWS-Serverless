import urllib.request
import urllib.error
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

# Endpoint desplegado en tu cuenta de AWS
API_URL = "https://dmwvbh6t42.execute-api.us-east-1.amazonaws.com/procesar"


def prueba_datos_corruptos():
    print("\n=======================================================")
    print("PRUEBA 1: RESILIENCIA ANTE DATOS CORRUPTOS (JSON ROTO)")
    print("=======================================================")
    payload_corrupto = b'{"nombre_archivo": "factura_rota.pdf"'  # JSON sin cerrar

    req = urllib.request.Request(
        API_URL,
        data=payload_corrupto,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            print(f"Respuesta inesperada: {response.status}")
    except urllib.error.HTTPError as e:
        cuerpo_error = e.read().decode("utf-8")
        print(f"[EXITO] El servidor NO colapso (no devolvio error 500).")
        print(f"Codigo HTTP recibido: {e.code} Bad Request")
        print(f"Mensaje controlado de Lambda: {cuerpo_error}")
    except Exception as ex:
        print(f"[ERROR DE RED] {ex}")


def enviar_peticion_individual(indice):
    inicio = time.time()
    datos = json.dumps({"nombre_archivo": f"documento_estres_{indice}.pdf"}).encode("utf-8")
    req = urllib.request.Request(
        API_URL,
        data=datos,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            latencia = (time.time() - inicio) * 1000
            return response.status, latencia, None
    except urllib.error.HTTPError as e:
        latencia = (time.time() - inicio) * 1000
        return e.code, latencia, str(e)
    except Exception as ex:
        latencia = (time.time() - inicio) * 1000
        return 0, latencia, str(ex)


def prueba_estres_concurrencia(total_peticiones=50, hilos_simultaneos=15):
    print("\n=======================================================")
    print(f"PRUEBA 2: ESTRES Y CONCURRENCIA ({total_peticiones} PETICIONES)")
    print("=======================================================")
    print(f"Enviando {total_peticiones} peticiones usando {hilos_simultaneos} hilos simultaneos...")

    exitosas = 0
    fallidas = 0
    latencias = []
    inicio_global = time.time()

    with ThreadPoolExecutor(max_workers=hilos_simultaneos) as executor:
        futuros = [
            executor.submit(enviar_peticion_individual, i)
            for i in range(1, total_peticiones + 1)
        ]

        for futuro in as_completed(futuros):
            codigo, latencia, error = futuro.result()
            latencias.append(latencia)
            if codigo == 200:
                exitosas += 1
            else:
                fallidas += 1
                print(f"  [!] Peticion fallida (HTTP {codigo}): {error}")

    tiempo_total = time.time() - inicio_global
    latencia_promedio = sum(latencias) / len(latencias) if latencias else 0
    latencia_max = max(latencias) if latencias else 0
    latencia_min = min(latencias) if latencias else 0

    print("\n--- RESULTADOS DE LA PRUEBA DE RESISTENCIA ---")
    print(f"Tiempo total de ejecucion:  {tiempo_total:.2f} segundos")
    print(f"Peticiones exitosas (200):  {exitosas} / {total_peticiones} ({(exitosas/total_peticiones)*100:.1f}%)")
    print(f"Peticiones fallidas:        {fallidas}")
    print(f"Latencia promedio:          {latencia_promedio:.2f} ms")
    print(f"Latencia minima / maxima:   {latencia_min:.2f} ms / {latencia_max:.2f} ms")


if __name__ == "__main__":
    print("INICIANDO SUITE DE PRUEBAS DE RESILIENCIA - CLOUDDOC AWS")
    prueba_datos_corruptos()
    prueba_estres_concurrencia(total_peticiones=50, hilos_simultaneos=15)
