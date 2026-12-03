# Configuración S7-1500 (PLC Maestro — `PLC_1`) + HMI TP700 Comfort

![Esquemático S7-1500 y HMI TP700 Comfort](../../docs/diagrama_s71500_comfort700.svg)

![Lógica Interna en TIA Portal V16](../../docs/diagrama_logica_plcs_tia.svg)

Este manual detalla paso a paso cómo configurar en **TIA Portal V16** el PLC S7-1500 (`PLC_1`, CPU 1516-3 PN/DP) para:
1. Comunicarse por **PROFINET (`PN/IE_1`)** con la **HMI TP700 Comfort (`192.168.0.10`)** y el **S7-1200 (`192.168.0.1`)**.
2. Intercambiar datos por **S7 PUT/GET** (`W#16#100`) con el S7-1200.
3. Levantar el servidor **Modbus TCP (`MB_SERVER`)** en el puerto `502` (`X2: 192.168.1.1`) hacia el **SIMATIC IOT2040 (`192.168.1.100`)**.

---

## 1. Configuración de Hardware y PROFINET (TIA Portal V16)

1. Abre **Vista de dispositivos (Device view)** del **S7-1500 (`PLC_1`)**:
   * **Interfaz PROFINET 1 (`X1`):** en *Propiedades → General → Direcciones Ethernet*, asigna la subred `PN/IE_1` con IP **`192.168.0.3`** y máscara `255.255.255.0`.
   * **Interfaz PROFINET 2 (`X2`):** asigna una nueva subred (`PN/IE_2`), IP **`192.168.1.1`** y máscara **`255.255.255.0`** (esta interfaz va directo al puerto `eth0` del IOT2040).
   * En **Constantes del sistema (System constants)** del S7-1500, verifica el **Hardware Identifier** de `Local~Interfaz_PROFINET_2` (en este proyecto es **`72`**).
2. **Permitir comunicación PUT/GET:**
   * Ve a *Propiedades del PLC → Protección y seguridad → Mecanismos de conexión*.
   * Marca **"Permitir acceso vía comunicación PUT/GET de interlocutores remotos"**.
3. **Activar Marca de Ciclo (`Clock_1Hz`):**
   * Ve a *Propiedades del PLC → Marcas de sistema y de ciclo*.
   * Activa **Habilitar byte de marcas de ciclo** y asígnale el byte **`100`** (`%MB100`). Así `Clock_1Hz` queda en **`%M100.5`**.
4. **Conectar la red PROFINET (`PN/IE_1`) y la HMI TP700 Comfort (`192.168.0.10`):**
   * Cambia a **Vista de redes (Network view)**.
   * Arrastra un cable desde el puerto verde **`X1`** (`192.168.0.3`) del S7-1500 hacia la **HMI TP700 Comfort** (`192.168.0.10`) en la subred `PN/IE_1`.
   * Para enlazar la **HMI TP700 Comfort** al S7-1500: haz clic en **Conexiones → Conexión HMI** y arrastra desde la HMI hasta el S7-1500. Así la HMI leerá/escribirá simbólicamente los tags de `DB_COM_1200` directamente por PROFINET.

---

## 2. Crear la Conexión S7 (`PUT` / `GET`) paso a paso

1. En **Vista de redes (Network view)**, selecciona arriba a la izquierda la pestaña **Conexiones** y en el desplegable elige **`Conexión S7`**.
2. Haz clic derecho sobre el **S7-1500 (`PLC_1`) → Agregar nueva conexión**.
3. En la ventana emergente:
   * **Interlocutor (Partner):** selecciona el **S7-1200 (`PLC_2`, `192.168.0.1`)**.
   * **Interfaz local:** `X1` (`192.168.0.3`).
   * **ID local (Hex):** verifica o ajusta a **`100`** (en el programa se escribe `W#16#100`).
   * En **Detalles de dirección**, confirma que *"Establecimiento activo de conexión"* esté marcado en el **S7-1500** (`192.168.0.3`) y desmarcado en el S7-1200 (`192.168.0.1`).
4. Haz clic en **Agregar** y cierra la ventana.

> **Importante:** Para que `PUT` y `GET` funcionen con punteros `P#DB1.DBX...`, tanto `DB_COM_1200` (en el S7-1500) como `COM_REMOTO` (en el S7-1200) **deben tener desmarcado "Acceso optimizado al bloque"** y estar **compilados**.

---

## 3. Bloques de Datos y Código SCL

