from pymodbus.client import ModbusTcpClient
import paho.mqtt.client as mqtt
from http.server import BaseHTTPRequestHandler, HTTPServer
from datetime import datetime
import csv
import os
import time
import json
import threading

# ==========================================
# CONFIGURACION MODBUS (S7-1500)
# ==========================================
PLC_IP = "192.168.1.1"
PLC_PORT = 502
SLAVE_ID = 1

modbus_client = ModbusTcpClient(host=PLC_IP, port=PLC_PORT, timeout=3)
modbus_lock = threading.Lock()

# ==========================================
# CONFIGURACION THINGSBOARD CLOUD
# ==========================================
THINGSBOARD_HOST = "thingsboard.cloud"
# Reemplaza con el Access Token de tu Device en ThingsBoard Cloud
ACCESS_TOKEN = "<TU_ACCESS_TOKEN_THINGSBOARD>"
MQTT_PORT = 1883
CSV_PATH = "/home/root/historial_variador.csv"
HTTP_PORT = 8080

last_run_state = None
last_dir_state = None
internet_connected = None
csv_lock = threading.Lock()


def ensure_csv():
    if not os.path.exists(CSV_PATH):
        with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(["Fecha y Hora", "Evento", "Frecuencia Real (Hz)", "Consigna (Hz)", "Sentido"])


