# Proyecto “Hielo Husky”

Aplicación de escritorio (PyQt6) para gestionar cotizaciones, ventas y operaciones de clientes de una fábrica de hielo. Se diseñó como una solución integral, dejando preparados todos los elementos para migrar en el futuro a una base de datos sin perder trazabilidad ni validaciones. A continuación se documenta en profundidad cada parte del sistema.

---

## 1. Arquitectura general

- **Lenguaje y GUI**: Python 3 + PyQt6. El código se organiza en módulos `ui/` para componentes visuales y `core/` para lógica o servicios.
- **Persistencia**: Archivos JSON en `config/` (`history.json`, `clients.json`, `pricing.json`…), siempre validados y escritos de forma atómica.
- **PDF y QR**: `reportlab` para los documentos, `qrcode` + `Pillow` para generar códigos QR, y normalización de buffers para evitar errores con `reportlab`.
- **Ejecución**: `python main.py` o `make run`. El `Makefile` ofrece también `setup`, `clean` y `package`.
- **Extensibilidad**: Todas las operaciones se exponen desde `core/records.py`; basta sustituir las funciones de lectura/escritura para migrar a base de datos sin cambiar la UI.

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

---

## 3. Interfaz de usuario

### 3.1 Ventana principal (`ui/window.py`)

- Sidebar con botones: **Cotizador**, **Ventas**, **Calendario**, **Clientes**, **Precios**, **Empresa**.
- Cada botón controla una página de un `QStackedWidget`.
- Las pestañas se comunican mediante señales centralizadas en la ventana principal (`_on_quote_saved`, `_on_sale_saved`, `_on_client_saved`, etc.).

### 3.2 Cotizador (`ui/cotizador_page.py`)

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

### 3.3 Ventas (`ui/sales_page.py`)

- Similar al cotizador, con un reloj que actualiza la hora de emisión cada segundo.
- Permite seleccionar cotización previa: rellena los campos, respeta clientes guardados y bloquea edición si corresponde.
- Genera nota de venta (PDF) con emisión, entrega programada, cliente/teléfono, cotización origen y QR.
- Guarda en `history.json` con `quote_id` y `client_id` enlazados.

### 3.4 Clientes (`ui/clients_page.py`)

- Formulario dividido en secciones: datos generales, ubicación, contacto, información operativa y condiciones de venta.
- Lista lateral ordenada alfabéticamente; seleccionar un cliente permite editarlo.
- Al guardar se emite `client_saved` y las pestañas Cotizador/Ventas refrescan sus combos.

### 3.5 Calendario (`ui/calendar_page.py`)

- `QCalendarWidget` con colores: verde para entregas futuras, gris para realizadas.
- Tabla muestra hora, cliente, teléfono normalizado, estado (pendiente/entregado), dirección/zona y total del día seleccionado.
- Cualquier nueva venta o actualización refresca el calendario automáticamente.

### 3.6 Precios (`ui/pricing_editor.py`)

- Editor de productos y reglas de envío. Tras guardar, la UI recarga combos de productos.

### 3.7 Empresa (`ui/company_page.py`)

- Captura datos corporativos (dirección, teléfonos, emails, campos extra) que se reflejan en PDFs.

---

## 4. PDFs y QR (`core/pdf.py`)

- Encabezado textual y tabla de metadatos (cotización/venta, emisiones, cliente, teléfonos, ubicación, etc.).
- Tabla de artículos estilizada (sin logo, monocromática) + bloque de totales.
- Los QR se generan en memoria y se insertan únicamente si hay link de ubicación.
- Se normalizan teléfonos/direcciones antes de renderizar para evitar formatos anómalos.

---

## 5. Flujo de uso

1. **Clientes** (opcional): registrar datos en la pestaña Clientes.
2. **Cotizaciones**: elegir cliente guardado o único, capturar datos y generar PDF. El historial permite reabrir/editar/eliminar.
3. **Ventas**: crear nota de venta (con o sin cotización previa). Las ventas se enlazan a cotizaciones y aparecen en el calendario.
4. **Calendario**: visualizar agenda de entregas futuras/pasadas.
5. **Precios** y **Empresa**: ajustar configuraciones globales según sea necesario.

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

---

## 8. Conclusión

“Hielo Husky” ofrece una solución completa para cotizaciones, ventas, agenda de entregas y manejo de clientes en un negocio de hielo. La arquitectura modular, la persistencia validada y la generación de documentos profesionales permiten que la aplicación escale fácilmente: basta con sustituir `core/records.py` por llamadas a una base de datos para llevarla a producción, mantener auditorías y continuar evolucionando sin reescribir la UI.
