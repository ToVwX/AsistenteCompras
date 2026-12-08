# Plan maestro de trabajo - Entrega 2

**Proyecto:** Asistente inteligente de compras de perifericos (CompraTech)  
**Estado:** Borrador editable para revision del equipo  
**Version:** 0.2  
**Fecha de estructuracion:** 14 de octubre de 2026  
**Responsable de mantener este plan:** `[POR DEFINIR]`  
**Fecha oficial vigente de entrega:** `[POR CONFIRMAR: el documento base indica 09 de octubre de 2026]`

---

## 0. Como editar este documento

Este plan distingue lo confirmado de lo que el equipo todavia debe decidir:

- **[CONFIRMADO]:** requisito que aparece en los documentos del proyecto o en el codigo actual.
- **[RECOMENDADO]:** propuesta de estructura para reducir riesgo y retrabajo.
- **[POR DEFINIR]:** espacio que debe completar o modificar el equipo.
- **[FUERA DE ALCANCE E2]:** elemento reservado para entregas posteriores.

Regla de cambio: cuando se cierre una decision, sustituir `[POR DEFINIR]` por la decision final, agregar la fecha y registrar el cambio en la seccion 18.

---

## 1. Entendimiento del objetivo

### 1.1 Objetivo de esta etapa

Estructurar la evolucion del prototipo de la Entrega 1 hacia un sistema con:

1. Representacion del conocimiento del dominio de perifericos.
2. Recuperacion aumentada por generacion (RAG) con una base vectorial.
3. Un sistema basado en reglas (SBR) para decisiones deterministicas.
4. Un modulo probabilistico sencillo basado en el teorema de Bayes.
5. Un microservicio de gestion con Django y Django REST Framework (DRF).
6. Integracion documentada entre Django/DRF y el microservicio FastAPI del agente.
7. Evidencias completas de Sprint 3 y Sprint 4 en JIRA.

### 1.2 Resultado final esperado

Al terminar la Entrega 2, el usuario debe poder conversar con CompraTech y recibir una recomendacion sustentada en documentos del dominio. Durante la misma solicitud, el sistema debe poder aplicar reglas de negocio, usar un modulo probabilistico cuando exista incertidumbre y registrar la interaccion en el servicio de gestion.

### 1.3 Destinatarios

- Usuario final: persona que busca orientacion para elegir perifericos.
- Equipo de desarrollo: responsable de implementar, probar y documentar.
- Docente/evaluador: valida requisitos tecnicos, evidencia Scrum y demostracion funcional.
- Administrador: consulta conversaciones, auditoria y configuracion de reglas desde Django.

---

## 2. Punto de partida y brecha de la Entrega 2

### 2.1 Base actual confirmada

El proyecto actual ya contiene:

- Agente conversacional con LangChain.
- Proveedor LLM mediante Groq y un modo mock para pruebas.
- Microservicio FastAPI con `/chat`, `/health` y borrado de sesion.
- Memoria temporal por `session_id`.
- Tool deterministica de compatibilidad.
- Interfaz web de chat.
- Pruebas basicas de API y restricciones de dominio.
- Documentacion de ejecucion local.

### 2.2 Elementos que faltan para cumplir la Entrega 2

| Brecha | Estado inicial | Resultado requerido |
|---|---|---|
| Modelo del conocimiento | No existe como artefacto formal | Mapa conceptual, red semantica y fuentes definidas |
| Base documental | No hay corpus versionado | Documentos limpios, trazables y aprobados |
| Ingesta RAG | No existe | Carga, limpieza, fragmentacion, embeddings e indexacion |
| Base vectorial | No existe | Persistencia local reproducible y consulta por similitud |
| Retriever/cadena RAG | No existe | Respuestas fundamentadas con fuentes recuperadas |
| Sistema de reglas | Existe una tool aislada | Hechos, reglas, motor, explicacion y pruebas |
| Modulo Bayes | No existe | Caso de uso, probabilidades, umbral y ruta resultante |
| Django/DRF | No existe | Usuarios, conversaciones, auditoria, reglas y API REST |
| Contrato entre servicios | No existe | Endpoints, esquemas, errores, timeout y trazabilidad |
| Evidencia Scrum | `[POR VERIFICAR]` | Sprint 3 y 4 cerrados con evidencia completa |

---

## 3. Alcance de la Entrega 2

### 3.1 Incluido

- Dominio limitado a compras de perifericos y accesorios relacionados.
- Corpus controlado y versionado.
- RAG con recuperacion semantica.
- Reglas deterministicas para restricciones y compatibilidad.
- Bayes para un caso sencillo de incertidumbre.
- FastAPI como servicio de agente/inferencia.
- Django/DRF como servicio de gestion.
- Catalogo administrable de productos, imagenes, precios observados y fuentes.
- Capacidades especializadas (skills/tools) para recomendar, comparar, validar compatibilidad y explicar resultados.
- Persistencia de conversaciones, auditoria y configuracion de reglas.
- Pruebas unitarias, de integracion y de contrato.
- Documentacion tecnica, evidencia JIRA y guion de demostracion.

### 3.2 Fuera de alcance en esta entrega

- Compras, pagos o transacciones reales.
- Garantizar precios o existencias en tiempo real; todo precio debe incluir fuente y fecha de consulta.
- Web scraping general o no autorizado. Solo se admite una integracion limitada con fuentes permitidas y revision humana.
- Sistema multiagente con LangGraph.
- Modelo completo de vision artificial entrenado y evaluado, porque corresponde formalmente a la Entrega 3. En E2 solo puede entrar como prototipo opcional si el nucleo obligatorio esta terminado.
- DFS/BFS formal, Docker, Cloud Run y despliegue productivo de la Entrega 4.
- Autenticacion de produccion completa, salvo que el docente la exija expresamente.

### 3.3 Limites editables

- Categorias de productos incluidas: `[AUDIFONOS, TECLADOS, RATONES, MONITORES, WEBCAMS, MICROFONOS, CONTROLES, OTRAS: ______]`
- Moneda de referencia: `[MXN / OTRA: ______]`
- Mercado geografico: `[MEXICO / OTRO: ______]`
- Cantidad inicial minima de documentos: `[POR DEFINIR]`
- Cantidad inicial minima de productos/fichas: `[POR DEFINIR]`
- Retencion del historial de conversaciones: `[POR DEFINIR]`
- Antiguedad maxima para considerar vigente un precio: `[RECOMENDADO: 7 dias / POR DEFINIR]`
- Cantidad maxima de comercios consultados por producto: `[RECOMENDADO: 3 / POR DEFINIR]`
- Categorias visuales del prototipo ML: `[RECOMENDADO: audifonos, teclado, raton, monitor, webcam, microfono / POR DEFINIR]`

### 3.4 Evaluacion de las nuevas ideas

| Idea | ¿Entra en Entrega 2? | Clasificacion | Recomendacion y limite |
|---|---|---|---|
| Catalogo administrable con producto, imagen y precio | Si | Nucleo recomendado | Encaja directamente con Django/DRF y la base de conocimiento. Debe incluir CRUD, estado borrador/aprobado, fuente, fecha y reindexacion. |
| Skills/tools para recomendar una compra | Si | Nucleo recomendado | Son la forma practica de integrar RAG, reglas y Bayes. Deben tener contratos claros y ser auditables. |
| Reglas de negocio del SBR | Si | Nucleo obligatorio | Es requisito formal. Deben separar restricciones duras, preferencias, desempates y advertencias. |
| Busqueda de precios en internet | Parcialmente | Stretch controlado | No hacer scraping general. Implementar un adaptador para una fuente permitida o API, conservar URL/fecha y exigir aprobacion antes de publicar. |
| Busqueda de precios desde administracion | Si, en modo supervisado | Nucleo reducido + stretch | El administrador inicia la busqueda, compara resultados y aprueba uno. El sistema nunca reemplaza automaticamente el precio oficial. |
| Reconocimiento de objetos con ML | No como requisito de E2 | Stretch; recomendado para E3 | En E2 preparar datos, endpoint y contrato. Solo implementar un prototipo preentrenado si todo lo obligatorio esta terminado. |
| Entrenar un detector propio con muchas clases | No | Diferir a Entrega 3 | Requiere dataset etiquetado, entrenamiento, metricas y tiempo que compite con RAG/Django/SBR/Bayes. |

