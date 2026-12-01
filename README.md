# Sistema de Control y Monitoreo IoT — Variador SINAMICS V20

Repositorio de documentación e interfaz web (Gemelo Digital) para el sistema de control industrial y monitoreo remoto de un variador **Siemens SINAMICS V20** con motor trifásico.

## Arquitectura resumida

```text
[SINAMICS V20 + Motor] ◄── 0-10V + Digital I/O ──► [S7-1200 PLC_Esclavo] ◄── PN ──► [HMI Basic 600]
                                                            ▲
                                                            │ S7 PUT / GET (W#16#100, 192.168.0.x)
                                                            ▼
[HMI Comfort 700] ◄── PN ──► [S7-1500 s71500zdxmodbus] (X2: 192.168.1.1:502)
                                                            ▲
                                                            │ Modbus TCP (HR[0..9])
                                                            ▼
[SCALANCE W774-1 (192.168.0.50)] ◄── eth1 Wi-Fi ── [SIMATIC IOT2040 (eth0: 192.168.1.100)]
                                                            │
                                                            │ MQTT (1883)
                                                            ▼
                                                   [ThingsBoard Cloud] ◄── REST HTTPS ──► [index.html]
```

## Contenido del repositorio

- [`Documentacion_Sistema_Variador_V20.pdf`](./Documentacion_Sistema_Variador_V20.pdf): Manual técnico completo del sistema (topología, matriz IP, credenciales, bloques, configuración de IOT2040 y SCALANCE W774-1).
- [`PLC_Esclavo.md`](./PLC_Esclavo.md): Documentación técnica del PLC S7-1200 (`PLC_Esclavo.ap16`), cableado físico al SINAMICS V20, bloques `OB1` / `COM_REMOTO` y operación local.
- [`s71500zdxmodbus.md`](./s71500zdxmodbus.md): Documentación técnica del PLC Maestro S7-1500 (`s71500zdxmodbus.ap16`), comunicación `PUT/GET`, servidor `MB_SERVER`, mapa `DB_MODBUS.HR[0..9]` e integración con el IOT2040 y ThingsBoard.
- [`index.html`](./index.html): Panel web del Gemelo Digital (simulación offline y conexión en vivo vía API REST de ThingsBoard Cloud, HMI Basic 600 y Comfort 700 integradas, curva en tiempo real, horómetro, programador horario y exportación CSV).

> **Nota sobre Git:** Este repositorio utiliza un `.gitignore` en modo lista blanca para versionar únicamente la documentación y la interfaz web, excluyendo los archivos binarios y temporales de TIA Portal V16.
