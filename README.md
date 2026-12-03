# Sistema de Control y Monitoreo IoT — Variador SINAMICS V20

Repositorio completo, manual paso a paso y código fuente para reproducir desde cero el sistema de control industrial y Gemelo Digital Web de un variador **Siemens SINAMICS V20** con motor trifásico, **S7-1200**, **S7-1500**, **HMIs PROFINET**, **SIMATIC IOT2040**, **SCALANCE W774-1** y **ThingsBoard Cloud**.

> **Video de demostración en funcionamiento:** [Ver en YouTube](https://youtube.com/shorts/Xe0tgU9rYy8?si=GMuuehTCLDvjlcLs)

---

## Arquitectura del Sistema

![Esquemático de Red, Protocolos y Arquitectura IIoT](./docs/diagrama_arquitectura_red.svg)

> Ver también: [Esquemático de Cableado Físico S7-1200 ↔ SINAMICS V20](./docs/diagrama_cableado_v20_s71200.svg)

### ¿Por qué se usan estos protocolos?
- **PROFINET (HMIs ↔ PLCs):** Comunicación nativa Siemens de baja latencia y alta confiabilidad en planta.
- **S7 PUT/GET (S7-1500 ↔ S7-1200):** Permite que el S7-1500 lea el estado del variador y envíe órdenes al S7-1200 directamente sobre Ethernet sin modificar la lógica de control local del motor.
- **Modbus TCP (IOT2040 ↔ S7-1500):** Estándar industrial abierto para que el gateway Linux lea/escriba `Holding Registers` (`HR[0..9]`) en el `MB_SERVER` del S7-1500.
- **MQTT + REST HTTPS (IOT2040 ↔ ThingsBoard ↔ Web):** `puente_cloud.py` publica telemetría por MQTT (`1883`) y recibe comandos RPC; la web [index.html](./index.html) consulta telemetría y envía RPC vía API REST HTTPS con autenticación JWT.

---

## Direccionamiento IP

| Dispositivo | Interfaz / Puerto | Dirección IP | Máscara | Rol |
|---|---|---|---|---|
| **S7-1200 (`PLC_2`)** | PROFINET | `192.168.0.x` (red `0.x`) | `255.255.255.0` | Control físico del SINAMICS V20 (`0-10 V`, DI/DO) |
| **HMI Basic 600** | PROFINET | `192.168.0.x` | `255.255.255.0` | Operación local en tablero |
| **S7-1500 (`PLC_1`)** | `X1` (PROFINET / S7) | `192.168.0.x` | `255.255.255.0` | Maestro `PUT/GET` y HMI Comfort 700 |
| **S7-1500 (`PLC_1`)** | `X2` (Modbus TCP, HW ID `72`) | `192.168.1.1` | `255.255.255.0` | Servidor `MB_SERVER` en puerto `502` |
| **HMI Comfort 700** | PROFINET | `192.168.0.x` | `255.255.255.0` | Supervisión avanzada |
| **SIMATIC IOT2040** | `X1P1` (`eth0`) | `192.168.1.100` | `255.255.255.0` | Cliente Modbus TCP hacia `192.168.1.1:502` y visor HTTP `:8080` |
| **SIMATIC IOT2040** | `X2P1` (`eth1`) | DHCP | Automática | Salida a Internet vía SCALANCE W774-1 |
| **SCALANCE W774-1** | Gestión / WLAN Client | `192.168.0.50` | `255.255.255.0` | Puente Wi-Fi (`802.11n`, `WPA2-PSK`, `MAC Mode: Automatic`) |

---

## Contenido del Repositorio

### Documentación y Web
- [`Documentacion_Sistema_Variador_V20.pdf`](./Documentacion_Sistema_Variador_V20.pdf): Manual técnico completo del sistema.
- [`PLC_Esclavo.md`](./PLC_Esclavo.md): Documentación detallada del S7-1200, cableado físico al SINAMICS V20 y operación local.
- [`s71500zdxmodbus.md`](./s71500zdxmodbus.md): Documentación detallada del S7-1500, `PUT/GET` y `MB_SERVER`.
- [`index.html`](./index.html): Panel web del Gemelo Digital (simulación offline, conexión en vivo vía ThingsBoard Cloud REST API, HMIs integradas, curva en tiempo real, horómetro, programador horario y exportación CSV).

### Código Fuente y Configuraciones Reproducibles
- **`plc/s7-1200/`** — [`README.md`](./plc/s7-1200/README.md) y [`COM_REMOTO.db`](./plc/s7-1200/COM_REMOTO.db): Tabla de I/O, marcas `%M`/`%MD`, bloque `DB1` (memoria estándar) y los 7 segmentos de `Main` (`OB1`).
- **`plc/s7-1500/`** — [`README.md`](./plc/s7-1500/README.md), [`DB_COM_1200.db`](./plc/s7-1500/DB_COM_1200.db), [`DB_MODBUS.db`](./plc/s7-1500/DB_MODBUS.db) y [`FB_PUENTE_MODBUS.scl`](./plc/s7-1500/FB_PUENTE_MODBUS.scl): Bloques de comunicación `PUT/GET`, `MB_SERVER` (`HR[0..9]`) y lógica puente en SCL.
- **`iot2040/`** — [`README.md`](./iot2040/README.md), [`puente_cloud.py`](./iot2040/puente_cloud.py), [`interfaces`](./iot2040/interfaces) y [`puente.init`](./iot2040/puente.init): Script Python Modbus TCP ↔ MQTT ThingsBoard + visor HTTP local (`:8080`), configuración de red Yocto Linux y servicio SysVinit.

---

## Guía Rápida de Reproducción (Paso a Paso)

1. **S7-1200 (`PLC_Esclavo`):** Configura I/O, cablea al SINAMICS V20, importa [`COM_REMOTO.db`](./plc/s7-1200/COM_REMOTO.db), habilita `PUT/GET` en Protección y Seguridad y programa `Main` (`OB1`) siguiendo [`plc/s7-1200/README.md`](./plc/s7-1200/README.md).
2. **S7-1500 (`s71500zdxmodbus`):** Configura `X2` en `192.168.1.1`, crea el enlace S7 `W#16#100`, importa [`DB_COM_1200.db`](./plc/s7-1500/DB_COM_1200.db), [`DB_MODBUS.db`](./plc/s7-1500/DB_MODBUS.db) y [`FB_PUENTE_MODBUS.scl`](./plc/s7-1500/FB_PUENTE_MODBUS.scl), y arma `Main` (`OB1`) según [`plc/s7-1500/README.md`](./plc/s7-1500/README.md).
3. **ThingsBoard Cloud:** Crea un Device en `thingsboard.cloud` y copia su **Access Token** y **Device ID**.
4. **SCALANCE W774-1:** Configúralo en modo `Client` (`802.11n`, `WPA2-PSK`, `MAC Mode: Automatic`) y conéctalo al puerto `X2P1` (`eth1`) del IOT2040.
5. **SIMATIC IOT2040:** Instala `pymodbus` y `paho-mqtt`, aplica [`interfaces`](./iot2040/interfaces), coloca tu `ACCESS_TOKEN` en [`puente_cloud.py`](./iot2040/puente_cloud.py) y activa [`puente.init`](./iot2040/puente.init) siguiendo [`iot2040/README.md`](./iot2040/README.md).
6. **Panel Web:** Abre [`index.html`](./index.html) (localmente o en GitHub Pages), ingresa tu **Device ID** e inicia sesión con tu usuario/Customer de ThingsBoard Cloud (o usa el **Modo Simulador**).

> **Nota sobre Git:** Este repositorio utiliza un `.gitignore` en modo lista blanca para versionar documentación, interfaz web, fuentes de bloques TIA Portal (`db`/`scl`) y archivos del IOT2040, excluyendo los archivos binarios pesados de TIA Portal V16.