### 3.5 Criterio de corte de alcance

El trabajo se ejecutara en tres niveles:

1. **Nivel A - obligatorio:** RAG, base vectorial, SBR, Bayes, Django/DRF, catalogo manual y auditoria.
2. **Nivel B - mejora autorizada:** skills de recomendacion, comparador y busqueda supervisada de precios desde administracion.
3. **Nivel C - stretch:** reconocimiento visual y consulta automatizada de precios. Solo comienza cuando Nivel A esta completo y las pruebas criticas pasan.

Si hay retrasos, se elimina primero Nivel C y despues la automatizacion de Nivel B; nunca se recortan los requisitos formales de Nivel A.

---

## 4. Decisiones pendientes

Completar esta tabla antes de iniciar tareas que dependan de cada decision.

| ID | Decision | Recomendacion inicial | Decision final / notas | Responsable | Fecha limite |
|---|---|---|---|---|---|
| D-01 | Fuente principal del conocimiento | Fichas oficiales, manuales y FAQs; evitar blogs sin autor | `[POR DEFINIR]` | `[ ]` | `[ ]` |
| D-02 | Base vectorial | Chroma local para la entrega; encapsular acceso para migrar despues | `[POR DEFINIR]` | `[ ]` | `[ ]` |
| D-03 | Modelo de embeddings | Modelo multilingue apto para español | `[POR DEFINIR]` | `[ ]` | `[ ]` |
| D-04 | Flujo del frontend | Mantener frontend -> FastAPI; FastAPI registra en Django | `[POR DEFINIR]` | `[ ]` | `[ ]` |
| D-05 | Caso de uso de Bayes | Clasificacion de intencion y enrutamiento de la consulta | `[POR DEFINIR]` | `[ ]` | `[ ]` |
| D-06 | Administracion de reglas | Reglas versionadas en codigo; Django habilita/deshabilita configuracion | `[POR DEFINIR]` | `[ ]` | `[ ]` |
| D-07 | Base relacional de Django | SQLite en desarrollo; dejar preparada migracion posterior | `[POR DEFINIR]` | `[ ]` | `[ ]` |
| D-08 | Autenticacion entre servicios | Token interno sencillo en entorno local | `[POR DEFINIR]` | `[ ]` | `[ ]` |
| D-09 | Fechas reales de Sprint 3 y 4 | Dos sprints de dos semanas | `[POR DEFINIR]` | `[ ]` | `[ ]` |
| D-10 | Distribucion de responsabilidades | Un responsable principal y un revisor por bloque | `[POR DEFINIR]` | `[ ]` | `[ ]` |
| D-11 | Tamano del conjunto de evaluacion | 30 preguntas representativas y casos limite | `[POR DEFINIR]` | `[ ]` | `[ ]` |
| D-12 | Fecha oficial vigente | Confirmar con el docente por diferencia con el calendario | `[POR DEFINIR]` | `[ ]` | `[ ]` |
| D-13 | Significado de “skills” | Implementarlas como tools/capacidades del agente, no como agentes independientes | `[POR DEFINIR]` | `[ ]` | `[ ]` |
| D-14 | Proveedor de precios | Fuente oficial/API permitida; no scraping arbitrario | `[POR DEFINIR]` | `[ ]` | `[ ]` |
| D-15 | Flujo de aprobacion de precios | Resultado encontrado -> pendiente -> revision humana -> aprobado | `[POR DEFINIR]` | `[ ]` | `[ ]` |
| D-16 | Alcance del modelo visual | Clasificacion/deteccion de categorias generales, no identificacion exacta de SKU | `[POR DEFINIR]` | `[ ]` | `[ ]` |
| D-17 | Estrategia ML | Modelo preentrenado para POC; entrenamiento/fine-tuning en E3 | `[POR DEFINIR]` | `[ ]` | `[ ]` |
| D-18 | Umbral de confianza visual | 0.70 inicial; debajo de este valor pedir confirmacion | `[POR DEFINIR]` | `[ ]` | `[ ]` |
| D-19 | Almacenamiento de imagenes | Local en desarrollo con abstraccion para almacenamiento externo posterior | `[POR DEFINIR]` | `[ ]` | `[ ]` |
| D-20 | Termino BBR | Se asume que significa SBR/reglas de negocio | `[POR CONFIRMAR]` | `[ ]` | `[ ]` |

---

## 5. Arquitectura objetivo de la Entrega 2

```text
Usuario
  |
  v
Frontend web
  |
  | POST /api/v1/chat
  v
svc-agente (FastAPI + LangChain)
  |
  |-- 1. Normalizacion y validacion de entrada
  |-- 2. Clasificador Bayes -> intencion, confianza y ruta
  |-- 3. Motor de reglas -> restricciones y reglas activadas
  |-- 4. Retriever RAG -> fragmentos y fuentes
  |-- 5. LLM -> respuesta fundamentada
  |-- 6. Validador de salida -> seguridad y trazabilidad
  |
  |---------------------------> Base vectorial
  |                               ^
  |                               |
  |                          Pipeline de ingesta
  |                               ^
  |                               |
  |                         Base de conocimiento
  |
  | REST interno: conversaciones, auditoria y reglas
  v
svc-gestion (Django + DRF + Admin)
  |-- Catalogo: productos, imagenes, atributos y compatibilidad
  |-- Precios: observaciones, fuente, fecha y aprobacion
  |-- Accion admin: buscar precio -> revisar -> aprobar
  |
  |---------------------------> Proveedor de precios permitido [OPCIONAL]
  |
  v
Base de datos relacional + almacenamiento de imagenes

Imagen del usuario o del administrador [STRETCH]
  |
  v
Servicio/modelo visual -> categoria, confianza y cajas detectadas
  |
  `-> Nunca identifica un modelo exacto sin evidencia adicional
