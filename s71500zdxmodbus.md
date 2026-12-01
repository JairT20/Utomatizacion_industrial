# PLC Maestro y Pasarela Modbus TCP — S7-1500 (`s71500zdxmodbus`)

Documentación técnica del proyecto TIA Portal V16 **`s71500zdxmodbus.ap16`** (`PLC_1`), que actúa como **PLC Maestro** en la red industrial, pasarela S7 (`PUT`/`GET`) hacia el S7-1200 (`PLC_Esclavo`), y **Servidor Modbus TCP** hacia el gateway **SIMATIC IOT2040** para la integración con **ThingsBoard Cloud** y el Gemelo Digital web (`index.html`).

---

## 1. Rol en la arquitectura y segmentación de red

El S7-1500 separa físicamente la red de control de planta de la red IoT mediante sus dos interfaces Ethernet:

| Interfaz | Red | Dirección IP | Hardware ID | Equipos conectados | Protocolo |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `X1` | Red Industrial | `192.168.0.x/24` | — | `PLC_Esclavo` (S7-1200), HMI Comfort 700, SCALANCE W774-1 (`192.168.0.50`) | PROFINET / Comunicación S7 (`PUT`/`GET`, conexión `W#16#100`) |
| `X2` | Red IoT | `192.168.1.1/24` | `72` | SIMATIC IOT2040 `eth0` (`192.168.1.100/24`) | Modbus TCP (Servidor en puerto `502`) |

---

## 2. Bloques de programa en TIA Portal V16

### 2.1 `Main` (`OB1`)
Ejecuta de forma cíclica las 6 etapas de coordinación y pasarela:

1. **Bloque `GET` (Segmento 1 — Telemetría desde S7-1200):**
   - Lee cada segundo (`!Clock_1Hz` y `!M_DISPARO_PUT`) **10 bytes** desde `P#DB1.DBX6.0 BYTE 10` (`COM_REMOTO` del S7-1200) hacia `DB_COM_1200`.
   - Variables recibidas: `ESTADO_RUN`, `ESTADO_DETENIDO`, `ESTADO_SENTIDO`, `FRECUENCIA_REAL` y `CONSIGNA_ACTIVA`.
2. **Bloque `PUT` (Segmento 2 — Comandos hacia S7-1200):**
   - Escribe **6 bytes** en `P#DB1.DBX0.0 BYTE 6` (`COM_REMOTO` del S7-1200) **únicamente por evento**: cuando ocurre un flanco de comando o un cambio de consigna (`M_DISPARO_PUT`).
   - Variables enviadas: `CMD_START`, `CMD_STOP`, `CMD_IZQ`, `CMD_DER` y `CONSIGNA_REMOTA`.
3. **Detección de eventos HMI / IoT:**
   - Monitorea cambios provenientes de la HMI Comfort 700 o de `FB_PUENTE_MODBUS` y activa `M_DISPARO_PUT`.
4. **Auto-reset y limpieza de comandos:**
   - Resetea `M_DISPARO_PUT` y limpia los bits de comando en `DB_COM_1200` tras completar el envío.
5. **Llamada a `MB_SERVER`:**
   - Expone los Holding Registers en el puerto `502` sobre la interfaz `X2` usando `DB_MODBUS.CONEXION`.
   - Parámetros de conexión (`TCON_IP_v4`): `InterfaceId = 72`, `ID = 1`, `ConnectionType = 16#0B`, `LocalPort = 502`.
6. **Llamada a `FB_PUENTE_MODBUS` (`FB1`):**
   - Sincroniza `DB_MODBUS.HR[0..9]` con `DB_COM_1200`.

### 2.2 Bloques de datos y función puente
- **`DB_COM_1200` (`DB1`, `MemoryLayout = Standard`):** Espejo exacto de `COM_REMOTO` (`DB1`) del S7-1200. Requiere acceso optimizado desactivado y *"Permitir acceso vía comunicación PUT/GET"* habilitado en el PLC.
- **`DB_MODBUS` (`DB4`, `MemoryLayout = Standard`):** Contiene el arreglo `HR[0..9]` (`Array[0..9] of Int/Word`) y la estructura `CONEXION` (`TCON_IP_v4`).
- **`FB_PUENTE_MODBUS` (`FB1`, lenguaje SCL):** Traductor bidireccional entre los registros Modbus y los tags tipados de `DB_COM_1200`.

---

## 3. Mapa de registros Modbus (`DB_MODBUS.HR[0..9]`)

