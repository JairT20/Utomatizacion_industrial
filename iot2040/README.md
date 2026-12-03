# Gateway SIMATIC IOT2040 + SCALANCE W774-1

Este directorio contiene la configuración de red, el script puente en Python y el servicio de arranque automático para el **SIMATIC IOT2040** (Yocto Linux), junto con la guía paso a paso para configurar el **SCALANCE W774-1** (familia W700).

## 1. Arquitectura de Red del IOT2040

El IOT2040 actúa como pasarela física entre dos redes completamente separadas:

| Puerto físico | Interfaz Linux | Modo | IP | Conectado a |
|---|---|---|---|---|
| **X1P1** (izquierda) | `eth0` | Estática | `192.168.1.100 / 24` | Switch industrial / S7-1500 `X2` (`192.168.1.1`) |
| **X2P1** (derecha) | `eth1` | DHCP | Dinámica (asignada por router) | **SCALANCE W774-1** (modo Client Wi-Fi) |

> **¿Por qué sin gateway en `eth0`?**  
> Si `eth0` tuviera puerta de enlace, Linux intentaría salir a Internet por la red de planta. Al dejar `eth0` solo con IP/máscara y `eth1` por DHCP, todo el tráfico hacia `thingsboard.cloud` sale automáticamente por `eth1` (SCALANCE W774-1).

---

## 2. Configuración del SCALANCE W774-1 (W700) Paso a Paso

El SCALANCE W774-1 conecta el puerto Ethernet `eth1` del IOT2040 a tu red Wi-Fi (router o hotspot) para darle salida a Internet.

### 2.1 Primer acceso al panel web (WBM)
1. Conecta un cable Ethernet desde tu PC directo a un puerto LAN del SCALANCE W774-1.
2. En Windows, asigna temporalmente una IP estática a tu tarjeta de red Ethernet en la misma subred del equipo:
   * IP: `192.168.0.10` (o `192.168.1.10` según la IP de fábrica/actual del equipo)
   * Máscara: `255.255.255.0`
3. Abre el navegador e ingresa a `https://192.168.0.50` (o la IP de gestión del equipo; acepta el certificado autofirmado).
4. Inicia sesión (usuario por defecto en equipos nuevos Siemens: `admin` / `admin` o las credenciales configuradas).

### 2.2 Cambiar a modo Cliente Wi-Fi (`Client`)
1. Ve al menú **Interfaces → WLAN → Basic** (o **WLAN → Client**):
   * **Mode:** selecciona **`Client`** (por defecto viene en *Access Point*).
   * **Transmission Standard / Radio:** selecciona **`802.11n`** (banda **2.4 GHz**).
2. Ve a **Interfaces → WLAN → Client** (lista de redes / SSID):
   * Ingresa el **SSID** exacto de tu red Wi-Fi / hotspot.
   * **MAC Mode:** selecciona **`Automatic`** *(fundamental: permite que el router Wi-Fi entregue una IP por DHCP directamente al `eth1` del IOT2040 que está detrás del SCALANCE)*.
3. Ve a **Security → WLAN → Client**:
   * **Authentication / Encryption:** **`WPA2-PSK`** (AES).
   * Ingresa la **contraseña** de tu red Wi-Fi.
4. Haz clic en **Set Values** y guarda la configuración permanente (**Save**).
5. Desconecta tu PC y conecta un cable Ethernet desde el SCALANCE W774-1 al puerto **X2P1 (`eth1`)** del SIMATIC IOT2040.

![Arquitectura Interna y Flujo de Código del IOT2040](../docs/diagrama_iot2040_puente.svg)

> **Tip si cambias de red Wi-Fi:** Como el SCALANCE W774-1 guarda un SSID y clave fijos, si cambias de ubicación o de router solo debes entrar a su WBM (`192.168.0.50`) y actualizar el SSID y contraseña (o usar un hotspot en el celular con el mismo SSID y contraseña).