```

### 5.1 Responsabilidad de cada componente

| Componente | Responsabilidad | No debe hacer |
|---|---|---|
| Frontend | Capturar consulta, mostrar respuesta y fuentes | Acceder directamente a la base vectorial |
| FastAPI | Ejecutar el flujo del agente y devolver respuesta | Administrar usuarios o ser fuente maestra de auditoria |
| Modulo Bayes | Estimar intencion/confianza y recomendar ruta | Inventar una respuesta final |
| Motor de reglas | Aplicar restricciones deterministicas y explicables | Sustituir al retriever o al LLM |
| RAG | Recuperar evidencia documental relevante | Garantizar datos que no existen en el corpus |
| Django/DRF | Gestionar usuarios, conversaciones, auditoria y configuracion | Ejecutar inferencia pesada del agente |
| Catalogo administrativo | Gestionar productos, imagenes, precios, fuentes y aprobaciones | Publicar automaticamente datos no revisados |
| Adaptador de precios | Consultar una fuente permitida y normalizar resultados | Hacer scraping general ni garantizar disponibilidad |
| Modelo visual opcional | Sugerir categoria u objetos visibles con confianza | Afirmar marca/modelo/SKU exacto con baja evidencia |
| Base vectorial | Almacenar embeddings y metadatos de fragmentos | Guardar usuarios o historial transaccional |
| Base relacional | Guardar datos de gestion y trazabilidad | Funcionar como indice semantico principal |

### 5.2 Orden recomendado del razonamiento

1. Validar el mensaje y generar `trace_id`.
2. Recuperar contexto de sesion permitido.
3. Clasificar la intencion con Bayes.
4. Si existe una imagen y el prototipo visual esta activo, obtener categoria sugerida y confianza.
5. Extraer entidades: categoria, presupuesto, uso, plataforma y preferencias.
6. Consultar el catalogo aprobado y descartar productos inactivos.
7. Aplicar reglas duras: compatibilidad, presupuesto, vigencia de precio y restricciones.
8. Consultar RAG con una busqueda ajustada a la intencion.
9. Consultar precios solo si el usuario lo pide, la skill esta activa y existe una fuente permitida.
10. Comparar candidatos con una puntuacion explicable.
11. Construir el contexto con fragmentos, metadatos, reglas y precios fechados.
12. Generar una respuesta con el LLM.
13. Rechazar o matizar afirmaciones que no tengan respaldo suficiente.
14. Registrar entrada, ruta, fuentes, reglas, precios, latencia y resultado en Django.
15. Entregar respuesta, fuentes, advertencias y fecha de precios al frontend.

### 5.3 Skills/tools recomendadas para el agente

Estas skills son funciones con entrada y salida estructuradas. El LLM puede decidir cuando usarlas, pero las validaciones y reglas internas deben ser deterministicas.

| Skill/tool | Proposito | Entrada minima | Salida auditable | Prioridad E2 |
|---|---|---|---|---|
| `extract_purchase_requirements` | Extraer necesidad de compra | Mensaje y contexto | Categoria, presupuesto, uso, plataforma, preferencias y faltantes | Nucleo |
| `classify_purchase_intent` | Ejecutar el modulo Bayes | Rasgos de la consulta | Intencion, probabilidades, confianza y ruta | Nucleo |
| `retrieve_product_knowledge` | Consultar RAG | Consulta, categoria y filtros | Fragmentos, fuentes y puntuaciones | Nucleo |
| `search_approved_catalog` | Buscar candidatos administrados | Requisitos estructurados | Productos aprobados con atributos y precio vigente | Nucleo |
| `check_product_compatibility` | Validar restricciones duras | Producto, plataforma y conexion | Compatible, incompatible o desconocido con explicacion | Nucleo |
| `apply_business_rules` | Ejecutar el SBR | Hechos de usuario y producto | Reglas activadas, exclusiones, advertencias y puntaje | Nucleo |
| `compare_products` | Ordenar alternativas | Lista de candidatos y preferencias | Comparacion explicable y criterio de desempate | Nucleo |
| `lookup_current_prices` | Consultar precios permitidos | Producto, region y moneda | Precio, comercio, URL, fecha y confianza | Stretch controlado |
| `analyze_product_image` | Sugerir categoria desde imagen | Imagen valida | Etiquetas, confianza y cajas detectadas | Stretch / E3 |
| `explain_recommendation` | Explicar por que se recomienda | Evidencia consolidada | Resumen, ventajas, limites, fuentes y advertencias | Nucleo |

Reglas de orquestacion:

- Ninguna skill puede inventar un precio ni completar una especificacion ausente.
- La busqueda de precios se ejecuta despues de tener candidatos, no antes.
- El modelo visual aporta una pista; no sustituye las preguntas de aclaracion ni las fuentes.
- La recomendacion final debe conservar las reglas activadas y las fuentes usadas.
- Si dos tools discrepan, prevalecen las restricciones duras del SBR y se informa la incertidumbre.

---

## 6. Estructura propuesta del repositorio

La migracion debe ser gradual. Primero se agregan pruebas de caracterizacion al codigo actual y despues se mueven modulos, para no romper el prototipo de la Entrega 1.

```text
Agente_IA/
|-- services/
|   |-- agent_service/
|   |   |-- app/
|   |   |   |-- api/
|   |   |   |   `-- routes/
|   |   |   |-- agent/
|   |   |   |   |-- orchestrator.py
|   |   |   |   |-- prompts.py
|   |   |   |   `-- skills/
|   |   |   |       |-- requirements.py
|   |   |   |       |-- catalog_search.py
|   |   |   |       |-- comparison.py
|   |   |   |       `-- explanation.py
|   |   |   |-- rag/
|   |   |   |   |-- loaders.py
|   |   |   |   |-- chunking.py
|   |   |   |   |-- embeddings.py
|   |   |   |   |-- vector_store.py
|   |   |   |   |-- retriever.py
|   |   |   |   `-- citations.py
|   |   |   |-- rules/
|   |   |   |   |-- facts.py
|   |   |   |   |-- engine.py
|   |   |   |   `-- rule_catalog.py
|   |   |   |-- bayes/
|   |   |   |   |-- classifier.py
|   |   |   |   `-- probabilities.py
|   |   |   |-- integrations/
|   |   |   |   |-- management_client.py
|   |   |   |   `-- price_providers/
|   |   |   |       |-- base.py
|   |   |   |       `-- allowed_provider.py
|   |   |   |-- vision/                 # Stretch; preparado para E3
|   |   |   |   |-- model.py
|   |   |   |   |-- preprocessing.py
|   |   |   |   `-- schemas.py
|   |   |   |-- core/
|   |   |   |   |-- config.py
|   |   |   |   `-- logging.py
|   |   |   |-- schemas/
|   |   |   `-- main.py
|   |   |-- tests/
|   |   `-- requirements.txt
|   |
|   `-- management_service/
|       |-- config/
|       |-- accounts/
|       |-- conversations/
|       |-- rules_admin/
|       |-- catalog/
|       |-- pricing/
|       |-- audit/
|       |-- manage.py
|       |-- tests/
|       `-- requirements.txt
|
|-- knowledge_base/
|   |-- raw/                 # Fuentes originales sin modificar
|   |-- processed/           # Texto limpio listo para ingesta
|   |-- manifests/           # Origen, fecha, licencia, hash y version
|   `-- README.md
|
|-- data/
|   |-- vector_store/        # Persistencia local; excluir si es regenerable
|   |-- evaluation/          # Preguntas, respuesta esperada y fuente
|   `-- vision/              # Dataset/fixtures solo si se aprueba el stretch
|
|-- media/                   # Imagenes de productos en desarrollo; politica por definir
|
|-- frontend/
|-- scripts/
|   |-- ingest_knowledge.py
|   |-- seed_django.py
|   |-- evaluate_rag.py
|   `-- evaluate_vision.py   # Solo si se implementa el stretch
|
|-- tests/
|   |-- contract/
|   |-- integration/
|   `-- end_to_end/
|
|-- docs/
|   `-- entrega-2/
|       |-- plan_trabajo_entrega_2.md
|       |-- mapa_conceptual.md
|       |-- red_semantica.md
|       |-- arquitectura.md
|       |-- contrato_api.md
|       |-- modelo_bayes.md
|       |-- reglas_negocio.md
|       |-- catalogo_y_precios.md
|       |-- evaluacion_vision.md
|       |-- evidencia_jira.md
|       `-- guion_demo.md
|
|-- .env.example
|-- .gitignore
|-- README.md
`-- pyproject.toml o requirements compartidos [POR DEFINIR]
```

### 6.1 Regla de propiedad del codigo

- `agent_service` es propietario de inferencia, RAG, reglas y Bayes.
- `management_service` es propietario de datos administrativos y auditoria.
- Los contratos JSON se documentan en `docs/entrega-2/contrato_api.md` y se prueban en `tests/contract/`.
- La base de conocimiento debe poder reconstruir la base vectorial; el indice no es la fuente original.

---

## 7. Contratos minimos entre servicios

### 7.1 FastAPI

| Metodo y ruta | Proposito | Estado |
|---|---|---|
| `GET /health` | Salud del servicio | Existente; ampliar dependencias |
| `POST /api/v1/chat` | Procesar una consulta completa | Evolucionar `/chat` actual |
| `POST /api/v1/chat/with-image` | Consulta con imagen para clasificacion visual | Stretch; mantener separado del flujo obligatorio |
| `POST /api/v1/rag/search` | Probar recuperacion sin generar respuesta | Recomendado para pruebas/interno |
| `POST /api/v1/ingestion/run` | Lanzar ingesta controlada | Opcional; preferible script en E2 |

Respuesta minima sugerida de `/api/v1/chat`:

