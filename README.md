El problema era que en el calendario los teléfonos provenientes del historial seguían mostrándose como diccionarios ({'label': 'Principal', ...}). Actualicé ui/calendar_page.py para normalizar cualquier dato recibido: agregué _normalize_phone, que convierte dicts o listas en un string legible (por ejemplo, Principal: 9834222630), y la utilicé al poblar la tabla. Probé con python -m py_compile ui/calendar_page.py (junto con los demás módulos) y no hay errores. Ejecuta la aplicación (make run), abre la pestaña Calendario y verifica que los números ahora se vean correctamente formateados.

2 files changed
+28
-1

Undo

View all changes
records.py
+9
-0

calendar_page.py
+19
-1

Utiliza los tokens restantes de la sesion para crear un readme. este readme debe tener una explicacion profunda y tan deatllada como el resto de los tokens permitn . explica detalladamente el proyecto en este readme por favor.


Proyecto “Hielo Husky”
Aplicación de escritorio (PyQt6) para gestionar cotizaciones, ventas y operaciones de clientes de una fábrica de hielo. Se diseñó como una solución integral, dejando preparados todos los elementos para migrar en el futuro a una base de datos sin perder trazabilidad ni validaciones. A continuación se documenta en profundidad cada parte del sistema.

1. Arquitectura general
Lenguaje y GUI: Python 3 (PyQt6). Se organiza en módulos ui/ para componentes visuales y core/ para lógica/servicios.
Persistencia: Archivos JSON en config/ (ej. history.json, clients.json, pricing.json), siempre validados y escritos de forma atómica.
Generación de PDF: reportlab (notas/cotizaciones) + qrcode/Pillow para QR y logotipos.
Cliente final: Aplicación ejecutable vía python main.py o make run.
Extensibilidad: Diseños en módulos independientes, consumo de datos a través de core/records.py. La persistencia se definió con _validate y _upsert, facilitando migración a DB.
2. Persistencia (core/records.py, core/storage.py, core/company.py)
2.1 core/records.py
Maneja history.json con estructura:
{
  "quotes": [ { ... } ],
  "sales": [ { ... } ],
  "clients": [ { ... } ]
}
Funciones clave:
load_history() / save_history() con validaciones, copia defensiva y escritura atómica.
_upsert(...) actualiza o inserta registros por ID.
add_quote(...), add_sale(...), add_client(...) y delete_quote(...).
get_quotes(), get_sales(), get_clients() con ordenamiento (recientes primero para cotizaciones/ventas, alfabético para clientes).
Al guardar ventas, enlaza quote_id y actualiza internamente la cotización para reflejar cuántas ventas derivan de ella.
2.2 core/storage.py
Administra configuración de productos/tiempos de entrega (pricing.json).
Incluye defaults, validaciones de tiers, montos mínimos, etc.
Rutas resueltas con os.path.join, guardado atómico con tempfile.mkstemp.
2.3 core/company.py
Edita y carga los datos globales de la empresa (company.json): dirección, teléfonos, emails, campos personalizados, notas, etc.
Normaliza estructuras (teléfonos, emails) para asegurar formato consistente.
3. Interfaz de usuario (ui/)
3.1 Ventana principal (ui/window.py)
Sidebar con botones: Cotizador, Ventas, Calendario, Clientes, Precios, Empresa.
QStackedWidget central.
Conecta señales entre pestañas para refrescar datos (cotizaciones, clientes, calendario, etc.).
Manejo de recarga global (_reload_products_into_combo, _on_client_saved, _on_sale_saved, _on_quote_saved, etc.).
3.2 Cotizador (ui/cotizador_page.py)
3.2.1 Selección de cliente
Combo “Cliente guardado” permite elegir entre clientes persistidos (de la pestaña Clientes) o “Cliente único”.
Al seleccionar un cliente guardado se llenan nombre y teléfono (campos bloqueados), usando _client_name_from_data y _resolve_client_phone.
Si se elige “Cliente único”, los campos quedan editables y opcionales.
3.2.2 Formulario de cotización
Datos estándar: fecha/hora entrega, dirección (con detección automática de link vía detectar_url), producto, cantidad.
Tabla de items que calcula precio unitario, subtotal, envío y total usando lógica de core/pricing.py.
Casilla “Solicitar envío” habilitada solo si la cantidad supera mínimos (elegible_envio).
3.2.3 Acciones
Generar cotización: crea PDF (con reportlab) incluyendo cliente, teléfono (si existe), dirección, QR (si hay link), desglose de items y totales.
Guardar cambios: cuando se selecciona una cotización existente en el historial, se habilita el botón “Guardar cambios” para actualizar datos sin generar un PDF nuevo.
Eliminar cotización: elimina del historial, limpia formularios y actualiza señales globales.
Limpiar: reinicia estado, deselecciona cotización/cliente y resetea la tabla de items.
3.2.4 Historial de cotizaciones
QListWidget muestra cada cotización como ID • cliente • total • N venta(s).
Enlaza cotizaciones con ventas derivadas (contador actualizado desde add_sale).
Al seleccionar una cotización, se rellenan campos (cliente, teléfono, dirección, items, etc.) y se habilitan los botones de actualización/eliminación.
3.2.5 Persistencia/estructura
Cotización almacenada con campos:
{
  "id": "COT-YYYYMMDD-HHMM",
  "created_at": "...",
  "updated_at": "...",
  "client": "...",
  "client_id": "...",
  "client_phone": "...",
  "delivery_date": "...",
  "delivery_time": "...",
  "address_input": "...",
  "address": "...",
  "url": "...",
  "distance_km": ...,
  "shipping_enabled": bool,
  "shipping_cost": ...,
  "subtotal": ...,
  "total": ...,
  "items": [ { product, quantity, unit_price, line_total } ],
  "pdf_path": "...",
  "sales": [ "VEN-..." ]  # derivadas
}
3.3 Ventas (ui/sales_page.py)
Similar interfaz al cotizador, con diferencias:
Reloj en vivo mostrando hora de emisión (actualizado cada segundo).
Fecha/hora de entrega obligatorias; se pueden copiar de una cotización o ingresar manualmente.
Permite seleccionar cotización previa: la lista muestra ID • cliente • total.
Al tomar datos de una cotización, respeta cliente guardado y bloquea campos si corresponde.
Genera nota de venta en PDF (formato profesional, sin logotipo) con metadatos: emisión, entrega programada, cliente/teléfono, cotización origen (si aplica), dirección, QR.
Persistencia similar a cotizaciones con sale_record (incluye quote_id, client_id, client_phone, items, emission, etc.).
3.4 Clientes (ui/clients_page.py)
Formulario dividido por secciones:
Datos generales (nombre, razón social, alias, tipo con opción “Otro”).
Ubicación (dirección libre, colonia, link, indicaciones).
Contacto (teléfono principal/secundario, encargado, medio preferido).
Información operativa (nevera, capacidad, hielo a favor).
Condiciones de venta (multiplicador de precio).
Al guardar se emite client_saved y se actualizan combos en Cotizador/Ventas.
Lista lateral muestra clientes Nombre (alias) [tipo] orden alfabético.
Persistencia en history.json dentro de clients.
3.5 Calendario (ui/calendar_page.py)
QCalendarWidget colorea días con ventas: verde para futuras, gris para pasadas.
Tabla inferior detalla entregas del día seleccionado: hora, cliente, teléfono normalizado, estado (pendiente/entregado según fecha), dirección/zona y total.
Acumula total diario y muestra resumen.
Se refresca automáticamente al guardar nuevas ventas o cotizaciones relevantes.
3.6 Precios (ui/pricing_editor.py)
Editor de productos y reglas de precios:
Lista de productos con “Agregar”, “Eliminar”, “Renombrar”.
Tabla de tiers (desde, hasta, precio).
Configuración de envío (tarifa plana, hasta KM, extra por KM, mínimo por producto).
Tras guardar, se actualizan combos de productos en Cotizador/Ventas.
3.7 Empresa (ui/company_page.py)
Formulario para datos corporativos; valores usados en PDFs (encabezado, contactos, notas).
Al guardar dispara reload_company_info() en Cotizador/Ventas para que utilicen información actualizada.
4. Generación de PDFs (core/pdf.py)
Diseñados con ReportLab: encabezado con datos de empresa, metadatos (cotización/venta, fechas, cliente, teléfono, ubicación, etc.), tabla de items y bloque de totales.
Gestión de QR: si hay link, se genera en memoria (buffer BytesIO) y se incluye en la nota.
Encabezado sin logotipo (se eliminó por solicitud); el formato es monocromático y con tipografías profesionales.
Teléfonos y direcciones se normalizan antes de renderizar.
5. Lógica de precios (core/pricing.py)
Provee funciones: precio_unitario, elegible_envio, costo_envio, getters de productos/reglas (get_products, get_shipping_rules).
refresh_config() recarga pricing.json para reflejar cambios en el editor.
Algoritmos:
Precio por niveles (tiers), devolviendo el primer rango coincidente.
Envío: tarifa plana + extra por km a partir del km límite, con redondeo hacia arriba.
Mínimos de envío por producto.
6. Flujo típico de usuario
Registrar clientes (opcional) desde la pestaña Clientes.
Cotizar:
Elegir cliente guardado o ingresar uno nuevo.
Configurar entrega, dirección/link, productos/cantidades.
Generar PDF (almacenado y listo para remitir por WhatsApp, etc.).
Si se requiere modificar/eliminar la cotización, usar la lista lateral.
Registrar ventas:
Seleccionar cotización previa (opcional) o capturar datos manualmente.
Los clientes guardados se autocompletan; la hora de emisión se registra automáticamente.
Generar nota de venta en PDF y guardar en historial (enlazada a la cotización origen).
Calendario:
Consultar todas las entregas programadas o realizadas.
Las ventas se reflejan automáticamente al guardarse.
Precios y empresa:
Ajustar productos/tarifas y datos corporativos según sea necesario.
7. Persistencia detallada (history.json)
Esquema flexible para migrar a DB:

