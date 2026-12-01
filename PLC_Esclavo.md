# PLC Esclavo — S7-1200 (`PLC_Esclavo`)

Documentación técnica del proyecto TIA Portal V16 **`PLC_Esclavo.ap16`** (`PLC_2`), encargado del control eléctrico directo, la seguridad y el escalamiento analógico/digital del variador **Siemens SINAMICS V20** y su motor trifásico, así como de la operación local mediante la **HMI Basic 600**.

---

## 1. Rol en la arquitectura y red

- **Dispositivo:** Siemens S7-1200 (`PLC_2`)
- **Rol:** PLC Esclavo de campo (control físico del SINAMICS V20).
- **Red industrial (`X1`):** Subred `192.168.0.x/24` (PROFINET / Industrial Ethernet), aislada de la red IoT (`192.168.1.x`).
- **Equipos enlazados:**
  - **Variador SINAMICS V20 + Motor trifásico** (cableado físico digital y analógico).
  - **HMI Basic 600** (pantalla local conectada en `192.168.0.x/24`).
  - **PLC Maestro S7-1500 (`PLC_1`)** mediante comunicación S7 (`PUT` / `GET`) sobre la conexión `W#16#100`.

---

## 2. Cableado y E/S físicas hacia el SINAMICS V20

| Dirección | Tag | Tipo | Sentido | Función |
| :--- | :--- | :--- | :--- | :--- |
| `%Q0.0` | `Rele` | `Bool` | S7-1200 → V20 | Activa la entrada digital de arranque (`ON/OFF1`) del variador V20. |
| `%Q0.1` | `LED_ESTADo` | `Bool` | S7-1200 → Piloto | Piloto luminoso de estado; conectado con contacto negado (`!Rele`), se enciende cuando el motor está detenido. |
| `%Q0.2` | `HMI_CAMBIO_SENTIDO` | `Bool` | S7-1200 → V20 | Control de sentido de giro: `FALSE` (`0`) = Derecha, `TRUE` (`1`) = Izquierda. |
| `%QW96` | `AQ_CANL0` | `Int` / `Word` | S7-1200 → V20 | Salida analógica (`0..27648`, equivalente a `0..10 V` / `0/4..20 mA`) para la consigna de frecuencia del V20. |
| `%IW96` | `AI_CANAL0` | `Int` / `Word` | V20 → S7-1200 | Lectura de la salida analógica del V20 (`0..27648`) correspondiente a la frecuencia real del motor. |
| `%I0.0` | `Fallo` | `Bool` | V20 / Campo → S7-1200 | Señal de fallo eléctrico o del variador; detiene la marcha. |
| `%I0.1` | `Pulsador` | `Bool` | Campo → S7-1200 | Pulsador físico de paro en tablero. |

---

## 3. Bloques de programa en TIA Portal V16

### 3.1 `Main` (`OB1`)
Ejecuta de forma cíclica las 7 etapas de control y telemetría:

1. **Control de marcha y paro (`%Q0.0` — `Rele`):**
   - Arranque habilitado desde la HMI local (`START_HMI`) o desde el S7-1500 (`COM_REMOTO.CMD_START`).
   - Paro prioritario desde `STOP_HMI`, `COM_REMOTO.CMD_STOP`, el pulsador físico (`%I0.1`) o la señal de fallo (`%I0.0`).
2. **Control de sentido de giro (`%Q0.2` — `HMI_CAMBIO_SENTIDO`):**
   - Opera mediante detección de flancos positivos (`PBox`) tanto locales (`FLANCO_IZQ_LOC`, `FLANCO_DER_LOC` desde `IZQUIERDA` / `DERECHA` en HMI) como remotos (`FLANCO_IZQ_REM`, `FLANCO_DER_REM` desde `COM_REMOTO.CMD_IZQ` / `CMD_DER`) con auto-reset de pulso.
3. **Piloto luminoso de estado (`%Q0.1` — `LED_ESTADo`):**
   - Señalización directa de motor detenido (`!Rele`).
4. **Escalamiento analógico de entrada (`%IW96` → `VALOR_REAL_S_0`):**
   - Convierte el valor crudo de `AI_CANAL0` (`0..27648`) a ingeniería en `0.0..60.0 Hz`.
5. **Arbitraje bidireccional de consigna (Local vs. Remota):**
   - Selecciona y actualiza `CONSIGNA_ACTIVA` (`0.0..60.0 Hz`) ante cambios desde la HMI local o desde `COM_REMOTO.CONSIGNA_REMOTA`.
6. **Escalamiento analógico de salida (`CONSIGNA_ACTIVA` → `%QW96`):**
   - Normaliza `CONSIGNA_ACTIVA` (`0.0..60.0`) con `NORM_X` a `0.0..1.0` y lo escala con `SCALE_X` al rango `0..27648` en `AQ_CANL0`.
7. **Actualización de telemetría hacia `COM_REMOTO`:**
   - Copia los estados actuales (`ESTADO_RUN`, `ESTADO_DETENIDO`, `ESTADO_SENTIDO`, `FRECUENCIA_REAL`, `CONSIGNA_ACTIVA`) al DB de intercambio para que el S7-1500 los lea vía `GET`.

### 3.2 `COM_REMOTO` (`DB1`) — Interfaz S7 (`PUT` / `GET`)
> **Requisito crítico de configuración:** `COM_REMOTO (DB1)` debe tener **Acceso Optimizado desactivado** (`MemoryLayout = Standard`) para permitir direccionamiento absoluto por bytes, y la CPU S7-1200 debe tener habilitada la opción **"Permitir acceso vía comunicación PUT/GET"** en sus propiedades de protección.

| Área de memoria | Tamaño | Dirección S7 | Variables | Flujo |
| :--- | :--- | :--- | :--- | :--- |
| Bytes `0.0` – `5.x` | 6 bytes | `P#DB1.DBX0.0 BYTE 6` | `CMD_START`, `CMD_STOP`, `CMD_IZQ`, `CMD_DER`, `CONSIGNA_REMOTA` | S7-1500 → S7-1200 (`PUT`) |
| Bytes `6.0` – `15.x` | 10 bytes | `P#DB1.DBX6.0 BYTE 10` | `ESTADO_RUN`, `ESTADO_DETENIDO`, `ESTADO_SENTIDO`, `FRECUENCIA_REAL`, `CONSIGNA_ACTIVA` | S7-1200 → S7-1500 (`GET`) |

---

## 4. Seguridad y operación local vs. remota

- Ante pérdida de enlace con el S7-1500 o caída de internet en la capa Edge/Cloud, el S7-1200 mantiene el **control autónomo y seguro** del motor desde tablero (`%I0.0`, `%I0.1`) y desde la **HMI Basic 600**.
- Las órdenes remotas de marcha/paro y cambio de sentido llegan como pulsos transitorios desde el S7-1500, evitando bloqueos permanentes sobre los comandos locales.