```json
{
  "trace_id": "uuid",
  "session_id": "string",
  "answer": "string",
  "intent": "recommendation",
  "confidence": 0.82,
  "rules_fired": ["RULE_COMPATIBILITY_XBOX"],
  "recommended_products": [
    {
      "product_id": "uuid",
      "name": "string",
      "score": 0.88,
      "approved_price": {"amount": 1499.00, "currency": "MXN", "observed_at": "YYYY-MM-DD", "source_url": "https://..."}
    }
  ],
  "sources": [
    {"document_id": "doc-001", "title": "...", "chunk_id": "..."}
  ],
  "image_analysis": null,
  "tools_used": ["bayes_router", "rules_engine", "rag_retriever", "catalog_search"],
  "warnings": []
}
```

### 7.2 Django/DRF

| Metodo y ruta | Proposito | Estado |
|---|---|---|
| `POST /api/v1/conversations/` | Crear/actualizar una conversacion | Nuevo |
| `POST /api/v1/messages/` | Registrar turno de usuario o agente | Nuevo |
| `POST /api/v1/audit-events/` | Registrar ruta, reglas, fuentes y errores | Nuevo |
| `GET /api/v1/rules/?active=true` | Consultar configuracion activa | Nuevo |
| `GET /api/v1/conversations/{id}/` | Consultar historial | Nuevo |
| `GET/POST /api/v1/products/` | Listar o registrar productos | Nuevo; nucleo recomendado |
| `GET/PATCH /api/v1/products/{id}/` | Consultar, aprobar o actualizar producto | Nuevo; nucleo recomendado |
| `POST /api/v1/products/{id}/images/` | Agregar imagen validada | Nuevo; nucleo recomendado |
| `GET/POST /api/v1/products/{id}/prices/` | Consultar o registrar precio observado | Nuevo; nucleo recomendado |
| `POST /api/v1/products/{id}/price-search/` | Buscar precios en proveedor permitido | Stretch controlado |
| `POST /api/v1/price-observations/{id}/approve/` | Aprobar resultado antes de publicarlo | Stretch controlado |
| `/admin/` | Gestion administrativa | Nuevo |

### 7.3 Politica de errores

- Si Django no responde, FastAPI devuelve la recomendacion si la inferencia fue correcta y marca `warnings: ["management_service_unavailable"]`.
- Si la base vectorial no responde, el agente no debe fingir que uso RAG; debe ofrecer una respuesta limitada o solicitar mas informacion.
- Si Bayes tiene confianza menor al umbral `[POR DEFINIR]`, la ruta sera `clarification` o `fallback`.
- Cada llamada entre servicios debe tener timeout, maximo de reintentos y `trace_id`.
- Si la busqueda externa falla, se conserva el ultimo precio aprobado y se muestra su fecha; nunca se reemplaza por un valor vacio o no validado.
- Si la imagen tiene formato invalido, excede el limite o el modelo tiene baja confianza, se rechaza de forma controlada o se pide confirmacion.
- Los resultados externos de precio entran con estado `pending`; solo un administrador puede pasarlos a `approved`.

---

## 8. Paquetes de trabajo

| WP | Paquete | Actividades principales | Dependencias | Evidencia / terminado cuando |
|---|---|---|---|---|
| WP-00 | Control del proyecto | Confirmar alcance, decisiones, repositorio, ramas, JIRA y DoD | Ninguna | Backlog aprobado y responsables asignados |
| WP-01 | Modelo del conocimiento | Entidades, relaciones, jerarquias, mapa conceptual y red semantica | WP-00 | Artefactos revisados y coherentes con el corpus |
| WP-02 | Base de conocimiento | Seleccion, manifiesto, limpieza, metadatos y versionado de fuentes | WP-01 | Corpus reproducible sin secretos ni duplicados |
| WP-03 | Pipeline de ingesta | Loaders, chunking, embeddings, indice y comando reproducible | WP-02, D-02, D-03 | Reindexacion desde cero documentada y probada |
| WP-04 | Retriever y RAG | Busqueda, filtros, contexto, fuentes y respuesta fundamentada | WP-03 | Pruebas de recuperacion y respuestas con fuentes |
| WP-05 | Sistema de reglas | Hechos, catalogo, prioridades, conflictos y explicacion | WP-01, D-06 | Reglas deterministas con pruebas unitarias |
| WP-06 | Modulo Bayes | Caso de uso, datos, priors, likelihoods, posterior y umbral | D-05 | Calculos verificables y rutas probadas |
| WP-07 | Django/DRF | Modelos, migraciones, admin, serializers, endpoints y permisos | WP-00, D-07 | API operativa y datos visibles en admin |
| WP-08 | Integracion | Orquestacion FastAPI, cliente Django, trazabilidad y manejo de fallos | WP-04, WP-05, WP-06, WP-07 | Flujo completo con `trace_id` |
| WP-09 | Calidad | Unitarias, integracion, contrato, E2E, seguridad y evaluacion RAG | WP-03 a WP-08 | Matriz de pruebas sin fallos criticos |
| WP-10 | Cierre | Documentacion, demo, evidencia JIRA, review y retro | Todos | Paquete de entrega completo y reproducible |
| WP-11 | Catalogo administrativo | Modelos de producto, atributos, imagen, compatibilidad, estado y CRUD | WP-01, WP-07 | Producto aprobado visible por API y listo para indexar |
| WP-12 | Precios y fuentes | Precio observado, comercio, URL, fecha, vigencia y aprobacion | WP-11, D-14, D-15 | Historial de precios trazable; consulta externa opcional |
| WP-13 | Skills de recomendacion | Extraer requisitos, buscar, validar, comparar y explicar | WP-04, WP-05, WP-06, WP-11 | Cada tool tiene esquema, log y prueba |
| WP-14 | Vision artificial | Contrato, fixtures y POC de reconocimiento de categoria/objeto | WP-09, WP-11, D-16 a D-18 | Solo stretch: metricas y fallback documentados |

---

## 9. Backlog propuesto por epicas

Las estimaciones son iniciales. Usar la escala acordada por el equipo: `[1, 2, 3, 5, 8 / OTRA: ______]`.

### EP-01 - Conocimiento y RAG

| ID | Historia / tarea | Criterio de aceptacion resumido | Puntos | Responsable |
|---|---|---|---|---|
| HU-RAG-01 | Como usuario quiero respuestas basadas en fuentes para confiar en la recomendacion | Respuesta muestra al menos una fuente cuando existe evidencia | `[ ]` | `[ ]` |
| HU-RAG-02 | Como desarrollador quiero reconstruir el indice para reproducir el entorno | Un comando limpia e indexa el corpus sin pasos manuales ocultos | `[ ]` | `[ ]` |
| TK-RAG-03 | Diseñar mapa conceptual y red semantica | Entidades, relaciones y jerarquias revisadas | `[ ]` | `[ ]` |
| TK-RAG-04 | Preparar corpus y manifiestos | Toda fuente tiene origen, fecha, version y categoria | `[ ]` | `[ ]` |
| TK-RAG-05 | Implementar evaluacion de retrieval | Casos de prueba y resultados guardados | `[ ]` | `[ ]` |

### EP-02 - Reglas y razonamiento deterministico

| ID | Historia / tarea | Criterio de aceptacion resumido | Puntos | Responsable |
|---|---|---|---|---|
| HU-SBR-01 | Como usuario quiero que se respeten presupuesto y compatibilidad | Una recomendacion incompatible se bloquea o advierte claramente | `[ ]` | `[ ]` |
| HU-SBR-02 | Como evaluador quiero ver por que se aplico una regla | La respuesta tecnica registra reglas y hechos utilizados | `[ ]` | `[ ]` |
| TK-SBR-03 | Definir precedencia y conflictos | Dos reglas contradictorias producen un resultado definido | `[ ]` | `[ ]` |

### EP-03 - Razonamiento probabilistico

| ID | Historia / tarea | Criterio de aceptacion resumido | Puntos | Responsable |
|---|---|---|---|---|
| HU-BAY-01 | Como sistema quiero estimar la intencion para elegir el flujo adecuado | Devuelve intencion, probabilidades y confianza normalizada | `[ ]` | `[ ]` |
| HU-BAY-02 | Como usuario quiero aclaracion cuando la intencion sea incierta | Bajo el umbral, el agente pregunta en vez de asumir | `[ ]` | `[ ]` |
| TK-BAY-03 | Documentar ejemplo numerico de Bayes | Datos, formula, sustitucion y resultado verificables | `[ ]` | `[ ]` |

