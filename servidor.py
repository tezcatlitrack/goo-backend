from flask import Flask, jsonify, request
from flask_cors import CORS
import requests
import random
import os
from datetime import datetime

app = Flask(__name__)
CORS(app)

FIREBASE_URL = "https://goo-base-datos-default-rtdb.firebaseio.com"

# Memoria del viaje con ID único
viaje_actual = {
    "id": "",
    "estado": "inactivo",
    "pasajero": "",
    "origen": "",
    "destino": "",
    "conductor": "",
    "precio_total": 0,
    "ganancia_neta": 0,
    "metodo_pago": "efectivo",
    "pin": ""
}

# Memoria de tu ubicación en tiempo real
conductor_actual = {
    "lat": 19.4326, 
    "lon": -99.1332
}

def obtener_distancia_km(lon_origen, lat_origen, lon_destino, lat_destino):
    url = f"http://router.project-osrm.org/route/v1/driving/{lon_origen},{lat_origen};{lon_destino},{lat_destino}?overview=false"
    try:
        respuesta = requests.get(url)
        datos = respuesta.json()
        if datos.get("code") == "Ok":
            distancia_metros = datos["routes"][0]["distance"]
            return distancia_metros / 1000 
    except Exception as e:
        print(f"Error calculando ruta: {e}")
    return 0.0

@app.route('/cotizar_viaje', methods=['POST'])
def cotizar_viaje():
    datos = request.get_json()
    lon_pasajero = datos.get("lon_pasajero", -99.1332)
    lat_pasajero = datos.get("lat_pasajero", 19.4326)
    lon_destino = datos.get("lon_destino", -99.1452)
    lat_destino = datos.get("lat_destino", 19.4426)
    
    lon_conductor = conductor_actual["lon"]
    lat_conductor = conductor_actual["lat"]

    distancia_a = obtener_distancia_km(lon_conductor, lat_conductor, lon_pasajero, lat_pasajero)
    distancia_b = obtener_distancia_km(lon_pasajero, lat_pasajero, lon_destino, lat_destino)
    
    distancia_total = distancia_a + distancia_b
    
    tarifa_base = 15.00
    precio_por_km = 8.50 
    precio_bruto = tarifa_base + (distancia_total * precio_por_km)
    
    # Retención de impuestos aplicable a plataformas en México
    porcentaje_retencion = 0.101 
    impuestos_retenidos = precio_bruto * porcentaje_retencion
    ganancia_conductor = precio_bruto - impuestos_retenidos
    
    return jsonify({
        "distancia_total_km": round(distancia_total, 2),
        "precio_estimado": round(precio_bruto, 2),
        "ganancia_neta": round(ganancia_conductor, 2),
        "impuestos": round(impuestos_retenidos, 2)
    })

@app.route('/pedir_viaje', methods=['POST'])
def pedir_viaje():
    global viaje_actual
    datos = request.get_json()
    
    # Generamos un ID único basado en la fecha y hora
    id_viaje = "viaje_" + str(int(datetime.now().timestamp()))
    
    viaje_actual["id"] = id_viaje
    viaje_actual["estado"] = "buscando"
    viaje_actual["pasajero"] = datos.get("nombre_pasajero", "Usuaria GOO")
    viaje_actual["origen"] = datos.get("origen", "Ubicación GPS")
    viaje_actual["destino"] = datos.get("destino", "Destino")
    viaje_actual["conductor"] = ""
    viaje_actual["precio_total"] = datos.get("precio_acordado", 0)
    viaje_actual["ganancia_neta"] = datos.get("ganancia_neta", 0)
    viaje_actual["metodo_pago"] = datos.get("metodo_pago", "efectivo")
    viaje_actual["pin"] = str(random.randint(1000, 9999))
    
    # RESPALDO INMEDIATO: Guardamos en la carpeta de 'viajes_activos'
    try:
        requests.put(f"{FIREBASE_URL}/viajes_activos/{id_viaje}.json", json=viaje_actual)
    except Exception as e:
        print("Error en Firebase:", e)
        
    return jsonify({"mensaje": "Viaje solicitado y respaldado."})

@app.route('/revisar_radar', methods=['GET'])
def revisar_radar():
    lat = request.args.get('lat')
    lon = request.args.get('lon')
    
    if lat and lon:
        conductor_actual["lat"] = float(lat)
        conductor_actual["lon"] = float(lon)

    if viaje_actual["estado"] == "buscando":
        return jsonify({
            "alerta": True,
            "viaje": {
                "pasajero": viaje_actual["pasajero"],
                "origen": viaje_actual["origen"],
                "destino": viaje_actual["destino"],
                "precio": viaje_actual["precio_total"],
                "ganancia_neta": viaje_actual["ganancia_neta"],
                "metodo_pago": viaje_actual["metodo_pago"]
            }
        })
    else:
        return jsonify({"alerta": False, "mensaje": "No hay viajes"})

@app.route('/aceptar_viaje', methods=['POST'])
def aceptar_viaje():
    global viaje_actual
    if viaje_actual["estado"] == "buscando":
        viaje_actual["estado"] = "aceptado"
        viaje_actual["conductor"] = "Trackman" 
        
        # ACTUALIZAMOS EL RESPALDO: El viaje ya tiene conductor
        try:
            requests.patch(f"{FIREBASE_URL}/viajes_activos/{viaje_actual['id']}.json", 
                         json={"estado": "aceptado", "conductor": "Trackman"})
        except Exception as e:
            pass
            
        return jsonify({"mensaje": "¡Viaje aceptado!"})
    return jsonify({"mensaje": "El viaje ya no está disponible."}), 400