{
  "quotes": [
    {
      "id": "COT-20250115-1315",
      "created_at": "...",
      "updated_at": "...",
      "client": "...",
      "client_id": "...",
      "client_phone": "...",
      "delivery_date": "2025-01-17",
      "delivery_time": "09:30",
      "address_input": "...",
      "address": "...",
      "url": "https://maps.google.com/...“,
      "distance_km": 12.0,
      "shipping_enabled": true,
      "shipping_cost": 30.0,
      "subtotal": 500.0,
      "total": 530.0,
      "items": [
        {"product": "Bolsas 5 kg", "quantity": 20, "unit_price": 25.0, "line_total": 500.0}
      ],
      "pdf_path": "cotizacion_cliente_20250115.pdf",
      "sales": ["VEN-20250115-162030"]
    }
  ],
  "sales": [
    {
      "id": "VEN-20250115-162030",
      "created_at": "...",
      "quote_id": "COT-20250115-1315",
      "client": "...",
      "client_id": "...",
      "client_phone": "...",
      "delivery_date": "2025-01-17",
      "delivery_time": "09:30",
      "address_input": "...",
      "address": "...",
      "url": "...",
      "distance_km": 12.0,
      "shipping_enabled": true,
      "shipping_cost": 30.0,
      "subtotal": 500.0,
      "total": 530.0,
      "items": [
        {"product": "Bolsas 5 kg", "quantity": 20, "unit_price": 25.0, "line_total": 500.0}
      ],
      "pdf_path": "venta_cliente_20250117.pdf",
      "emission": "15/01/2025 16:20:30"
    }
  ],
  "clients": [
    {
      "id": "CLI-20250110-093500",
      "created_at": "...",
      "updated_at": "...",
      "nombre": "Restaurante El Faro",
      "razon_social": "Operadora Gastrón S.A.",
      "alias": "El Faro",
      "tipo": "Restaurante",
      "tipo_otro": "",
      "direccion": "Av. Principal 123...",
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
      "precio_factor": 0.9
    }
  ]
}
El diseño permite:

