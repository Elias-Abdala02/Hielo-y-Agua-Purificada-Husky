# Proyecto “Hielo Husky”

Aplicación de escritorio (PyQt6) para gestionar cotizaciones, ventas y operaciones de clientes de una fábrica de hielo. Se diseñó como una solución integral, dejando preparados todos los elementos para migrar en el futuro a una base de datos sin perder trazabilidad ni validaciones. A continuación se documenta en profundidad cada parte del sistema.

---

## 1. Arquitectura general

- **Lenguaje y GUI**: Python 3 + PyQt6. El código se organiza en módulos `ui/` para componentes visuales y `core/` para lógica o servicios.
- **Persistencia**: PostgreSQL (SQLAlchemy). Todos los catálogos, cotizaciones, ventas, inventario y saldos de "hielo a favor" se almacenan en la base; los archivos `config/*.json` ya no se utilizan.
- **PDF y QR**: `reportlab` para los documentos, `qrcode` + `Pillow` para generar códigos QR, y normalización de buffers para evitar errores con `reportlab`.
- **Ejecución**: `python main.py` o `make run`. El `Makefile` ofrece también `setup`, `clean` y `package`.
- **Extensibilidad**: Todas las operaciones se exponen desde `core/records.py`; basta sustituir las funciones de lectura/escritura para migrar a base de datos sin cambiar la UI.
- **Analítica**: El dashboard centraliza métricas en tiempo real (ventas, entregas, clientes, finanzas y logística) y es la vista predeterminada al iniciar la aplicación.

### 1.1 Entorno de base de datos

- Para una instalación nueva, ejecuta `make db-up-dev` con Docker Compose. Se crea un `.env` privado con una contraseña PostgreSQL aleatoria y se inicia la base local. Luego ejecuta `make setup` y `make run`. Si usas Podman Compose, añade `COMPOSE="podman compose"` al comando de base.
- `make configure` también puede crear el archivo sin iniciar la base. Nunca sobrescribe un `.env` existente. `.env.example` solo documenta las variables; no contiene credenciales.
- Si vienes de una versión anterior, guarda tu `.env` fuera del repositorio antes de actualizar y restáuralo después. Para trasladar la misma instalación, transfiere en privado la configuración y respalda/restaura la base por separado. Generar otro `.env` no cambia la contraseña de un volumen PostgreSQL existente. Si la contraseña anterior se publicó, cámbiala en la base junto con la configuración.
- El token `HUSKY_APP_TOKEN` generado localmente se guarda también en la base; conserva ambos juntos al migrar. Para el primer inicio de sesión usa el ID y la contraseña temporal del administrador definidos en tu `.env`. La aplicación pide cambiar esa contraseña al entrar por primera vez.

---

## 2. Persistencia y configuración

### 2.1 `core/records.py`

Gestiona `history.json` con tres colecciones:

```json
{
  "quotes": [ { … } ],
  "sales":  [ { … } ],
  "clients": [ { … } ]
}
```

Funciones clave:

- `load_history()` / `save_history()` validan y escriben atómicamente.
- `_upsert()` permite actualizar o insertar registros por `id`.
- `add_quote`, `add_sale`, `add_client`, `delete_quote`, más getters ordenados (`get_quotes`, `get_sales`, `get_clients`).
- Las ventas enlazan con cotizaciones (`quote_id`) y actualizan la lista `sales` dentro de cada cotización.

### 2.2 `core/storage.py`

Administra `pricing.json`: productos, escalas de precios (tiers), reglas de envío y tiempo mínimo entre entregas. Incluye defaults y sanitiza valores en cada guardado.

### 2.3 `core/company.py`

Guarda datos globales de la empresa (`company.json`): dirección, teléfonos, emails, notas, y campos personalizados. La UI consulta esta información para generar PDFs con los datos corporativos actualizados.

### 2.4 `core/favor.py`

Administra los saldos de “hielo a favor” por cliente y producto en `favor.json`. Ofrece utilidades para sumar o restar stock según las ventas registradas, descartar clientes sin saldo y mantener metadatos como el nombre comercial del producto. Todas las actualizaciones son atómicas y se integran con la pestaña HaF y el Dashboard.

---

## 3. Interfaz de usuario

### 3.1 Ventana principal (`ui/window.py`)

- Sidebar con botones: **Dashboard**, **Cotizador**, **Ventas**, **Calendario**, **Clientes**, **HaF**, **Inventario**, **Precios**, **Empresa**.
- El Dashboard es la vista inicial y todas las páginas viven en un `QStackedWidget` que se sincroniza con el menú lateral.
- Las pestañas se comunican mediante señales centralizadas en la ventana principal (`_on_quote_saved`, `_on_sale_saved`, `_on_client_saved`, etc.), lo que permite refrescar métricas, calendarios y saldos sin reiniciar la aplicación.

### 3.2 Dashboard (`ui/dashboard_page.py`)