def write_csv_row(evento, freq_str, cons_str, sentido_str):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with csv_lock:
        ensure_csv()
        with open(CSV_PATH, "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow([ts, evento, freq_str, cons_str, sentido_str])
    print(f"[CSV] {ts} | {evento} | {freq_str} | {sentido_str}")


def log_event_if_changed(run, izq, freq_real, consigna):
    global last_run_state, last_dir_state
    if last_run_state is None:
        last_run_state = run
        last_dir_state = izq
        return

    evento = None
    if run != last_run_state:
        evento = "ENCENDIDO" if run else "APAGADO"
    elif izq != last_dir_state:
        evento = "CAMBIO_SENTIDO"

    last_run_state = run
    last_dir_state = izq

    if evento:
        sentido = "IZQUIERDA" if izq else "DERECHA"
        write_csv_row(evento, f"{freq_real:.1f}", f"{consigna:.1f}", sentido)


class LogHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/csv":
            with csv_lock:
                ensure_csv()
                with open(CSV_PATH, "rb") as f:
                    data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", "attachment; filename=historial_variador.csv")
            self.end_headers()
            self.wfile.write(data)
            return

        rows_html = ""
        with csv_lock:
            ensure_csv()
            with open(CSV_PATH, "r", encoding="utf-8") as f:
                rows = list(csv.reader(f))[1:]
        for r in reversed(rows[-100:]):
            rows_html += "<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>"

        html = (
            "<html><head><meta charset='utf-8'><title>Historial IOT2040</title>"
            "<style>body{font-family:sans-serif;background:#0b1120;color:#f3f4f6;padding:20px}"
            "table{width:100%;border-collapse:collapse}th,td{padding:8px;border-bottom:1px solid #1f2937;text-align:left}"
            "a{display:inline-block;padding:10px 16px;background:#2563eb;color:#fff;text-decoration:none;border-radius:8px;margin-bottom:14px}</style>"
            "</head><body><h2>Historial Local IOT2040 (Sin Internet)</h2>"
            "<a href='/csv'>Descargar CSV (Excel)</a>"
            "<table><tr><th>Fecha y Hora</th><th>Evento</th><th>Frecuencia Real</th><th>Consigna</th><th>Sentido</th></tr>"
            + rows_html + "</table></body></html>"
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(html)

    def log_message(self, format, *args):
        pass


def start_http_server():
    ensure_csv()
    HTTPServer(("0.0.0.0", HTTP_PORT), LogHandler).serve_forever()


def read_plc_data():
    with modbus_lock:
        try:
            if not modbus_client.connect():
                print("[Modbus] No se pudo conectar a " + PLC_IP)
                return None
            rr = modbus_client.read_holding_registers(address=0, count=10, slave=SLAVE_ID)
            if rr.isError():
                print(f"[Modbus] Error leyendo registros: {rr}")
                return None
            return rr.registers
        except Exception as e:
            print(f"[Modbus] Excepcion en lectura: {e}")
            return None
        finally:
            modbus_client.close()


def write_register_safe(addr, val):
    with modbus_lock:
        try:
            if not modbus_client.connect():
                print("[Modbus] No se pudo conectar para escribir.")
                return False
            wr = modbus_client.write_register(address=addr, value=val, slave=SLAVE_ID)
            if wr.isError():
                print(f"[Modbus] Error escribiendo HR[{addr}]={val}: {wr}")
                return False
            return True
        except Exception as e:
            print(f"[Modbus] Excepcion en escritura: {e}")
            return False
        finally:
            modbus_client.close()


def on_connect(client, userdata, flags, rc):
    global internet_connected
    print(f"[MQTT] Conectado a {THINGSBOARD_HOST} (rc={rc})")
    client.subscribe("v1/devices/me/rpc/request/+")
    if rc == 0 and internet_connected is not True:
        internet_connected = True
        write_csv_row("INTERNET_CONECTADO", "-", "-", "-")


def on_disconnect(client, userdata, rc):
    global internet_connected
    if internet_connected is not False:
        internet_connected = False
        write_csv_row("INTERNET_DESCONECTADO", "-", "-", f"rc={rc}")
    print(f"[MQTT] Desconectado (rc={rc})")


def on_message(client, userdata, msg):
    try:
        req_id = msg.topic.split("/")[-1]
        payload = json.loads(msg.payload.decode())
        method = payload.get("method", "")
        params = payload.get("params")
        ok = False

        if method == "start":
            ok = write_register_safe(0, 1)
        elif method == "stop":
            ok = write_register_safe(1, 1)
        elif method in ("izquierda", "izq"):
            ok = write_register_safe(2, 1)
        elif method in ("derecha", "der"):
            ok = write_register_safe(3, 1)
        elif method == "set_sentido":
            is_izq = str(params).lower() in ("true", "1", "izq", "izquierda")
            ok = write_register_safe(2 if is_izq else 3, 1)
        elif method in ("set_consigna", "consigna"):
            hz = float(params)
            hz = max(0.0, min(60.0, hz))
            ok = write_register_safe(4, int(round(hz * 10.0)))

        print(f"[RPC] {method}({params}) -> {'OK' if ok else 'FAIL'}")
        client.publish(f"v1/devices/me/rpc/response/{req_id}", json.dumps({"success": ok}))
    except Exception as e:
        print(f"[RPC] Error procesando mensaje: {e}")


mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1)
mqtt_client.username_pw_set(ACCESS_TOKEN)
mqtt_client.on_connect = on_connect
mqtt_client.on_disconnect = on_disconnect
mqtt_client.on_message = on_message
mqtt_client.reconnect_delay_set(min_delay=2, max_delay=30)

print(f"Conectando a ThingsBoard Cloud ({THINGSBOARD_HOST})...")
threading.Thread(target=start_http_server, daemon=True).start()
print(f"[HTTP] Visor local activo en puerto {HTTP_PORT} (/ y /csv)")
mqtt_client.connect_async(THINGSBOARD_HOST, MQTT_PORT, 60)
mqtt_client.loop_start()

try:
    while True:
        regs = read_plc_data()
        if regs and len(regs) >= 10:
            run_b = bool(regs[5])
            izq_b = bool(regs[7])
            freq_r = round(regs[8] / 10.0, 1)
            cons_r = round(regs[9] / 10.0, 1)
            log_event_if_changed(run_b, izq_b, freq_r, cons_r)
            telemetry = {
                "estado_run": run_b,
                "estado_detenido": bool(regs[6]),
                "sentido_izq": izq_b,
                "sentido": "IZQUIERDA" if izq_b else "DERECHA",
                "frecuencia_real": freq_r,
                "consigna_activa": cons_r,
            }
            mqtt_client.publish("v1/devices/me/telemetry", json.dumps(telemetry))
            print(f"Tx -> {telemetry}")
        else:
            print("[!] Esperando respuesta Modbus de 192.168.1.1...")
        time.sleep(2)
except KeyboardInterrupt:
    print("\nDeteniendo...")
finally:
    mqtt_client.loop_stop()
    mqtt_client.disconnect()
    modbus_client.close()
