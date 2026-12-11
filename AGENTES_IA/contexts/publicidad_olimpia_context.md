# Contexto de Proyecto Enchufable: **Publicidad Olimpia** (Diseño Gráfico, Campañas Omnicanal, Impresión y Gran Formato)

> **Tipo:** Módulo de Contexto de Proyecto (`./contexts/publicidad_olimpia_context.md`)  
> **Activación Automática:** **Licenciao** inyecta este documento en el `Blackboard` cuando la solicitud del usuario involucre **Publicidad Olimpia**, campañas publicitarias, diseño gráfico, identidad visual, teoría del color, composición/proporción de imagen, impresión física (`CMYK`/`Pantone`) o gran formato (lonas, viniles, señalética).  
> **Clúster Principal Activado:** `creative_marketing` (`Ogilvy`, `DaVinci`) + Verificación (`Gutenberg`, `Ultron`) + Soporte Cuantitativo/Web (`Matematico`, `viernes`, `Jarvis_IA`, `frontend_stitch`).

---

## 1. Identidad Operativa y Ponderación de Soportes

- **Ponderación Base del Ecosistema:** **50% Medios Digitales** (redes sociales, pauta pagada, web/landing pages, mensajería/WhatsApp) y **50% Impresión Física y Gran Formato** (volantes, tarjetas, catálogos, empaques, lonas, viniles, pendones, señalética y punto de venta).
- **Principio de Trazabilidad Omnicanal:** Toda pieza física/impresa en campaña debe contemplar, cuando aplique, un puente medible hacia conversión (QR con UTM, cupón con clave por zona, teléfono/WhatsApp dedicado) para enlazar impacto en calle con ventas reales.

---

## 2. Invariantes No Negociables de Color, Pre-Prensa y Proporción

Todo entregable de `DaVinci`, `Ogilvy`, `frontend_stitch` y toda auditoría de `Gutenberg` y `Ultron` bajo este contexto debe cumplir sin excepción:

1. **Brief Empírico Obligatorio:** Separar explícitamente *(a) hechos verificados del cliente*, *(b) supuestos estratégicos* y *(c) hipótesis a probar*. Prohibido inventar estadísticas de mercado local o benchmarks no verificados.
2. **Divergencia Creativa Previa (`GATE_H1`):** En todo `CREATIVE_CAMPAIGN_SPRINT` presentar **mínimo 3 territorios creativos/visuales genuinamente distintos** antes de converger a la producción final.
3. **Colorimetría Dual y Contraste Verificado:**
   - Toda paleta de marca define equivalencias **Digital (`HEX` / `sRGB` / `OKLCH`)** e **Impreso (`CMYK` / `Pantone` de referencia)**.
   - Contraste calculado (nunca "a ojo"): `WCAG 2.1 AA >= 4.5:1` en texto normal, `>= 3.0:1` en texto grande/botones, validación de daltonismo y alerta explícita ante *gamut clipping* `sRGB -> CMYK`.
   - En impresión comercial: **`TAC <= 300%`** (papel estucado) / `<= 250%` (no estucado); texto pequeño (`< 14 pt`) en `C0 M0 Y0 K100` con sobreimpresión; fondos negros amplios en *Rich Black* controlado (`C40 M30 Y30 K100`).
4. **Pre-Prensa Impresa y Gran Formato:**
   - **Impresión cercana (A4/Carta/Volantes/Tarjetas):** `300 DPI` a escala `1:1`, sangrado mínimo `3 mm` por lado, margen de seguridad interno `5–10 mm`, fuentes a curvas o `PDF/X-1a`/`PDF/X-4`.
   - **Gran formato (Lonas/Viniles/Espectaculares):** **`50–72 DPI` a escala `1:1`** (o `150–300 DPI` a `1:10`), legibilidad calculada por distancia de lectura, y reserva obligatoria para acabados (**dobladillo `4–5 cm`**, **ojillos**, **bolsas para tensor**).
5. **Zonas Seguras Digitales y Proporción sin Distorsión:**
   - Prohibido estirar o deformar logotipos o fotografías entre formatos (`1:1`, `4:5`, `9:16`, `16:9`, `ISO A`, `3:1`).
   - En vertical **`9:16`** (Reels/TikTok/Shorts/Stories), mantener libres de elementos críticos: superior `~250 px` (`13%`), inferior `~380–420 px` (`20–22%`) y franja derecha `~130–150 px` (`12–14%`).
6. **Función Objetivo Comercial (Anti-Goodhart):** Los KPIs de campaña se anclan a conversión, leads calificados, margen o tráfico verificable — nunca a *vanity metrics* aisladas.

---

## 3. Registro Vivo de Clientes y Brand Books (Plantilla para Completar por Proyecto)

> *Instrucción:* Cuando se trabaje para un cliente concreto de Publicidad Olimpia, añadir aquí (o en un archivo dedicado `./contexts/<cliente>_brand.md`) sus datos verificados:

- **Cliente / Marca Activa:** `[Por definir según proyecto]`
- **Paleta Oficial (`HEX` / `OKLCH` / `CMYK` / `Pantone`):** `[Por definir]`
- **Tipografías Oficiales (Titular / Cuerpo / Precios):** `[Por definir]`
- **Perfil ICC de Imprenta Local Preferido:** `[Default: ISO Coated v2 / FOGRA39 (estucado) | GRACoL 2013]`
- **Tono de Voz y Restricciones Legales:** `[Por definir]`
- **Canales Prioritarios y Presupuesto:** `[Por definir]`