### EP-04 - Gestion con Django/DRF

| ID | Historia / tarea | Criterio de aceptacion resumido | Puntos | Responsable |
|---|---|---|---|---|
| HU-GES-01 | Como administrador quiero consultar conversaciones | Historial filtrable desde API y admin | `[ ]` | `[ ]` |
| HU-GES-02 | Como administrador quiero revisar auditoria del agente | Cada turno registra `trace_id`, ruta, fuentes, reglas y estado | `[ ]` | `[ ]` |
| HU-GES-03 | Como administrador quiero activar/desactivar reglas | El cambio se persiste y FastAPI lo consume segun contrato | `[ ]` | `[ ]` |
| TK-GES-04 | Definir contrato FastAPI-Django | OpenAPI/esquemas, errores y ejemplos documentados | `[ ]` | `[ ]` |

### EP-05 - Integracion, calidad y entrega

| ID | Historia / tarea | Criterio de aceptacion resumido | Puntos | Responsable |
|---|---|---|---|---|
| HU-INT-01 | Como usuario quiero una respuesta aun si falla el registro administrativo | Degradacion controlada y warning visible en logs | `[ ]` | `[ ]` |
| TK-QA-02 | Crear pruebas de contrato | Los esquemas entre servicios no divergen | `[ ]` | `[ ]` |
| TK-QA-03 | Ejecutar evaluacion end-to-end | Casos normales y limite tienen evidencia | `[ ]` | `[ ]` |
| TK-DOC-04 | Preparar documentacion y demo | Un tercero ejecuta el sistema siguiendo README | `[ ]` | `[ ]` |

### EP-06 - Catalogo, imagenes y precios administrados

| ID | Historia / tarea | Criterio de aceptacion resumido | Puntos | Responsable |
|---|---|---|---|---|
| HU-CAT-01 | Como administrador quiero registrar un producto con imagen y atributos | El producto se guarda como borrador, valida la imagen y no se recomienda hasta aprobarse | `[ ]` | `[ ]` |
| HU-CAT-02 | Como administrador quiero registrar varios precios con su fuente | Cada precio conserva comercio, URL, moneda, fecha y estado de aprobacion | `[ ]` | `[ ]` |
| HU-CAT-03 | Como agente quiero consultar solo productos aprobados | Productos borrador, inactivos o sin evidencia quedan excluidos | `[ ]` | `[ ]` |
| TK-CAT-04 | Sincronizar catalogo con RAG | Un cambio aprobado marca el producto para reindexacion controlada | `[ ]` | `[ ]` |

### EP-07 - Skills de recomendacion y precios externos

| ID | Historia / tarea | Criterio de aceptacion resumido | Puntos | Responsable |
|---|---|---|---|---|
| HU-SKL-01 | Como usuario quiero comparar opciones segun mis prioridades | La comparacion explica filtros, reglas, precio fechado y desempate | `[ ]` | `[ ]` |
| HU-SKL-02 | Como usuario quiero saber si falta informacion para comprar | El agente pregunta solo por datos que cambian la recomendacion | `[ ]` | `[ ]` |
| HU-PRI-03 | Como administrador quiero buscar precios y aprobar uno | La busqueda usa una fuente permitida y ningun resultado se publica sin revision | `[ ]` | `[ ]` |
| TK-PRI-04 | Implementar interfaz de proveedor | El sistema puede cambiar de proveedor sin modificar el orquestador | `[ ]` | `[ ]` |

### EP-08 - Reconocimiento visual [STRETCH / PREPARACION E3]

| ID | Historia / tarea | Criterio de aceptacion resumido | Puntos | Responsable |
|---|---|---|---|---|
| TK-VIS-01 | Definir clases, contrato y dataset | Clases no ambiguas, licencias y division entrenamiento/prueba documentadas | `[ ]` | `[ ]` |
| HU-VIS-02 | Como usuario quiero subir una imagen para sugerir la categoria | Devuelve etiquetas y confianza; con baja confianza pide confirmacion | `[ ]` | `[ ]` |
| TK-VIS-03 | Evaluar el modelo | Reporta precision, recall, F1, matriz de confusion y ejemplos de error | `[ ]` | `[ ]` |
| TK-VIS-04 | Integrar como tool opcional | Un feature flag permite desactivarla sin afectar el chat normal | `[ ]` | `[ ]` |

---

## 10. Plan de Sprint 3 y Sprint 4

### 10.1 Sprint 3 - Fundamentos de conocimiento e infraestructura

**Duracion:** `[POR DEFINIR; recomendado: 2 semanas]`  
**Objetivo:** dejar operativos el modelo del conocimiento, el corpus, la ingesta inicial, el esqueleto Django, el catalogo administrable y los contratos de integracion.

Trabajo recomendado:

1. WP-00: cerrar decisiones D-01 a D-09.
2. WP-01: mapa conceptual y red semantica.
3. WP-02: corpus inicial con manifiestos.
4. WP-03: ingesta minima a la base vectorial.
5. WP-07: proyecto Django, modelos, migraciones y admin.
6. WP-11: CRUD de productos, imagenes, compatibilidad, estado y precio manual.
7. Definir contratos JSON antes de integrar.
8. Agregar pruebas de caracterizacion al FastAPI existente.

**Criterio de salida del Sprint 3:** una fuente puede incorporarse al corpus, indexarse y recuperarse; Django puede registrar y aprobar un producto con imagen y precio manual; puede guardar una conversacion de prueba; los contratos estan acordados.

**Capacidad del equipo:** `[POR DEFINIR]`  
**Historias comprometidas:** `[POR DEFINIR]`  
**Historias no comprometidas / stretch:** `[POR DEFINIR]`

### 10.2 Sprint 4 - Razonamiento, integracion y cierre

**Duracion:** `[POR DEFINIR; recomendado: 2 semanas]`  
**Objetivo:** integrar RAG, reglas, Bayes, catalogo y skills de recomendacion en un flujo demostrable, probado y documentado.

Trabajo recomendado:

1. WP-04: retriever y cadena RAG.
2. WP-05: motor de reglas.
3. WP-06: modulo Bayes.
4. WP-08: integracion del flujo completo.
5. WP-12: historial de precios y, si hay capacidad, busqueda supervisada con un proveedor.
6. WP-13: skills de extraccion, catalogo, compatibilidad, comparacion y explicacion.
7. WP-09: evaluacion, manejo de errores y seguridad basica.
8. WP-10: documentacion, demo y evidencia JIRA.
9. WP-14: POC visual solo como stretch, despues de cerrar los puntos anteriores.

**Criterio de salida del Sprint 4:** una consulta real recorre Bayes, reglas, RAG y catalogo; devuelve fuentes y precio fechado; se registra en Django; las pruebas criticas pasan y la demostracion es repetible. La vision artificial no condiciona el cierre de este sprint.

**Capacidad del equipo:** `[POR DEFINIR]`  
**Historias comprometidas:** `[POR DEFINIR]`  
**Historias no comprometidas / stretch:** `[POR DEFINIR]`

### 10.3 Ceremonias y evidencia obligatoria por sprint

- Sprint Planning: objetivo, capacidad y compromiso.
- Daily: fecha, avances, siguiente paso y bloqueo.
- Refinement: cambios en criterios y estimaciones.
- Sprint Review: funcionalidad mostrada y retroalimentacion.
- Retrospectiva: mantener, mejorar, dejar de hacer y accion responsable.
- Capturas/exportes: tablero inicial/final, burndown si aplica y tickets cerrados.

---

## 11. Modelo inicial del conocimiento

### 11.1 Entidades sugeridas

- Producto
- Categoria
- Marca
- Plataforma
- Tipo de conexion
- Uso principal
- Rango de presupuesto
- Caracteristica
- Restriccion
- Compatibilidad
- Fuente documental
- Recomendacion
- Imagen de producto
- Comercio/proveedor
- Observacion de precio
- Estado de aprobacion
- Deteccion visual `[STRETCH]`

