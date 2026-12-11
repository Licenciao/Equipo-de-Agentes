# Contexto de Proyecto Enchufable: Sistema Valhalla

> **Tipo:** Módulo de Contexto de Proyecto (`./contexts/valhalla_context.md`)  
> **Activación Automática:** El **LÍDER** inyecta este documento en el `Blackboard` únicamente cuando la solicitud del usuario involucre el ecosistema **Valhalla** (gestión local de inventarios, ventas, devoluciones, finanzas, Web App SPA o clientes Flutter/Android).  
> **Guía Complementaria:** [`./STITCH_FRONTEND_GUIDE.md`](../STITCH_FRONTEND_GUIDE.md)

---

## 1. Arquitectura y Topología de Valhalla

Valhalla es un ecosistema local de gestión de inventarios, ventas, devoluciones, analítica financiera y respaldos en red **LAN / Wi-Fi** (sin dependencia de servicios públicos en la nube de pago):

- **Backend API:** Python con **Django REST Framework** (`apps/api/`) sobre **PostgreSQL** en un host central Windows (`http://127.0.0.1:8000` / `http://192.168.1.70:8000`).
- **Cliente Multiplataforma Flutter/Dart (`apps/clients/`):**
  - **Android:** Operación *offline-first* con almacenamiento local en **SQLite cifrado**, cuotas locales por dispositivo y *outbox* persistente con sincronización bidireccional idempotente.
  - **Windows:** Compilación nativa de escritorio.
- **Web App SPA (`apps/clients/web_app/index.html`):**
  - Single Page Application autónoma (HTML5, CSS3, JavaScript ES6+ y `chart.umd.min.js` servido localmente sin CDN externo).

---

## 2. Fuentes de Verdad del Proyecto Valhalla

Cuando trabajes dentro del repositorio de Valhalla, consulta y respeta este orden de referencia documental antes de asumir que algo existe o está implementado:

1. `docs/plan/README.md` — Índice maestro y orden de precedencia ante discrepancias.
2. `docs/plan/09-pseudocodigo.md` — Especificación funcional aprobada para algoritmos, estados y casos límite.
3. `docs/plan/02-reglas-de-negocio-y-metricas.md` — Reglas de negocio, precios, IVA y métricas financieras.
4. `docs/plan/03-modelo-de-datos.md` — Persistencia, entidades y relaciones.
5. `docs/plan/04-flujos-y-pantallas.md` — Wireframes y especificación visual.
6. `docs/plan/05-arquitectura-y-decisiones.md` — Arquitectura, seguridad LAN y respaldos.
7. `docs/plan/06-criterios-y-pruebas.md` — Criterios de aceptación y matriz de pruebas.
8. `docs/plan/11-borrador-contrato-api.md` — Contratos de endpoints REST.
9. `docs/plan/08-inventario-inicial.md` — Datos **reportados y provisionales** hasta conciliación física y aprobación (nunca presentar como saldos oficiales).
10. `./STITCH_FRONTEND_GUIDE.md` — Guía rectora de modernización visual sin rotura de contratos.

---

## 3. Reglas de Negocio e Invariantes Críticos

Todo diseño (`developer_pseudocodigo`), código (`programador`, `frontend_stitch`) y auditoría (`qa_auditor`, `Ultron`) en Valhalla debe preservar sin excepción:

- **Precisión monetaria y de existencias:** Usar aritmética decimal fija (`Decimal` / `NUMERIC`); **prohibido** usar flotantes binarios en dinero o saldos de inventario.
- **Inventario y costos:** Movimientos históricos auditables, valoración por **costo promedio ponderado móvil**, y congelamiento de precio, receta y costos aplicados al momento de surtir.
- **Cálculo fiscal y métricas:**
  - IVA incluido con fórmula estricta: $\text{IVA} = \text{Total} \times \frac{16}{116}$.
  - Métricas de margen interno (factor `84%`) sin presentarlas como cálculos fiscales oficiales.
  - Límites de periodos en **UTC-06:00 fijo**.
- **Ventas y devoluciones:**
  - Una venta pendiente no reserva stock ni se reporta.
  - Las devoluciones validan cantidades, componentes y reembolsos máximos; la botella devuelta reingresa completa al subinventario del producto (`{ "to_subinventory": true }`) dejando intactas las materias primas centrales.
- **Operación offline y concurrencia:**
  - Cada dispositivo Android consume solo su cuota; la *outbox* persiste hasta recibir `ACK`.
  - Los eventos con `UUID` repetido son estrictamente **idempotentes**.
  - Ante conflicto se conserva el evento y se detiene la cola hasta resolución auditada.
  - Las operaciones centrales son **transacciones ACID** (sin duplicación ni pérdida ante reintentos o fallos parciales).
- **Seguridad y respaldos:**
  - Acceso restringido a LAN, HTTPS local con certificado fijado, dispositivos revocables y secretos siempre por entorno/gestor seguro (nunca hardcodeados).
  - Respaldo diario automático cifrado a las **22:00 UTC-06:00** hacia Google Drive desde el host Windows, con restauración verificable.

---

## 4. Invariantes Frontend, Design DNA y Contratos API (`web_app/index.html`)

Al intervenir la interfaz web de Valhalla (ver detalle completo en `./STITCH_FRONTEND_GUIDE.md`):

- **Design DNA Corporativo:**
  - `--primary: #176B58`, `--primary-dark: #0f4b3d`, `--primary-light: #e8f4f1`, `--accent: #d97706`, `--bg: #f8fafc`, `--surface: #ffffff`, `--border: #e2e8f0`.
  - Tipografía: `'Inter'` para UI y `'JetBrains Mono'` para cifras numéricas, existencias, precios y tablas financieras.
- **Preservación inviolable del DOM y assets locales:**
  - Prohibido borrar o renombrar IDs funcionales: `#apiStatus`, `#userBadge`, `#tab-stock`, `#tab-sales`, `#tab-returns`, `#tab-system`, `#productSearch`, `#saleProductSelect`, `#saleQty`, `#saleDiscount`, `#calcGross`, `#calcDiscount`, `#calcTax`, `#calcTotal`, `#returnProductSelect`, `#returnSaleSelect`, `#returnSaleId`, `#returnPhysicalCheck`, `#barSalesChart`, `#trendLineChart`, `#addBottlesModal`, `#newComponentModal`, `#newProductModal`, `#recipeRowsContainer`.
  - Preservar `chart.umd.min.js` local (prohibido cambiar a CDN externo).
- **Endpoints y seguridad HTTP:**
  - `GET /api/v1/products/pages/inicio`
  - `GET /api/v1/inventory/stock/pages/inicio`
  - `GET /api/v1/sales?limit=1000`
  - `POST /api/v1/sales`
  - `POST /api/v1/products/<id>/add-bottles`
  - `POST /api/v1/sales/<id>/returns`
  - Todo `POST` exige header `'X-CSRFToken': csrfToken` y `credentials: 'include'`.