1. **Crear `DB_COM_1200` (`DB1`):**
   * Crea un bloque de datos global llamado `DB_COM_1200` con la estructura de [`DB_COM_1200.db`](DB_COM_1200.db).
   * Clic derecho sobre `DB_COM_1200` → *Propiedades → Atributos* → **desmarca "Acceso optimizado al bloque"**.
   * Compila (`Ctrl+B`) para que aparezca la columna **Offset** (`0.0` a `14.0`).
2. **Crear `DB_MODBUS` (`DB4`):**
   * Crea un bloque de datos global llamado `DB_MODBUS` según [`DB_MODBUS.db`](DB_MODBUS.db), también con **Acceso optimizado desmarcado**.
   * Agrega `HR` de tipo `Array[0..9] of Int`.
   * Agrega `CONEXION` escribiendo manualmente **`TCON_IP_v4`** en la columna *Tipo de datos* (aunque no aparezca en el autocompletado rápido, al escribir `TCON_IP_v4` y presionar `Enter` TIA Portal expande la estructura).
   * Configura sus valores de arranque:
     * `InterfaceId` = **`72`** (tu Hardware ID de `X2`)
     * `ID` = **`1`**
     * `ConnectionType` = **`16#0B`** (11 en decimal = TCP)
     * `ActiveEstablished` = **`false`** (servidor pasivo)
     * `LocalPort` = **`502`**
3. **Importar `FB_PUENTE_MODBUS` (`FB1`):**
   * En el árbol del proyecto del S7-1500, ve a **Fuentes externas → Agregar archivo externo** y selecciona [`FB_PUENTE_MODBUS.scl`](FB_PUENTE_MODBUS.scl).
   * Clic derecho sobre el archivo importado → **Generar bloques a partir de fuente**.

---

## 4. Programación de `Main` (`OB1`)

Inserta los bloques de comunicación desde el panel derecho **Instrucciones → Comunicación**:
* `PUT` y `GET` están en *Comunicación → Comunicación S7*.
* `MB_SERVER` está en *Comunicación → Otros → MODBUS TCP*.

Arma los 6 segmentos en `Main` (`OB1`):

1. **Segmento 1 (`GET` — Leer estado del S7-1200):**
   * `REQ` = `NOT "Clock_1Hz" AND NOT "M_DISPARO_PUT"`
   * `ID` = `W#16#100`
   * `ADDR_1` = `P#DB1.DBX6.0 BYTE 10` *(lee `ESTADO_RUN` hasta `CONSIGNA_ACTIVA` del S7-1200)*
   * `RD_1` = `P#DB1.DBX6.0 BYTE 10` *(guarda en `DB_COM_1200`)*
2. **Segmento 2 (`PUT` — Enviar órdenes al S7-1200):**
   * `REQ` = `"M_DISPARO_PUT"`
   * `ID` = `W#16#100`
   * `ADDR_1` = `P#DB1.DBX0.0 BYTE 6` *(escribe `CMD_START` hasta `CONSIGNA_REMOTA` en S7-1200)*
   * `SD_1` = `P#DB1.DBX0.0 BYTE 6` *(toma desde `DB_COM_1200`)*
3. **Segmento 3 (Detección de eventos para disparar `PUT`):**
   * Flancos positivos (`P_TRIG` / `PBox`) en `CMD_START`, `CMD_STOP`, `CMD_IZQ`, `CMD_DER` o comparador `DB_COM_1200.CONSIGNA_REMOTA <> CONSIGNA_1500_OLD` → `S "M_DISPARO_PUT"` (y actualiza `CONSIGNA_1500_OLD`).
4. **Segmento 4 (Auto-reset tras completar `PUT`):**
   * `PUT_DONE OR PUT_ERROR` → `R "M_DISPARO_PUT"` y `R` de los 4 bits `CMD_START`, `CMD_STOP`, `CMD_IZQ`, `CMD_DER` en `DB_COM_1200`.
5. **Segmento 5 (`MB_SERVER` — Servidor Modbus TCP):**
   * `DISCONNECT` = `FALSE`
   * `MB_HOLD_REG` = `"DB_MODBUS".HR`
   * `CONNECT` = `"DB_MODBUS".CONEXION`
6. **Segmento 6 (`FB_PUENTE_MODBUS`):**
   * Arrastra `FB_PUENTE_MODBUS` al segmento 6 y acepta crear su DB de instancia (`FB_PUENTE_MODBUS_DB`).