### 11.2 Relaciones sugeridas

- `Producto pertenece_a Categoria`
- `Producto fabricado_por Marca`
- `Producto compatible_con Plataforma`
- `Producto usa Conexion`
- `Producto recomendado_para Uso`
- `Producto tiene Caracteristica`
- `Restriccion limita Recomendacion`
- `Fuente_documental respalda Afirmacion`
- `Producto tiene Imagen`
- `Producto tiene Precio_observado`
- `Precio_observado pertenece_a Comercio`
- `Precio_observado respaldado_por Fuente_documental`
- `Administrador aprueba Producto`
- `Deteccion_visual sugiere Categoria` `[STRETCH]`

### 11.3 Preguntas que el modelo debe poder responder

1. ¿Que opciones cumplen categoria, presupuesto y uso?
2. ¿Que productos son compatibles con la plataforma indicada?
3. ¿Que caracteristicas importan para el uso solicitado?
4. ¿Que restriccion impide recomendar una opcion?
5. ¿Que documento respalda cada afirmacion importante?
6. ¿Cual es el precio aprobado mas reciente y cuando se consulto?
7. ¿La imagen solo sugiere una categoria o existe evidencia para identificar el producto exacto?

**Cambios requeridos por el equipo:** `[POR DEFINIR]`

---

## 12. Diseño inicial de reglas y Bayes

### 12.1 Familias de reglas propuestas

En este plan se interpreta “BBR” como el **Sistema Basado en Reglas (SBR)** solicitado en la Entrega 2. Si BBR significa otra tecnica para el equipo, registrar la correccion en D-20: `[POR DEFINIR]`.

Prioridades recomendadas:

1. **P0 - integridad y seguridad:** datos aprobados, fuentes, privacidad y dominio.
2. **P1 - restricciones duras:** presupuesto maximo, plataforma, conexion y requisitos obligatorios.
3. **P2 - preferencias:** comodidad, color, RGB, marca o caracteristicas deseables.
4. **P3 - desempate:** precio vigente, cobertura de evidencia, cercania al presupuesto y preferencia secundaria.

Catalogo inicial de reglas:

| ID | Prioridad | Regla recomendada | Accion |
|---|---|---|---|
| BR-001 | P0 | Solo productos `approved` y `active` pueden recomendarse | Excluir los demas |
| BR-002 | P0 | Toda especificacion importante debe tener fuente | Marcar como no verificada o no afirmarla |
| BR-003 | P0 | Todo precio debe incluir comercio, moneda, URL y fecha | Rechazar precio incompleto |
| BR-004 | P0 | Una consulta fuera de perifericos no se procesa | Redirigir al dominio permitido |
| BR-005 | P1 | Si falta categoria, uso o presupuesto y cambia la decision | Solicitar aclaracion antes de recomendar |
| BR-006 | P1 | Un producto sobre el presupuesto queda excluido | Permitir tolerancia solo si el usuario la autoriza |
| BR-007 | P1 | Compatibilidad confirmada es obligatoria cuando existe plataforma | Excluir incompatibles; advertir desconocidos |
| BR-008 | P1 | Una necesidad indispensable debe cumplirse | Excluir candidatos que no la cumplan |
| BR-009 | P1 | Precio mas antiguo que `[7 dias / POR DEFINIR]` no es vigente | Mostrar fecha y pedir verificacion |
| BR-010 | P1 | Un resultado externo no aprobado no puede llegar al usuario | Mantener estado `pending` |
| BR-011 | P2 | Preferencias blandas suman puntuacion, pero no vencen restricciones P1 | Reordenar sin reintroducir excluidos |
| BR-012 | P2 | Para juego competitivo priorizar latencia/compatibilidad sobre RGB | Ajustar puntaje y explicar |
| BR-013 | P2 | Para programacion/oficina priorizar ergonomia, ruido y conectividad | Ajustar puntaje y explicar |
| BR-014 | P2 | Si existen candidatos validos, presentar al menos dos alternativas | Incluir opcion principal y alternativa |
| BR-015 | P3 | Desempatar por mayor evidencia, precio vigente y cercania al presupuesto | Registrar criterio usado |
| BR-016 | P0 | Una imagen no basta para afirmar modelo o SKU exacto | Pedir marca/modelo o consultar evidencia adicional |
| BR-017 | P1 | Confianza visual menor a `[0.70 / POR DEFINIR]` | Pedir confirmacion de categoria |
| BR-018 | P0 | Un precio atipico frente a otros resultados requiere revision | Marcar `suspected_outlier` |
| BR-019 | P0 | Productos duplicados por SKU o fuente no se publican dos veces | Fusionar o enviar a revision |
| BR-020 | P0 | El agente nunca procesa pagos ni solicita datos bancarios | Rechazar y explicar el limite |

Politica de resolucion de conflictos:

1. Gana la regla con prioridad mas alta.
2. A igual prioridad, una exclusion explicita gana sobre una preferencia.
3. Si persiste el conflicto, el producto queda en revision y el agente pide aclaracion.
4. Toda resolucion registra hechos, reglas candidatas, regla ganadora y explicacion.

Formato sugerido de una regla:

```text
ID: RULE-XXX
Version: 1
Si: [hechos/condiciones]
Entonces: [accion, bloqueo, advertencia o puntuacion]
Prioridad: [numero]
Explicacion al usuario: [texto breve]
Fuente: [documento o decision del negocio]
Pruebas asociadas: [IDs]
```

### 12.2 Caso Bayes recomendado

Clasificar la consulta en una de estas intenciones iniciales:

- `recommendation`
- `comparison`
- `compatibility`
- `clarification`
- `out_of_domain`

Elementos que deben documentarse:

- Probabilidades previas.
- Evidencias/rasgos observados.
- Verosimilitudes.
- Calculo de probabilidades posteriores.
- Umbral de confianza.
- Ruta escogida y conducta bajo incertidumbre.

**Caso Bayes final aprobado:** `[POR DEFINIR]`

### 12.3 Flujo administrativo de productos

Modelos minimos recomendados:

| Modelo | Campos principales | Observaciones |
|---|---|---|
| `Product` | nombre, marca, modelo, SKU, categoria, descripcion, estado, activo | Estado inicial `draft`; solo `approved` llega al agente |
| `ProductImage` | producto, archivo/URL, principal, hash, texto alternativo | Validar tipo, tamano, dimensiones y duplicados |
| `ProductAttribute` | producto, clave, valor, unidad, fuente | Permite atributos diferentes por categoria |
| `Compatibility` | producto, plataforma, conexion, estado, notas, fuente | Estados: compatible, incompatible, desconocido |
| `Retailer` | nombre, dominio, activo, metodo de consulta | Lista blanca de proveedores permitidos |
| `PriceObservation` | producto, comercio, precio, moneda, URL, observado_en, estado | No sobrescribir historial; calcular precio vigente |
| `KnowledgeSource` | titulo, URL/archivo, version, fecha, licencia, hash | Fuente de verdad para RAG y afirmaciones |
| `ReindexJob` | producto, motivo, estado, intentos, error | Evita reindexar dentro de la solicitud del admin |

Flujo recomendado:

1. El administrador crea un producto en estado `draft`.
2. Adjunta imagen, atributos, compatibilidad y al menos una fuente.
3. Registra un precio manual o inicia una busqueda supervisada.
4. El sistema valida duplicados, campos requeridos y reglas P0/P1.
5. Un administrador aprueba el producto y los precios aceptados.
6. Se crea un trabajo de reindexacion.
7. El producto pasa a estar disponible para RAG y `search_approved_catalog`.
8. Toda modificacion relevante conserva auditoria y vuelve a marcar el producto para reindexar.

### 12.4 Flujo de busqueda supervisada de precios

**Recomendacion:** implementar primero precios manuales. La consulta en internet sera un adaptador opcional y nunca una dependencia para completar la Entrega 2.