### 2.3 Cómo conectarse al IOT2040 por Wi-Fi (sin cables)
Como el SCALANCE (`MAC Mode: Automatic`) pasa el DHCP del router Wi-Fi al puerto `eth1` del IOT2040, tu PC y el IOT2040 quedan en la misma red Wi-Fi:
1. Busca la IP asignada a `iot2000` en tu router/hotspot (o ejecútalo una vez por cable: `ip a show eth1`).
2. Desde tu PC en el mismo Wi-Fi:
   * **SSH:** `ssh root@<IP_DE_ETH1>`
   * **Visor local de historial:** `http://<IP_DE_ETH1>:8080/` (y `/csv`).

---

## 3. Instalación en el IOT2040

Conéctate por SSH al IOT2040 desde tu PC (conectado en la subred `192.168.1.x`):

```bash
ssh root@192.168.1.100
```

### 3.1 Instalar dependencias Python

```bash
pip3 install pymodbus==3.6.9 paho-mqtt
```

*(Si usas una versión distinta de `pymodbus`, verifica que `ModbusTcpClient` acepte `slave=SLAVE_ID` o ajústalo a `unit=` en versiones antiguas).*

### 3.2 Configurar interfaces de red

Copia [interfaces](./interfaces) a `/etc/network/interfaces` en el IOT2040 y reinicia la red:

```bash
/etc/init.d/networking restart
```

Verifica que `eth0` tenga `192.168.1.100` y `eth1` reciba IP por DHCP (`ifconfig` o `ip a`).

### 3.3 Configurar y copiar `puente_cloud.py`

1. Edita `ACCESS_TOKEN = "<TU_ACCESS_TOKEN_THINGSBOARD>"` en [puente_cloud.py](./puente_cloud.py) con el token de tu Device en **ThingsBoard Cloud**.
2. Sube el archivo a `/home/root/puente_cloud.py` en el IOT2040 (con `scp` o `WinSCP`).
3. Prueba manualmente:

```bash
python3 /home/root/puente_cloud.py
```

Deberías ver mensajes `Tx -> {'estado_run': ...}` cada 2 segundos.

### 3.4 Activar arranque automático (`SysVinit`)

Copia [puente.init](./puente.init) a `/etc/init.d/puente` y ejecútalo al iniciar el sistema:

```bash
chmod +x /etc/init.d/puente
update-rc.d puente defaults 99
/etc/init.d/puente start
```

Para revisar los logs en tiempo real:

```bash
tail -f /tmp/puente.log
```

---

## 4. Visor Local de Historial (Sin Internet)

Incluso si se cae el Wi-Fi o ThingsBoard, `puente_cloud.py` guarda cada cambio de estado (`ENCENDIDO`, `APAGADO`, `CAMBIO_SENTIDO`, `INTERNET_CONECTADO`, `INTERNET_DESCONECTADO`) en `/home/root/historial_variador.csv` y levanta un servidor HTTP en el puerto `8080`:

- **Tabla web local:** `http://192.168.1.100:8080/`
- **Descarga CSV (Excel):** `http://192.168.1.100:8080/csv`

---

## 5. Mapa de Registros Modbus TCP (`192.168.1.1:502`)

| Holding Register | Dirección | Función | Formato |
|---|---|---|---|
| `HR[0]` | Escritura (RPC `start`) | Pulso Marcha | `1` |
| `HR[1]` | Escritura (RPC `stop`) | Pulso Parada | `1` |
| `HR[2]` | Escritura (RPC `izquierda` / `set_sentido`) | Pulso Izquierda | `1` |
| `HR[3]` | Escritura (RPC `derecha` / `set_sentido`) | Pulso Derecha | `1` |
| `HR[4]` | Escritura (RPC `set_consigna`) | Consigna Hz | `Hz * 10` (`0..600`) |
| `HR[5]` | Lectura | Estado Run | `0` o `1` |
| `HR[6]` | Lectura | Estado Detenido | `0` o `1` |
| `HR[7]` | Lectura | Sentido Izquierda | `0` o `1` |
| `HR[8]` | Lectura | Frecuencia Real | `Hz * 10` |
| `HR[9]` | Lectura | Consigna Activa | `Hz * 10` |