El cliente Modbus del IOT2040 (`SLAVE_ID = 1`) lee los 10 registros (`address=0, count=10`) cada `2 s` y escribe en `HR[0..4]` bajo demanda (comandos RPC):

| Registro | Sentido | Variable / Significado | Lógica en `FB_PUENTE_MODBUS` (SCL) |
| :--- | :--- | :--- | :--- |
| `HR[0]` | IOT2040 → S7-1500 | `CMD_START` | Si `HR[0] <> 0` → `DB_COM_1200.CMD_START := TRUE` y limpia `HR[0] := 0`. |
| `HR[1]` | IOT2040 → S7-1500 | `CMD_STOP` | Si `HR[1] <> 0` → `DB_COM_1200.CMD_STOP := TRUE` y limpia `HR[1] := 0`. |
| `HR[2]` | IOT2040 → S7-1500 | `CMD_IZQ` | Si `HR[2] <> 0` → `DB_COM_1200.CMD_IZQ := TRUE` y limpia `HR[2] := 0`. |
| `HR[3]` | IOT2040 → S7-1500 | `CMD_DER` | Si `HR[3] <> 0` → `DB_COM_1200.CMD_DER := TRUE` y limpia `HR[3] := 0`. |
| `HR[4]` | IOT2040 → S7-1500 | `CONSIGNA_REMOTA` (`× 10`) | Si cambia (`<> #last_hr4`) → divide `/ 10.0` y limita al rango `0.0..60.0 Hz`. |
| `HR[5]` | S7-1500 → IOT2040 | `ESTADO_RUN` (`0` / `1`) | `BOOL_TO_INT(DB_COM_1200.ESTADO_RUN)` |
| `HR[6]` | S7-1500 → IOT2040 | `ESTADO_DETENIDO` (`0` / `1`) | `BOOL_TO_INT(DB_COM_1200.ESTADO_DETENIDO)` |
| `HR[7]` | S7-1500 → IOT2040 | `ESTADO_SENTIDO` (`0` / `1`) | `BOOL_TO_INT(DB_COM_1200.ESTADO_SENTIDO)` (`0` = Derecha, `1` = Izquierda) |
| `HR[8]` | S7-1500 → IOT2040 | `FRECUENCIA_REAL` (`× 10`) | `REAL_TO_INT(DB_COM_1200.FRECUENCIA_REAL * 10.0)` |
| `HR[9]` | S7-1500 → IOT2040 | `CONSIGNA_ACTIVA` (`× 10`) | `REAL_TO_INT(DB_COM_1200.CONSIGNA_ACTIVA * 10.0)` |

---

## 4. Integración Edge (SIMATIC IOT2040) y Nube (ThingsBoard)

El S7-1500 se comunica directamente con el script `puente_cloud.py` corriendo en el **SIMATIC IOT2040** (`eth0`: `192.168.1.100`, `eth1`: DHCP vía puente Wi-Fi **SCALANCE W774-1** en `192.168.0.50`):

### 4.1 Telemetría MQTT hacia ThingsBoard Cloud
- **Broker:** `thingsboard.cloud:1883` (tópico `v1/devices/me/telemetry`, cada `2 s`).
- **Payload JSON publicado:**
  ```json
  {
    "estado_run": true,
    "estado_detenido": false,
    "sentido_izq": false,
    "sentido": "DERECHA",
    "frecuencia_real": 45.0,
    "consigna_activa": 45.0
  }
  ```

### 4.2 Órdenes RPC desde ThingsBoard / Panel Web (`index.html`)
El gateway se suscribe a `v1/devices/me/rpc/request/+` y traduce cada método a una escritura Modbus sobre `192.168.1.1:502`:
- `start` → escribe `1` en `HR[0]`
- `stop` → escribe `1` en `HR[1]`
- `izquierda` / `izq` → escribe `1` en `HR[2]`
- `derecha` / `der` → escribe `1` en `HR[3]`
- `set_sentido` → escribe `1` en `HR[2]` (izquierda) o `HR[3]` (derecha)
- `set_consigna` / `consigna` → acota `0.0..60.0 Hz` y escribe `int(round(hz * 10.0))` en `HR[4]`

### 4.3 Resiliencia local (Edge Logging sin Internet)
El IOT2040 mantiene un servidor HTTP local en el puerto `8080` (`/` visor HTML y `/csv` descarga) respaldado por `/home/root/historial_variador.csv`, registrando automáticamente eventos de `ENCENDIDO`, `APAGADO`, `CAMBIO_SENTIDO`, `INTERNET_CONECTADO` e `INTERNET_DESCONECTADO`.