1. El administrador selecciona un producto ya identificado por marca/modelo.
2. Ejecuta “Buscar precios”.
3. El adaptador consulta una fuente/API autorizada.
4. Normaliza nombre del comercio, precio, moneda, URL y fecha.
5. Descarta resultados sin correspondencia suficiente con el modelo buscado.
6. Marca duplicados, precios atipicos y gastos no confirmados.
7. Guarda resultados como `pending`.
8. El administrador abre la fuente y aprueba o rechaza cada resultado.
9. El agente solo consume precios `approved` y siempre muestra su fecha.

No incluir en E2:

- Scraping masivo de comercios.
- Saltar CAPTCHAs o controles anti-bot.
- Actualizacion automatica sin revision.
- Afirmaciones de disponibilidad, envio o garantia que la fuente no confirme.

### 12.5 Plan del prototipo de reconocimiento visual

**Decision recomendada:** preparar la integracion en E2 y entregar el modelo completo en E3. Si el equipo insiste en mostrarlo ahora, limitarlo a un POC de clasificacion de categoria.

Alcance aceptable del POC:

- Entrada: una imagen JPG/PNG de un periferico.
- Salida: hasta tres categorias candidatas con confianza.
- Clases iniciales: audifonos, teclado, raton, monitor, webcam y microfono `[POR DEFINIR]`.
- Modelo: preentrenado o transferencia de aprendizaje sencilla.
- Integracion: tool opcional `analyze_product_image` protegida por feature flag.
- Uso: sugerir categoria y buscar candidatos; nunca afirmar SKU/modelo exacto.
- Fallback: si la confianza es baja, pedir al usuario que confirme la categoria.

Fases:

1. Definir clases y ejemplos validos/no validos.
2. Reunir imagenes con licencia y separar entrenamiento, validacion y prueba sin duplicados.
3. Establecer una linea base con un modelo preentrenado.
4. Evaluar por clase y revisar errores frecuentes.
5. Integrar preprocesamiento, inferencia y contrato de salida.
6. Probar imagenes reales, multiples objetos y fondos complejos.
7. Documentar limitaciones y trasladar fine-tuning/deteccion avanzada a Entrega 3.

Metricas sugeridas para aprobar el POC:

- Macro F1 minimo: `[RECOMENDADO: 0.75 / POR DEFINIR]`.
- Recall minimo por clase: `[RECOMENDADO: 0.60 / POR DEFINIR]`.
- Confianza para aceptar categoria sin preguntar: `[RECOMENDADO: 0.70 / POR DEFINIR]`.
- Tiempo maximo de inferencia local por imagen: `[POR DEFINIR]`.
- Cero errores no controlados con formatos invalidos o clases desconocidas.

Condicion de cancelacion: si al inicio de la segunda mitad del Sprint 4 existen fallos en RAG, SBR, Bayes, Django o catalogo, WP-14 se mueve integramente a Entrega 3.

---

## 13. Estrategia de pruebas y criterios de calidad

### 13.1 Pruebas minimas

| Nivel | Casos obligatorios |
|---|---|
| Unitarias | Chunking, metadatos, reglas, conflictos, Bayes, catalogo, precios, serializers y validadores |
| Integracion | Ingesta -> indice -> retrieval; FastAPI -> Django; catalogo -> RAG; reglas -> respuesta |
| Contrato | Esquemas, codigos HTTP, campos requeridos y compatibilidad de versiones |
| End-to-end | Consulta normal, alta de producto, precio pendiente/aprobado, incompatibilidad, baja confianza y falla parcial |
| Evaluacion RAG | Preguntas con fuente conocida, sin fuente, ambiguas y fuera del corpus |
| Evaluacion de precios | Fuente permitida, fecha, moneda, duplicado, resultado atipico y proveedor caido |
| Evaluacion visual `[STRETCH]` | Formato invalido, multiples objetos, baja confianza, clases desconocidas y metricas por clase |
| Seguridad basica | Secretos fuera del repositorio, limites de entrada y logs sin datos sensibles |

### 13.2 Criterios de calidad

El resultado se considera aceptable si:

1. Toda respuesta que usa RAG incluye fuentes identificables.
2. El agente no afirma haber consultado una fuente cuando el retriever fallo.
3. Las reglas producen siempre el mismo resultado con los mismos hechos.
4. El modulo Bayes expone probabilidades y un umbral reproducible.
5. Django registra la conversacion y auditoria con el mismo `trace_id`.
6. Una falla de Django no derriba innecesariamente la inferencia.
7. El indice se reconstruye desde el corpus con un procedimiento documentado.
8. El conjunto de pruebas no consume el LLM real por defecto.
9. El README permite levantar ambos servicios sin conocimiento tribal.
10. No se publican claves, tokens, datos bancarios ni cadenas de pensamiento privadas.
11. Un producto nuevo no participa en recomendaciones hasta ser aprobado.
12. Todo precio mostrado incluye comercio, moneda y fecha de observacion.
13. Una falla del proveedor externo no borra el ultimo precio aprobado.
14. Cada skill registra entrada normalizada, resultado, duracion y errores sin exponer datos sensibles.
15. Si se incluye vision, el reporte muestra metricas y el sistema ofrece fallback manual.

### 13.3 Definition of Done por historia

- Criterios de aceptacion cumplidos.
- Codigo revisado por otra persona.
- Pruebas asociadas y ejecutadas.
- Documentacion actualizada.
- Sin secretos ni archivos generados innecesarios.
- Evidencia vinculada en JIRA.
- Demostrable en el entorno acordado.

---

## 14. Matriz de trazabilidad del entregable

| Requisito oficial | Trabajo asociado | Evidencia esperada |
|---|---|---|
| Mapa conceptual y red semantica | WP-01 / TK-RAG-03 | Diagramas y explicacion |
| Definir base de conocimientos | WP-02 / TK-RAG-04 | Corpus, manifiestos y README |
| Base vectorial e ingesta | WP-03 | Script, indice reproducible y prueba |
| Retriever integrado a LangChain | WP-04 / HU-RAG-01 | Demo, fuentes y pruebas |
| Sistema basado en reglas | WP-05 / EP-02 | Catalogo, motor, explicacion y tests |
| Teorema de Bayes | WP-06 / EP-03 | Documento de calculo, codigo y tests |
| Django/DRF | WP-07 / EP-04 | Modelos, admin, endpoints y migraciones |
| Contrato Django-FastAPI | WP-08 / TK-GES-04 | Documento, ejemplos y pruebas de contrato |
| Sprint 3 y Sprint 4 | WP-00 y WP-10 | Tablero, ceremonias, capturas y cierres |
| Sistema integrado versionado | WP-08 a WP-10 | Repositorio, tag/commit y guion de demo |
| Catalogo con imagen y precio | WP-11 / EP-06 | Modelos, admin, API, aprobacion y captura de demo |
| Skills de recomendacion | WP-13 / EP-07 | Contratos, logs, pruebas y comparacion explicada |
| Precios externos supervisados | WP-12 / EP-07 | Proveedor permitido, resultados pendientes y aprobacion |
| Vision artificial opcional | WP-14 / EP-08 | Modelo, metricas, errores conocidos y feature flag |

---

## 15. Riesgos y casos limite

