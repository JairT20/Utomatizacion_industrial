# Configuración S7-1200 (PLC Esclavo — `PLC_2`) + HMI KTP600 Basic

![Esquemático S7-1200 y HMI KTP600 Basic](../../docs/diagrama_s71200_basic600.svg)

![Esquemático de Cableado S7-1200 y SINAMICS V20](../../docs/diagrama_cableado_v20_s71200.svg)

Este manual detalla cómo configurar el **S7-1200 (`PLC_2`, CPU 1215C DC/DC/DC, IP `192.168.0.1`)**, cablearlo físicamente al variador **SINAMICS V20** y conectarlo por **PROFINET (`PN/IE_1`)** a la **HMI KTP600 Basic (`192.168.0.16`)** y por **S7 PUT/GET** al **S7-1500 (`192.168.0.3`)**.

---

## 1. Propiedades del PLC y PROFINET (TIA Portal V16)

1. Abre **Vista de dispositivos** del **S7-1200 (`PLC_2`)**:
   * **Interfaz PROFINET (`X1`):** asigna la subred `PN/IE_1`, IP **`192.168.0.1`** y máscara `255.255.255.0`.
2. **Permitir comunicación PUT/GET:**
   * Ve a *Propiedades del PLC → Protección y seguridad → Mecanismos de conexión*.
   * Marca **"Permitir acceso vía comunicación PUT/GET de interlocutores remotos"** (obligatorio para que el S7-1500 `192.168.0.3` pueda leer/escribir su `DB1`).
3. **Conectar la HMI KTP600 Basic (`192.168.0.16`) por PROFINET:**
   * En **Vista de redes (Network view)**, une el puerto `X1` (`192.168.0.1`) del S7-1200 con la **HMI KTP600 Basic** (`192.168.0.16`) en la subred `PN/IE_1`.
   * Cambia a *Conexiones → Conexión HMI* y arrastra un enlace desde la **HMI KTP600 Basic** hasta el **S7-1200**.

---

## 2. Tabla de Variables Estándar (I/O y Marcas)

| Nombre | Tipo | Dirección | Función |
| :--- | :--- | :--- | :--- |
| `Fallo` | `Bool` | `%I0.0` | Entrada física de fallo del variador V20 |
| `Pulsador` | `Bool` | `%I0.1` | Pulsador físico de paro prioritario |
| `Rele` | `Bool` | `%Q0.0` | Salida digital de arranque (`ON/OFF1`) al V20 |
| `LED_ESTADo` | `Bool` | `%Q0.1` | Piloto luminoso (encendido en paro: `!Rele`) |
| `HMI_CAMBIO_SENTIDO` | `Bool` | `%Q0.2` | Sentido de giro (`0` = Derecha, `1` = Izquierda) |
| `AI_CANAL0` | `Int` | `%IW96` | Entrada analógica frecuencia real desde V20 (`0..27648`) |
| `AQ_CANL0` | `Int` | `%QW96` | Salida analógica consigna hacia V20 (`0..27648`) |
| `IZQUIERDA` | `Bool` | `%M0.5` | Botón local HMI Basic 600 sentido izquierda |
| `DERECHA` | `Bool` | `%M0.6` | Botón local HMI Basic 600 sentido derecha |
| `START_HMI` | `Bool` | `%M1.1` | Botón Start en HMI Basic 600 |
| `STOP_HMI` | `Bool` | `%M1.2` | Botón Stop en HMI Basic 600 |
| `M_HMI_RUN` | `Bool` | `%M1.4` | Memoria de marcha enclavada |
| `FLANCO_IZQ_REM` | `Bool` | `%M2.0` | Memoria de flanco positivo remoto izquierda |
| `FLANCO_DER_REM` | `Bool` | `%M2.1` | Memoria de flanco positivo remoto derecha |
| `FLANCO_IZQ_LOC` | `Bool` | `%M2.2` | Memoria de flanco positivo local izquierda |
| `FLANCO_DER_LOC` | `Bool` | `%M2.3` | Memoria de flanco positivo local derecha |
| `VALOR_REAL_S_0` | `Real` | `%MD100` | Frecuencia real escalada (`0.0..60.0 Hz`) |
| `COSIGNA_CONTROL_SALIDA_0` | `Real` | `%MD104` | Consigna ingresada desde HMI Basic 600 |
| `TEMP_NORM_AI0` | `Real` | `%MD108` | Variable intermedia `NORM_X` de entrada analógica |
| `TEMP_NORM_AQ0` | `Real` | `%MD112` | Variable intermedia `NORM_X` de salida analógica |
| `CONSIGNA_ACTIVA` | `Real` | `%MD200` | Consigna activa vigente (`0.0..60.0 Hz`) |
| `CONSIGNA_REM_OLD` | `Real` | `%MD204` | Última consigna remota (para arbitraje) |
| `CONSIGNA_LOC_OLD` | `Real` | `%MD208` | Última consigna local (para arbitraje) |

