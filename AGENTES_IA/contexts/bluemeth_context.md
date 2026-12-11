# Contexto de Proyecto Enchufable: DAW **BlueMeth** (20 Canales — Hip-Hop / R&B / Soul / Blues)

> **Tipo:** Módulo de Contexto de Proyecto (`./contexts/bluemeth_context.md`)  
> **Activación Automática:** **Licenciao** inyecta este documento en el `Blackboard` cuando la solicitud involucre el DAW **BlueMeth**, la carpeta `./daw_20ch`, el motor de audio C11 de 20 canales, librerías gratuitas LQG o la interfaz *keyboard-driven* / *workflow-centric*.

---

## 1. Identidad y Alcance del Proyecto

- **Nombre:** **BlueMeth** (estética de precisión cristalina + calidez orgánica para producción de **Hip-Hop, R&B, Soul y Blues**).
- **Directorio del Proyecto:** `./daw_20ch/`.
- **SO Objetivo Prioritario:** **Windows primero** (audio **WASAPI** + **Tauri v2 / WebView2**), manteniendo compilación y pruebas nativas portables en Linux (PipeWire/ALSA) para CI/verificación local.
- **Stack Oficial Aprobado en `GATE_H1`:**
  - **Motor Real-Time de Audio:** **C11/C17 puro** (`MAX_CHANNELS = 20` pre-alocados estáticamente, *lock-free*, cero `malloc` en callback RT).
  - **Capa Host / Puente Nativo:** **Tauri v2 (Rust ligero)** exponiendo comandos tipados hacia la UI y enlazando la librería C11 vía FFI + *ring buffers SPSC*.
  - **Capa de Interfaz Gráfica:** **UI Web moderna (HTML5 / CSS3 / Canvas 60 FPS)** diseñada con `frontend_stitch` + Google Stitch MCP bajo diseño **keyboard-driven**, **workflow-centric** (4 estaciones) y **súper didáctico** (Sweller / Vygotsky / CRA).

---

## 2. Invariantes No Negociables de BlueMeth

1. **Límite Duro de 20 Canales (`MAX_CHANNELS = 20`):** Toda la memoria del mezclador, voces de sampler/SF2 y estados DSP se reserva al inicializar el motor.
2. **Regla Real-Time Absoluta:** Prohibido llamar a `malloc`/`free`, locks bloqueantes (`mutex`), I/O de disco o logging síncrono dentro del callback de audio. Protección obligatoria contra *denormals* IEEE 754 (FTZ/DAZ) y sanitización de `NaN`/`Inf` en master.
3. **Presupuesto de Rendimiento:** Latencia objetivo ≤ 10–12 ms (`48 kHz`, `128`–`256` muestras en WASAPI), CPU < 25% con los 20 canales activos + cadena DSP, RAM base < 250 MB, 0 *xruns* sostenidos.
4. **Compuerta de Calificación de Librerías (`LQG`):** Ninguna librería externa gratuita ni banco de samples entra al código sin aprobar el filtro de licencia permisiva (`MIT`/`BSD`/`Apache-2.0`/`Zlib`/`Unlicense`/`CC0`), calidad sonora (`Jarvis_IA`/`viernes`), rendimiento (`Matematico`) y estrés (`Ultron`).
5. **Prioridad Didáctica y *Keyboard-Driven*:** Todas las acciones principales de composición deben poder ejecutarse 100% desde el teclado sin depender del ratón, con 3 niveles de andamiaje (*Guía / Fluido / Zen*) y 4 estaciones limpias (`1` Groove & Pads, `2` Armonía Viva, `3` Timeline 20ch, `4` Mezcla 20ch).
6. **Soberanía Humana (`GATE_H2`):** Toda implementación de código en `./daw_20ch` requiere autorización explícita previa del usuario vía **Licenciao**.

---

## 3. Fuentes de Verdad de BlueMeth

- `./daw_20ch/docs/00-arquitectura-bluemeth.md` — Arquitectura Windows-first, estructura del proyecto y presupuestos.
- `./daw_20ch/docs/01-calificacion-librerias-lqg.md` — Matriz LQG auditada de bibliotecas gratuitas.
- `./daw_20ch/docs/02-especificacion-motor-c11-y-pseudocodigo.md` — Formalización DSP, estructuras C11 y contratos IPC/FFI.
- `./daw_20ch/docs/03-interfaz-didactica-y-atajos-teclado.md` — Design DNA, 4 estaciones, mapa de atajos y pedagogía musical.