@app.route('/conductor_llegado', methods=['POST'])
def conductor_llegado():
    global viaje_actual
    if viaje_actual["estado"] == "aceptado":
        viaje_actual["estado"] = "afuera"
        
        try:
            requests.patch(f"{FIREBASE_URL}/viajes_activos/{viaje_actual['id']}.json", 
                         json={"estado": "afuera"})
        except Exception as e:
            pass
            
        return jsonify({"mensaje": "Señal enviada al pasajero."})
    return jsonify({"mensaje": "No puedes hacer esto ahora."}), 400

@app.route('/estado_viaje', methods=['GET'])
def estado_viaje():
    return jsonify({
        "estado": viaje_actual["estado"],
        "conductor": viaje_actual["conductor"],
        "pin": viaje_actual["pin"],
        "metodo_pago": viaje_actual["metodo_pago"],
        "precio_total": viaje_actual["precio_total"], 
        "ganancia_neta": viaje_actual["ganancia_neta"] 
    })

@app.route('/terminar_viaje', methods=['POST'])
def terminar_viaje():
    global viaje_actual
    
    if viaje_actual["estado"] != "inactivo" and viaje_actual["id"] != "":
        id_viaje = viaje_actual["id"]
        precio_bruto = viaje_actual["precio_total"]
        impuestos_mx = round(precio_bruto * 0.101, 2)
        
        # 1. Armamos el registro financiero impecable
        registro_finanzas = {
            "fecha": str(datetime.now()),
            "conductor": viaje_actual["conductor"],
            "metodo_pago": viaje_actual["metodo_pago"],
            "precio_bruto": precio_bruto,
            "impuestos_retenidos": impuestos_mx,
            "ganancia_neta": viaje_actual["ganancia_neta"]
        }
        
        try:
            # 2. ARCHIVO PERMANENTE: Movemos el viaje al historial y a finanzas
            requests.put(f"{FIREBASE_URL}/historial_viajes/{id_viaje}.json", json=viaje_actual)
            requests.put(f"{FIREBASE_URL}/finanzas/{id_viaje}.json", json=registro_finanzas)
            
            # 3. LIMPIEZA: Borramos el viaje de la carpeta de activos
            requests.delete(f"{FIREBASE_URL}/viajes_activos/{id_viaje}.json")
            print(f"💾 Viaje {id_viaje} archivado correctamente.")
        except Exception as e:
            print("Error al archivar en Firebase:", e)

    # Reiniciamos la memoria para el siguiente cliente
    viaje_actual = {
        "id": "",
        "estado": "inactivo",
        "pasajero": "",
        "origen": "",
        "destino": "",
        "conductor": "",
        "precio_total": 0,
        "ganancia_neta": 0,
        "metodo_pago": "efectivo",
        "pin": ""
    }
    return jsonify({"mensaje": "Viaje finalizado."})

@app.route('/viaje/<pin_viaje>', methods=['GET'])
def rastrear_viaje(pin_viaje):
    if viaje_actual["estado"] == "inactivo" or viaje_actual["pin"] != pin_viaje:
        return "<h1>Este viaje ha terminado o el enlace es inválido.</h1>", 404

    html_mapa = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Rastreo GOO Moto</title>
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
        <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
        <style>
            body {{ margin: 0; padding: 0; font-family: Arial, sans-serif; }}
            #mapa {{ height: 70vh; width: 100vw; }}
            .info-panel {{ padding: 20px; background: black; color: white; height: 30vh; }}
            .conductor {{ font-size: 24px; font-weight: bold; color: #00FFCC; }}
            .placas {{ font-size: 18px; color: #AAAAAA; margin-top: 5px; }}
        </style>
    </head>
    <body>
        <div id="mapa"></div>
        <div class="info-panel">
            <div>VIAJE SEGURO EN CURSO</div>
            <div class="conductor">Conductor: {viaje_actual["conductor"]}</div>
            <div class="placas">Moto GOO | Placas: GOO-123</div>
            <p>La ubicación se actualiza en vivo cada 3 segundos.</p>
        </div>
        <script>
            var map = L.map('mapa').setView([{conductor_actual["lat"]}, {conductor_actual["lon"]}], 16);
            L.tileLayer('https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png').addTo(map);
            
            var motoIcon = L.icon({{
                iconUrl: 'https://cdn-icons-png.flaticon.com/512/3753/3753229.png', 
                iconSize: [40, 40]
            }});
            var marker = L.marker([{conductor_actual["lat"]}, {conductor_actual["lon"]}], {{icon: motoIcon}}).addTo(map);

            setInterval(function() {{
                location.reload();
            }}, 3000);
        </script>
    </body>
    </html>
    """
    return html_mapa

if __name__ == '__main__':
    puerto = int(os.environ.get("PORT", 5000))
    print(f"🚀 Centro de Mando GPS encendido en el puerto {puerto}...")
    app.run(host='0.0.0.0', port=puerto)