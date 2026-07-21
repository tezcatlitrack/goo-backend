from flask import Flask, jsonify, request
from flask_cors import CORS
import requests
import random

app = Flask(__name__)
CORS(app)

# Memoria del viaje
viaje_actual = {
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

# NUEVO: Memoria de tu ubicación en tiempo real
conductor_actual = {
    "lat": 19.4326, # Coordenada inicial por defecto (Zócalo CDMX)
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
    
    # LA MAGIA: Ya no simulamos, usamos tu antena GPS real
    lon_conductor = conductor_actual["lon"]
    lat_conductor = conductor_actual["lat"]

    distancia_a = obtener_distancia_km(lon_conductor, lat_conductor, lon_pasajero, lat_pasajero)
    distancia_b = obtener_distancia_km(lon_pasajero, lat_pasajero, lon_destino, lat_destino)
    
    distancia_total = distancia_a + distancia_b
    
    tarifa_base = 15.00
    precio_por_km = 8.50 
    precio_bruto = tarifa_base + (distancia_total * precio_por_km)
    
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
    viaje_actual["estado"] = "buscando"
    viaje_actual["pasajero"] = datos.get("nombre_pasajero", "Pasajero GOO")
    viaje_actual["origen"] = datos.get("origen", "Ubicación actual")
    viaje_actual["destino"] = datos.get("destino", "Destino")
    viaje_actual["conductor"] = ""
    viaje_actual["precio_total"] = datos.get("precio_acordado", 0)
    viaje_actual["ganancia_neta"] = datos.get("ganancia_neta", 0)
    viaje_actual["metodo_pago"] = datos.get("metodo_pago", "efectivo")
    viaje_actual["pin"] = str(random.randint(1000, 9999))
    return jsonify({"mensaje": "Viaje solicitado."})

@app.route('/revisar_radar', methods=['GET'])
def revisar_radar():
    # NUEVO: Atrapamos tus coordenadas reales cada que el radar da una vuelta
    lat = request.args.get('lat')
    lon = request.args.get('lon')
    
    if lat and lon:
        conductor_actual["lat"] = float(lat)
        conductor_actual["lon"] = float(lon)
        # print(f"📍 Satélite: Trackman está en {lat}, {lon}") # Quita el # al inicio de esta línea si quieres ver tus coordenadas en la terminal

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
        return jsonify({"mensaje": "¡Viaje aceptado!"})
    return jsonify({"mensaje": "El viaje ya no está disponible."}), 400

@app.route('/conductor_llegado', methods=['POST'])
def conductor_llegado():
    global viaje_actual
    if viaje_actual["estado"] == "aceptado":
        viaje_actual["estado"] = "afuera"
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
# NUEVO: EL MODO SEGURO (PÁGINA WEB PARA LA FAMILIA)
@app.route('/viaje/<pin_viaje>', methods=['GET'])
def rastrear_viaje(pin_viaje):
    # Si el viaje no está activo o el PIN es incorrecto, no mostramos nada
    if viaje_actual["estado"] == "inactivo" or viaje_actual["pin"] != pin_viaje:
        return "<h1>Este viaje ha terminado o el enlace es inválido.</h1>", 404

    # Generamos una página web simple con el mapa en vivo de Trackman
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
            <div class="conductor">Conductor: Trackman</div>
            <div class="placas">Moto GOO | Placas: GOO-123</div>
            <p>La ubicación se actualiza en vivo cada 3 segundos.</p>
        </div>
        <script>
            // Iniciamos el mapa
            var map = L.map('mapa').setView([{conductor_actual["lat"]}, {conductor_actual["lon"]}], 16);
            L.tileLayer('https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png').addTo(map);
            
            // Ponemos el pin de la moto
            var motoIcon = L.icon({{
                iconUrl: 'https://cdn-icons-png.flaticon.com/512/3753/3753229.png', // Iconito de moto
                iconSize: [40, 40]
            }});
            var marker = L.marker([{conductor_actual["lat"]}, {conductor_actual["lon"]}], {{icon: motoIcon}}).addTo(map);

            // Recargamos la página cada 3 segundos para mover la moto en vivo
            setInterval(function() {{
                location.reload();
            }}, 3000);
        </script>
    </body>
    </html>
    """
    return html_mapa
@app.route('/terminar_viaje', methods=['POST'])
def terminar_viaje():
    global viaje_actual
    viaje_actual = {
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

if __name__ == '__main__':
    import os
    puerto = int(os.environ.get("PORT", 5000))
    print(f"🚀 Centro de Mando GPS encendido en el puerto {puerto}...")
    app.run(host='0.0.0.0', port=puerto)