> **Importante:** Evitar solapar marcas `%M20.x` con `%MD20` (`MB20..MB23`). Por ello `FLANCO_IZQ_LOC` y `FLANCO_DER_LOC` usan `%M2.2` y `%M2.3`.

---

## 3. Bloque de Datos `COM_REMOTO` (`DB1`)
* Crea el bloque de datos global `COM_REMOTO` (`DB1`) con la estructura exacta de [`COM_REMOTO.db`](COM_REMOTO.db).
* Clic derecho sobre `COM_REMOTO` → *Propiedades → Atributos* → **desmarcar "Acceso optimizado al bloque"** (`MemoryLayout = Standard`).
* Compila (`Ctrl+B`) para generar los offsets (`0.0` a `14.0`) que leerá y escribirá el S7-1500 vía `PUT/GET`.

---

## 4. Segmentos de `Main` (`OB1`)
1. **Segmento 1 (Marcha/Paro):** `START_HMI` OR `COM_REMOTO.CMD_START` → `S M_HMI_RUN`. `STOP_HMI` OR `COM_REMOTO.CMD_STOP` OR `Pulsador` OR `Fallo` → `R M_HMI_RUN` *(agregar reset de pulso a `CMD_START` y `CMD_STOP` al final)*.
2. **Segmento 2 (Sentido y Salida):** Flancos `PBox` de `IZQUIERDA` / `CMD_IZQ` → `S HMI_CAMBIO_SENTIDO` y `R` de los triggers. Flancos `PBox` de `DERECHA` / `CMD_DER` → `R HMI_CAMBIO_SENTIDO` y `R` de los triggers. `M_HMI_RUN` → `Rele` (`%Q0.0`).
3. **Segmento 3 (Piloto):** `!Rele` → `LED_ESTADo` (`%Q0.1`).
4. **Segmento 4 (Lectura Analógica):** `NORM_X(0..27648, AI_CANAL0)` → `TEMP_NORM_AI0`; `SCALE_X(0.0..60.0, TEMP_NORM_AI0)` → `VALOR_REAL_S_0`.
5. **Segmento 5 (Arbitraje Consigna):** Si `COM_REMOTO.CONSIGNA_REMOTA <> CONSIGNA_REM_OLD`, actualiza `CONSIGNA_ACTIVA` y `CONSIGNA_REM_OLD`. Si `COSIGNA_CONTROL_SALIDA_0 <> CONSIGNA_LOC_OLD`, actualiza `CONSIGNA_ACTIVA` y `CONSIGNA_LOC_OLD`.
6. **Segmento 6 (Salida Analógica):** `NORM_X(0.0..60.0, CONSIGNA_ACTIVA)` → `TEMP_NORM_AQ0`; `SCALE_X(0.0..27648, TEMP_NORM_AQ0)` → `AQ_CANL0` (`%QW96`).
7. **Segmento 7 (Telemetría hacia `COM_REMOTO`):** `Rele` → `ESTADO_RUN`, `!Rele` → `ESTADO_DETENIDO`, `HMI_CAMBIO_SENTIDO` → `ESTADO_SENTIDO`, `VALOR_REAL_S_0` → `FRECUENCIA_REAL`, `CONSIGNA_ACTIVA` → `CONSIGNA_ACTIVA`.