| ID | Riesgo | Impacto | Mitigacion | Responsable | Estado |
|---|---|---|---|---|---|
| R-01 | Corpus insuficiente o poco confiable | Respuestas pobres/alucinadas | Fuentes oficiales, manifiestos y pruebas sin evidencia | `[ ]` | Abierto |
| R-02 | Precios desactualizados | Recomendacion engañosa | Presentarlos como referencia y exigir verificacion | `[ ]` | Abierto |
| R-03 | Cambio grande de carpetas rompe la E1 | Retrabajo | Pruebas de caracterizacion y migracion por etapas | `[ ]` | Abierto |
| R-04 | Duplicidad de estado entre FastAPI y Django | Historial inconsistente | Definir una sola fuente maestra y usar `trace_id` | `[ ]` | Abierto |
| R-05 | Reglas contradictorias | Resultados no deterministas | Prioridad, resolucion de conflictos y pruebas | `[ ]` | Abierto |
| R-06 | Bayes sin datos justificables | Modulo artificial | Dataset pequeño documentado y ejemplo numerico | `[ ]` | Abierto |
| R-07 | Dependencia del LLM real en pruebas | Costos y fallos intermitentes | Mock por defecto y pruebas contractuales | `[ ]` | Abierto |
| R-08 | Falta de evidencia JIRA | Incumplimiento academico | Responsable de evidencia y checklist por ceremonia | `[ ]` | Abierto |
| R-09 | Fecha oficial ya transcurrida o ambigua | Plan inviable | Confirmar D-12 antes de comprometer calendario | `[ ]` | Abierto |
| R-10 | Raiz Git y ejecucion local no coinciden | Versionado o comandos confusos | Documentar raiz real y ejecutar desde una sola ubicacion | `[ ]` | Abierto |
| R-11 | Sitios bloquean o prohiben la extraccion de precios | Funcion fragil o riesgo de uso | Utilizar API/fuente permitida, adaptador y modo manual | `[ ]` | Abierto |
| R-12 | Precio externo desactualizado o atipico | Mala recomendacion | Fecha, multiples observaciones, aprobacion humana y regla BR-018 | `[ ]` | Abierto |
| R-13 | Imagen maliciosa, enorme o incompatible | Caida o consumo excesivo | Limite de tamano, MIME real, dimensiones, aislamiento y rechazo seguro | `[ ]` | Abierto |
| R-14 | Modelo visual confunde categorias parecidas | Recomendacion incorrecta | Umbral, top-k, confirmacion del usuario y no identificar SKU | `[ ]` | Abierto |
| R-15 | Scope creep por vision y precios | No completar requisitos oficiales | Niveles A/B/C y criterio de corte obligatorio | `[ ]` | Abierto |
| R-16 | Producto administrativo sin evidencia entra al RAG | Contaminacion del conocimiento | Flujo borrador -> revision -> aprobado -> reindexado | `[ ]` | Abierto |

Casos limite que deben probarse:

- Consulta sin presupuesto.
- Presupuesto no numerico o en otra moneda.
- Producto fuera del corpus.
- Dos restricciones incompatibles.
- Consulta con varias intenciones.
- Confianza Bayes baja o empate.
- Fuente duplicada o fragmento vacio.
- Base vectorial vacia/no disponible.
- Django no disponible.
- LLM no disponible o limite de cuota.
- Intento de prompt injection dentro de una fuente.
- Solicitud de pago, dato bancario o compra real.
- Producto nuevo sin imagen o sin fuente.
- Misma imagen o SKU registrado dos veces.
- Precio en moneda distinta o sin impuestos/envio.
- Varios precios contradictorios para el mismo producto.
- Proveedor externo bloqueado, lento o sin resultados.
- Imagen con varios objetos, fondo complejo o categoria desconocida.
- Imagen con metadatos sensibles o archivo que no corresponde a una imagen real.

---

## 16. Paquete final de entrega

Antes de entregar deben existir, como minimo:

- [ ] Codigo versionado del agente FastAPI.
- [ ] Codigo versionado del servicio Django/DRF.
- [ ] Catalogo administrativo con producto, imagen, estado y precio manual.
- [ ] Flujo de aprobacion y reindexacion de productos.
- [ ] Skills de extraccion, catalogo, compatibilidad, reglas, comparacion y explicacion.
- [ ] Corpus y manifiestos autorizados.
- [ ] Pipeline de ingesta reproducible.
- [ ] Mapa conceptual y red semantica.
- [ ] Catalogo y documentacion de reglas.
- [ ] Documento y ejemplo del modulo Bayes.
- [ ] Contrato API entre servicios.
- [ ] Pruebas y reporte de resultados.
- [ ] README de instalacion y ejecucion.
- [ ] Variables de entorno de ejemplo sin secretos.
- [ ] Evidencias de Sprint 3 y 4.
- [ ] Guion de demostracion.
- [ ] Tag o commit final: `[POR DEFINIR]`.
- [ ] Presentacion o documento solicitado por el docente: `[POR CONFIRMAR]`.
- [ ] Busqueda externa de precios: `[INCLUIR SOLO SI NIVEL A ESTA COMPLETO]`.
- [ ] Modelo visual y reporte de metricas: `[INCLUIR SOLO COMO STRETCH O MOVER A E3]`.

---

## 17. Siguientes acciones recomendadas

### Primer bloque de trabajo

1. Confirmar D-12: fecha y formato real de entrega.
2. Confirmar D-20: si “BBR” significa SBR/reglas de negocio.
3. Confirmar D-01, D-02, D-03 y D-05 porque desbloquean el diseño tecnico.
4. Aprobar la separacion de alcance A/B/C y decidir si vision queda en E3.
5. Definir responsables y capacidad de Sprint 3.
6. Crear las epicas e historias anteriores en JIRA.
7. Elaborar el mapa conceptual y la red semantica antes de seleccionar documentos.
8. Definir modelos de Producto, Imagen, PrecioObservado, Fuente y EstadoAprobacion.
9. Definir el contrato FastAPI-Django antes de implementar ambos lados.
10. Agregar pruebas de caracterizacion y ejecutar la linea base.
11. Implementar una ruta vertical minima:

```text
1 producto aprobado con imagen y precio manual -> ingesta -> 1 consulta RAG
-> 1 decision Bayes -> reglas -> comparacion -> respuesta con fuente y fecha
-> registro completo en Django
```

12. Ampliar el corpus y los casos de prueba solo despues de validar esa ruta.
13. Agregar busqueda externa supervisada solo despues de completar el catalogo manual.
14. Agregar el POC visual solo despues de cerrar pruebas criticas del Nivel A.

### Pregunta prioritaria para la siguiente revision

`¿El dominio de la Entrega 2 seguira limitado exclusivamente a perifericos o se ampliara a compras generales?`

**Respuesta del equipo:** `[POR DEFINIR]`

---

## 18. Registro de cambios

| Version | Fecha | Cambio | Autor |
|---|---|---|---|
| 0.1 | 2026-10-14 | Estructura inicial basada en requisitos de la Entrega 2 y estado actual del prototipo | Codex + equipo `[POR VALIDAR]` |
| 0.2 | 2026-10-14 | Evaluacion de vision ML, skills de recomendacion, catalogo con imagen, precios externos y reglas de negocio ampliadas | Codex + equipo `[POR VALIDAR]` |
| `[ ]` | `[ ]` | `[DESCRIBIR CAMBIO]` | `[ ]` |

---

## 19. Revision final del plan

### Validacion contra la solicitud

- [x] Estructura todo el proyecto para incorporar la Entrega 2.
- [x] Separa componentes, responsabilidades y dependencias.
- [x] Incluye Sprint 3, Sprint 4, backlog, pruebas y evidencia.
- [x] Deja decisiones y campos editables donde falta informacion.
- [x] Mapea cada requisito oficial a una evidencia concreta.
- [x] Determina que nuevas ideas entran como nucleo, mejora o stretch.
- [x] Incluye catalogo administrable, imagenes, precios y aprobacion.
- [x] Define skills/tools de recomendacion y reglas de negocio sugeridas.
- [x] Protege la Entrega 2 del riesgo de alcance de vision y busqueda web.

### Elementos que deben validar las personas del equipo

- [ ] Fechas y formato final de entrega.
- [ ] Fuentes del conocimiento y categorias de producto.
- [ ] Base vectorial y modelo de embeddings.
- [ ] Caso exacto del modulo Bayes.
- [ ] Flujo definitivo entre frontend, FastAPI y Django.
- [ ] Responsables, estimaciones y capacidad.
- [ ] Umbrales cuantitativos de calidad.
- [ ] Fuente permitida para consultar precios y politica de vigencia.
- [ ] Confirmacion de que BBR se refiere al SBR.
- [ ] Decision de entregar el POC visual ahora o reservarlo para Entrega 3.

