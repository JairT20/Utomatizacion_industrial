# Sistema de Control y Monitoreo IoT — Variador SINAMICS V20

Repositorio completo, manual paso a paso, diagramas vectoriales y código fuente para reproducir desde cero el sistema de control industrial y Gemelo Digital Web de un variador **Siemens SINAMICS V20** con motor trifásico, **S7-1200**, **S7-1500**, **HMIs PROFINET**, **SIMATIC IOT2040**, **SCALANCE W774-1** y **ThingsBoard Cloud**.

> **Video de demostración en funcionamiento:** [Ver en YouTube](https://youtube.com/shorts/Xe0tgU9rYy8?si=GMuuehTCLDvjlcLs)

---

## 1. Arquitectura General del Sistema

![Esquemático de Red, Protocolos y Arquitectura IIoT](./docs/diagrama_arquitectura_red.svg)

### ¿Por qué se usan estos protocolos?
- **PROFINET (HMIs ↔ PLCs):** Comunicación nativa Siemens de baja latencia en planta. Las pantallas **HMI Basic 600** (enlazada al S7-1200) y **HMI Comfort 700** (enlazada al S7-1500) leen y escriben variables directamente por enlace PROFINET.
- **S7 PUT/GET (S7-1500 ↔ S7-1200):** Permite que el S7-1500 (`PLC_1`) lea el estado del variador y envíe órdenes al S7-1200 (`PLC_2`) directamente sobre Ethernet (`W#16#100`) sin alterar la lógica de seguridad local del motor.
- **Modbus TCP (IOT2040 ↔ S7-1500):** Estándar industrial abierto para que el gateway Linux lea y escriba `Holding Registers` (`HR[0..9]`) en el `MB_SERVER` (`192.168.1.1:502`) del S7-1500.
- **MQTT + REST HTTPS (IOT2040 ↔ ThingsBoard ↔ Web):** `puente_cloud.py` publica telemetría cada 2 s por MQTT (`1883`) y recibe comandos RPC; la web [index.html](./index.html) consulta telemetría y envía comandos RPC vía API REST HTTPS con autenticación JWT.

---

## 2. Direccionamiento IP

| Dispositivo | Interfaz / Puerto | Dirección IP | Máscara | Rol |
|---|---|---|---|---|
| **S7-1200 (`PLC_2`, CPU 1215C)** | `X1` (`PN/IE_1`) | `192.168.0.1` | `255.255.255.0` | Control físico del SINAMICS V20 (`0-10 V`, DI/DO) |
| **HMI Basic 600 (`KTP600`)** | `PN/IE_1` | `192.168.0.16` | `255.255.255.0` | Operación local en tablero (enlazada al S7-1200) |
| **S7-1500 (`PLC_1`, CPU 1516-3)** | `X1` (`PN/IE_1`) | `192.168.0.3` | `255.255.255.0` | Maestro `PUT/GET` y HMI Comfort 700 |
| **S7-1500 (`PLC_1`, CPU 1516-3)** | `X2` (`PN/IE_2`, HW ID `72`) | `192.168.1.1` | `255.255.255.0` | Servidor `MB_SERVER` en puerto `502` |
| **HMI Comfort 700 (`TP700`)** | `PN/IE_1` | `192.168.0.10` | `255.255.255.0` | Supervisión avanzada (enlazada al S7-1500) |
| **SIMATIC IOT2040** | `X1P1` (`eth0`) | `192.168.1.100` | `255.255.255.0` | Cliente Modbus TCP hacia `192.168.1.1:502` y visor HTTP `:8080` |
| **SIMATIC IOT2040** | `X2P1` (`eth1`) | DHCP (router Wi-Fi) | Automática | Salida a Internet y acceso SSH/HTTP por Wi-Fi |
| **SCALANCE W774-1** | Gestión / WLAN Client | `192.168.0.50` | `255.255.255.0` | Puente Wi-Fi (`802.11n`, `WPA2-PSK`, `MAC Mode: Automatic`) |

---

## 3. Cableado Físico y Lógica Interna de los PLCs

### 3.1 Cableado S7-1200 ↔ SINAMICS V20
![Esquemático de Cableado Físico S7-1200 y SINAMICS V20](./docs/diagrama_cableado_v20_s71200.svg)

### 3.2 Bloques, Segmentos OB1 y Comunicación PUT/GET + Modbus TCP
![Lógica Interna en TIA Portal V16](./docs/diagrama_logica_plcs_tia.svg)

---

## 4. Funcionamiento Interno del SIMATIC IOT2040 (`puente_cloud.py`)

![Arquitectura Interna y Flujo de Código del IOT2040](./docs/diagrama_iot2040_puente.svg)

El script [`iot2040/puente_cloud.py`](./iot2040/puente_cloud.py) corre en **Yocto Linux** sobre 3 hilos concurrentes protegidos por `threading.Lock`:
1. **Bucle principal (cada 2 s):** Lee `HR[0..9]` desde el S7-1500 (`192.168.1.1:502`), detecta cambios de estado (`ENCENDIDO`, `APAGADO`, `CAMBIO_SENTIDO`), guarda el evento en `/home/root/historial_variador.csv` y publica el JSON de telemetría a `v1/devices/me/telemetry` en ThingsBoard Cloud.
2. **Hilo MQTT (`on_message`):** Se suscribe a `v1/devices/me/rpc/request/+`. Cuando el usuario presiona un botón en la web, traduce el método (`start`, `stop`, `set_sentido`, `set_consigna`) y escribe `HR[0..4]` en el S7-1500.
3. **Hilo HTTP local (puerto `8080`):** Sirve una tabla web en `/` y descarga de Excel en `/csv` para consultar el historial incluso sin conexión a Internet.

---

## 5. Guía Completa de Implementación Paso a Paso

### Fase 1: S7-1200 + SINAMICS V20 + HMI Basic 600
1. **Cableado físico:** Conecta `%Q0.0` (marcha), `%Q0.2` (sentido), `%I0.0` (fallo V20), `%I0.1` (pulsador de paro prioritario), `%Q0.1` (piloto) y el lazo analógico `0-10 V` (`%IW96` / `%QW96`) según el diagrama de cableado.
2. **PROFINET y permiso `PUT/GET`:** En *Propiedades del PLC → Protección y seguridad → Mecanismos de conexión*, marca **"Permitir acceso vía comunicación PUT/GET"**. En *Vista de redes*, conecta el S7-1200 (`192.168.0.1`) y la **HMI Basic 600** (`192.168.0.16`) en `PN/IE_1` y crea la *Conexión HMI*.
3. **Bloque `COM_REMOTO` (`DB1`) y `Main` (`OB1`):** Importa [`plc/s7-1200/COM_REMOTO.db`](./plc/s7-1200/COM_REMOTO.db), desmarca *"Acceso optimizado al bloque"* y programa los 8 Networks detallados en [`plc/s7-1200/README.md`](./plc/s7-1200/README.md).

### Fase 2: S7-1500 + PUT/GET + HMI Comfort 700 + Modbus TCP
1. **Interfaces y marcas de ciclo:** Configura `X1` (`192.168.0.3`) y `X2` (`192.168.1.1`, Hardware ID `72`). Activa `%MB100` (`Clock_1Hz` = `%M100.5`), habilita `PUT/GET` y enlaza la **HMI Comfort 700** (`192.168.0.10`) por *Conexión HMI*.
2. **Conexión S7 (`W#16#100`):** En *Vista de redes → Conexiones → Conexión S7*, crea el enlace desde el S7-1500 (establecimiento activo) hacia el S7-1200 con ID local `100`.
3. **Bloques y SCL:** Crea [`DB_COM_1200.db`](./plc/s7-1500/DB_COM_1200.db) y [`DB_MODBUS.db`](./plc/s7-1500/DB_MODBUS.db) sin acceso optimizado (`TCON_IP_v4` con `InterfaceId = 72`, `LocalPort = 502`). Importa [`FB_PUENTE_MODBUS.scl`](./plc/s7-1500/FB_PUENTE_MODBUS.scl) en *Fuentes externas* y arma los 6 segmentos de `Main` (`OB1`) descritos en [`plc/s7-1500/README.md`](./plc/s7-1500/README.md).

### Fase 3: SCALANCE W774-1 y SIMATIC IOT2040
1. **SCALANCE W774-1 (`192.168.0.50`):** Entra al WBM por navegador, configura **`Mode: Client`**, **`802.11n` (2.4 GHz)**, **`WPA2-PSK`** con tu SSID/clave y **`MAC Mode: Automatic`**. Conéctalo al puerto **`X2P1` (`eth1`)** del IOT2040.
2. **Red y servicio en el IOT2040:** Copia [`iot2040/interfaces`](./iot2040/interfaces) a `/etc/network/interfaces`, instala `pymodbus==3.6.9` y `paho-mqtt`, coloca tu `ACCESS_TOKEN` en [`iot2040/puente_cloud.py`](./iot2040/puente_cloud.py) y activa [`iot2040/puente.init`](./iot2040/puente.init) con `update-rc.d puente defaults 99`. Detalle completo (incluido acceso por Wi-Fi sin cables) en [`iot2040/README.md`](./iot2040/README.md).

### Fase 4: ThingsBoard Cloud y Gemelo Digital Web
1. Crea un Device en `thingsboard.cloud`, copia su **Access Token** hacia `puente_cloud.py` y su **Device ID**.
2. Abre [`index.html`](./index.html) (localmente o en GitHub Pages), ingresa tu **Device ID** e inicia sesión con tu cuenta/Customer de ThingsBoard Cloud (o usa el **Modo Simulador Offline**).

---

## 6. Estructura de Archivos del Repositorio

- [`Documentacion_Sistema_Variador_V20.pdf`](./Documentacion_Sistema_Variador_V20.pdf), [`PLC_Esclavo.md`](./PLC_Esclavo.md), [`s71500zdxmodbus.md`](./s71500zdxmodbus.md) — Documentación técnica completa del proyecto.
- [`index.html`](./index.html) — Panel web del Gemelo Digital.
- **`docs/`** — 4 esquemáticos vectoriales SVG (`diagrama_arquitectura_red.svg`, `diagrama_cableado_v20_s71200.svg`, `diagrama_logica_plcs_tia.svg`, `diagrama_iot2040_puente.svg`).
- **`plc/s7-1200/`** — [`README.md`](./plc/s7-1200/README.md) y [`COM_REMOTO.db`](./plc/s7-1200/COM_REMOTO.db).
- **`plc/s7-1500/`** — [`README.md`](./plc/s7-1500/README.md), [`DB_COM_1200.db`](./plc/s7-1500/DB_COM_1200.db), [`DB_MODBUS.db`](./plc/s7-1500/DB_MODBUS.db) y [`FB_PUENTE_MODBUS.scl`](./plc/s7-1500/FB_PUENTE_MODBUS.scl).
- **`iot2040/`** — [`README.md`](./iot2040/README.md), [`puente_cloud.py`](./iot2040/puente_cloud.py), [`interfaces`](./iot2040/interfaces) y [`puente.init`](./iot2040/puente.init).

> **Nota sobre Git:** `.gitignore` usa lista blanca para versionar únicamente documentación, diagramas SVG, código web, fuentes TIA Portal (`db`/`scl`) y archivos del IOT2040, excluyendo los binarios de TIA Portal V16.