- Presenta métricas en tiempo real de ventas (totales día/semana/mes, promedio por cliente, producto más vendido), entregas (entregadas, pendientes, canceladas, distancia promedio), clientes (nuevos del mes, frecuentes, con hielo a favor), finanzas (ingresos vs. costos y margen) y logística (km y costo promedio por envío).
- Incluye un gráfico de línea que resume la evolución de ventas de los últimos días y una tabla con el top de zonas/colonias por facturación.
- Se refresca automáticamente cada vez que se guarda una venta, se actualiza un cliente o se modifican inventarios/HaF.

### 3.3 Cotizador (`ui/cotizador_page.py`)

1. **Selección de cliente**
   - Combo “Cliente guardado” ofrece todos los clientes persistidos (o “Cliente único”).
   - Al elegir cliente guardado se rellenan nombre y teléfono automáticamente, bloqueando los campos para evitar inconsistencias.
   - Con “Cliente único” los campos quedan opcionales; el teléfono se añade solo si existe.

2. **Cotización**
   - Formulario con fecha/hora de entrega, dirección (con detección de link a Google Maps), productos y cantidades.
   - Tabla de artículos calcula precio unitario, subtotal, envío y total usando `core/pricing`.
   - Casilla “Solicitar envío” se habilita según mínimos configurados.

3. **Acciones**
   - **Generar cotización**: crea PDF profesional (ReportLab) con datos del cliente, teléfonos, QR si hay link, desglose de artículos y totales.
   - **Guardar cambios**: habilitado al seleccionar una cotización existente, actualiza los datos sin regenerar PDF.
   - **Eliminar cotización**: la quita de `history.json`, refresca listas y resetea el formulario.
   - **Historial**: `QListWidget` muestra `ID • cliente • total • ventas`. Permite cargar cotizaciones para edición o eliminación.

4. **Registro**
   Los campos persistidos incluyen `client_id`, `client_phone`, `delivery_date`, `delivery_time`, dirección, URL, distancia, `sales` enlazadas, etc.

### 3.4 Ventas (`ui/sales_page.py`)

- Similar al cotizador, con un reloj que actualiza la hora de emisión cada segundo.
- Permite seleccionar cotización previa: rellena los campos, respeta clientes guardados y bloquea edición si corresponde.
- Genera nota de venta (PDF) con emisión, entrega programada, cliente/teléfono, cotización origen y QR.
- Guarda en `history.json` con `quote_id` y `client_id` enlazados.
- Si el cliente tiene hielo a favor activo, la venta incrementa automáticamente su saldo en `favor.json`.

### 3.5 Clientes (`ui/clients_page.py`)

- Formulario dividido en secciones: datos generales, ubicación, contacto, información operativa y condiciones de venta.
- Lista lateral ordenada alfabéticamente; seleccionar un cliente permite editarlo.
- Al guardar se emite `client_saved` y las pestañas Cotizador/Ventas refrescan sus combos.
- Permite marcar clientes con hielo a favor y ver un resumen de su saldo disponible directamente en la barra de estado del formulario.

### 3.6 Calendario (`ui/calendar_page.py`)

- `QCalendarWidget` con colores: verde para entregas futuras, gris para realizadas.
- Tabla muestra hora, cliente, teléfono normalizado, estado (pendiente/entregado), dirección/zona y total del día seleccionado.
- Cualquier nueva venta o actualización refresca el calendario automáticamente.

### 3.7 Inventario (`ui/inventory_page.py`)

- Sincroniza la lista de productos con la configuración de precios y permite agregar/renombrar/eliminar productos desde la misma interfaz.
- Registra entradas (producido/comprado) y salidas autorizadas, calculando costos por unidad, manteniendo un historial de plantillas rápidas y refrescando el Dashboard tras cada movimiento.
- Las salidas requieren autorización (biometría/PIN) y las acciones se reflejan en la tabla de resumen de productos.

### 3.8 HaF (`ui/favor_page.py`)

- Muestra en una tabla a todos los clientes con hielo a favor, agrupando las existencias por producto y actualizando los saldos en tiempo real.
- Permite seleccionar cliente/producto y registrar entregas que descuentan automáticamente el stock disponible, con control de máximos y mensajes de estado.
- Se alimenta de `core/favor.py`, que acumula las ventas de clientes marcados con “permitir hielo a favor”.

### 3.9 Precios (`ui/pricing_editor.py`)

- Editor de productos y reglas de envío. Tras guardar, la UI recarga combos de productos.

### 3.10 Empresa (`ui/company_page.py`)

- Captura datos corporativos (dirección, teléfonos, emails, campos extra) que se reflejan en PDFs.

---

## 4. PDFs y QR (`core/pdf.py`)

- Encabezado textual y tabla de metadatos (cotización/venta, emisiones, cliente, teléfonos, ubicación, etc.).
- Tabla de artículos estilizada (sin logo, monocromática) + bloque de totales.
- Los QR se generan en memoria y se insertan únicamente si hay link de ubicación.
- Se normalizan teléfonos/direcciones antes de renderizar para evitar formatos anómalos.