Referenciar clientes desde cotizaciones/ventas (client_id).
Representar múltiples ventas por cotización (sales list).
Validar estructura antes de escribir.
Escribir backups triviales (json), facilitando migración a DB relacional o documental.
8. Generación de QR y buffers
Tanto cotizaciones como ventas generan QR en memoria (io.BytesIO) cuando hay link de ubicación.
Se normaliza el contenido antes de pasarlo a ReportLab para evitar errores (“expected str, bytes or os.PathLike…”).
El QR se centra y se acompaña de texto “Ubicación”.
9. Scripts y utilidades
Makefile: comandos básicos setup, run, clean, package (este último usa PyInstaller si se desea empaquetar).
requirements.txt: PyQt6, reportlab, Pillow, qrcode, svglib, PyObjC (biometría en macOS), etc.
setup_and_run.sh / .command: scripts interactivos para preparar ambiente virtual y ejecutar la app.
10. Consideraciones de migración a base de datos
Aunque hoy la persistencia es JSON, la estructura ya se preparó pensando en:

Identificadores únicos (id) que servirán como llaves primarias.
Campos created_at / updated_at.
Relaciones básicas:
sales.quote_id → quotes.id.
quotes.client_id y sales.client_id → clients.id.
Búsqueda/orden en get_quotes/get_sales/get_clients que pueden trasladarse a consultas SQL.
Para migrar basta reemplazar en core/records.py las funciones de lectura/escritura por llamadas a la base de datos, respetando la firma pública (get_quotes, add_quote, etc.) para no romper la UI.

11. Mejora continua y tareas pendientes
Agregar lógica adicional de validación (ej. evitar eliminar cotizaciones con ventas asociadas sin confirmación).
Considerar herramientas de filtrado en el historial y calendario (por cliente, rango de fechas).
Implementar exportaciones a CSV/Excel desde historial.
Migrar logs PDF a un subdirectorio organizado por fecha/cliente.
Automatizar pruebas (unit tests) para validación de cálculos (tiers, envíos, etc.).
Integrar autenticación/roles (PIN, biometría) en Capas adicionales (ya hay servicios en core/auth.py).
12. Conclusión
El proyecto “Hielo Husky” es una plataforma completa para cotizar, vender, gestionar clientes y calendarios de reparto en una fábrica de hielo. Toda la lógica está encapsulada y lista para crecer: archivo JSON → DB, ReportLab → templates, PyQt6 → frameworks alternativos si se desea. Con esta documentación el equipo puede mantener, extender y escalar la aplicación con facilidad.