---

## 5. Flujo de uso

1. **Dashboard**: revisar métricas generales antes de operar (ventas recientes, zonas, inventario, etc.).
2. **Clientes** (opcional): registrar o actualizar datos y marcar quiénes tienen hielo a favor.
3. **Cotizaciones**: elegir cliente guardado o único, capturar datos y generar PDF. El historial permite reabrir/editar/eliminar.
4. **Ventas**: crear notas (con o sin cotización previa). Las ventas alimentan el calendario, las métricas y los saldos de hielo a favor.
5. **Inventario**: registrar producción o compras y, cuando corresponda, autorizar salidas especiales.
6. **HaF**: entregar stock pendiente a clientes con saldo, manteniendo trazabilidad de cada producto.
7. **Calendario**: visualizar agenda de entregas futuras/pasadas.
8. **Precios** y **Empresa**: ajustar configuraciones globales según sea necesario.

---

## 6. Estructura de `history.json`

Ejemplo de registros:

```json
{
  "quotes": [
    {
      "id": "COT-20250115-1315",
      "created_at": "2025-01-15T13:15:00",
      "updated_at": "2025-01-16T09:00:00",
      "client": "Restaurante El Faro",
      "client_id": "CLI-20250110-093500",
      "client_phone": "Principal: 9834222630",
      "delivery_date": "2025-01-17",
      "delivery_time": "09:30",
      "address_input": "Av. Principal 123...",
      "address": "Av. Principal 123",
      "url": "https://maps.google.com/...",
      "distance_km": 12.0,
      "shipping_enabled": true,
      "shipping_cost": 30.0,
      "subtotal": 500.0,
      "total": 530.0,
      "items": [
        {"product": "Bolsas 5 kg", "quantity": 20, "unit_price": 25.0, "line_total": 500.0}
      ],
      "pdf_path": "cotizacion_el_faro_20250115.pdf",
      "sales": ["VEN-20250115-162030"]
    }
  ],
  "sales": [
    {
      "id": "VEN-20250115-162030",
      "created_at": "2025-01-15T16:20:30",
      "quote_id": "COT-20250115-1315",
      "client": "Restaurante El Faro",
      "client_id": "CLI-20250110-093500",
      "client_phone": "Principal: 9834222630",
      "delivery_date": "2025-01-17",
      "delivery_time": "09:30",
      "address_input": "Av. Principal 123...",
      "address": "Av. Principal 123",
      "url": "https://maps.google.com/...",
      "distance_km": 12.0,
      "shipping_enabled": true,
      "shipping_cost": 30.0,
      "subtotal": 500.0,
      "total": 530.0,
      "items": [
        {"product": "Bolsas 5 kg", "quantity": 20, "unit_price": 25.0, "line_total": 500.0}
      ],
      "pdf_path": "venta_el_faro_20250117.pdf",
      "emission": "15/01/2025 16:20:30"
    }
  ],
  "clients": [
    {
      "id": "CLI-20250110-093500",
      "created_at": "2025-01-10T09:35:00",
      "updated_at": "2025-01-12T11:15:00",
      "nombre": "Restaurante El Faro",
      "razon_social": "Operadora Gastrón S.A.",
      "alias": "El Faro",
      "tipo": "Restaurante",
      "tipo_otro": "",
      "direccion": "Av. Principal 123",
      "colonia": "Centro",
      "link": "https://maps.google.com/...",
      "indicaciones": "Frente a Oxxo",
      "telefono": "Principal: 9834222630",
      "telefono_sec": "",
      "contacto": "Juan Pérez",
      "medio": "WhatsApp",
      "tiene_nevera": true,
      "capacidad_nevera": "150 kg",
      "permitido_favor": false,
      "precio_factor": 0.90
    }
  ]
}
```

La estructura está lista para migrar a base de datos relacional o documental manteniendo las mismas llaves.

---

## 7. Consideraciones y tareas futuras

- Validar eliminaciones (por ejemplo, evitar borrar cotizaciones con ventas asociadas sin confirmación).
- Filtros en el historial y calendario (por cliente, rango de fechas).
- Exportación CSV/Excel para reportes.
- Almacenar PDFs en subdirectorios organizados (fecha/cliente).
- Pruebas unitarias para lógica de precios y cálculos de envío.
- Integrar autenticación avanzada (PIN, biometría) aprovechando `core/auth.py`.
- Registrar conductor/vehículo en las ventas para completar las métricas de logística.
- Permitir saldos iniciales o ajustes masivos de HaF desde la interfaz.

---

## 8. Conclusión

“Hielo Husky” ofrece una solución completa para cotizaciones, ventas, agenda de entregas, inventario y manejo de clientes (incluyendo saldos de hielo a favor) en un negocio de hielo. La arquitectura modular, la persistencia validada y el dashboard de métricas permiten que la aplicación escale fácilmente: basta con sustituir `core/records.py` por llamadas a una base de datos para llevarla a producción, mantener auditorías y continuar evolucionando sin reescribir la UI.
