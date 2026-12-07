# Contrato de `/chat` entre la interfaz y los agentes

Propuesta de la Persona C para acordar con A y B en la semana 1. La interfaz ya dibuja todo lo
que aparece aquí. Para probarla sin agentes reales, arranca el API con `AGENT_PROVIDER=mock`: el
modo de prueba devuelve tarjetas y comparaciones con productos de ejemplo.

La fuente de verdad son los modelos de Pydantic en [`app/schemas.py`](../../app/schemas.py). Si
cambia un campo, se cambia ahí y en este documento.

## Petición

`POST /chat`

```json
{
  "message": "Busco audífonos inalámbricos para Xbox, tengo 1500 pesos",
  "session_id": "3f0c3a4e-2a7b-4c1e-9b8d-1a2b3c4d5e6f"
}
```

- `session_id`: la interfaz genera un UUID por conversación. Con sesión iniciada **debe** ser un
  UUID, porque es el id de la conversación en Supabase.
- Cabecera opcional `Authorization: Bearer <access_token de Supabase>`. Sin ella, el chat
  funciona en modo anónimo, salvo que `AUTH_REQUIRED=true`.

## Respuesta

```json
{
  "response": "Texto que lee el usuario y que el bot dice en voz alta.",
  "session_id": "3f0c3a4e-...",
  "provider": "groq",
  "agents_used": ["coordinador", "buscador", "recomendador"],
  "tools_used": ["analizar_peticion", "buscar_productos", "filtrar_presupuesto"],
  "recommendations": [
    {
      "id": "prod-123",
      "nombre": "Audífonos X",
      "marca": "Marca",
      "tipo": "audifonos",
      "imagen_url": "https://.../x.png",
      "precio": 1399,
      "moneda": "MXN",
      "fecha_precio": "2026-12-01",
      "url": "https://fabricante.com/ficha",
      "motivo": "Por qué encaja con la petición (1 o 2 frases).",
      "caracteristicas": ["Inalámbricos 2.4 GHz", "Compatibles con Xbox"],
      "puntuacion": 0.86,
      "sentimiento": "positivo",
      "es_ejemplo": false
    }
  ],
  "comparison": null
}
```

| Campo | Obligatorio | Quién lo llena | Cómo se ve en la interfaz |
|---|---|---|---|
| `response` | Sí | Coordinador (A) | Burbuja de texto y voz |
| `agents_used` | No | Coordinador (A), en orden de ejecución | Chips morados unidos por flechas |
| `tools_used` | No | Cada tool MCP que se llamó (A/B) | Chips en monoespaciado |
| `recommendations` | No | Recomendador (A) con datos del catálogo (B) | Tarjetas con imagen, precio y motivo |
| `comparison` | No | Comparador (A) | Tabla lado a lado |

### Tarjeta (`recommendations[]`)

- `nombre` y `motivo` son obligatorios. Lo demás es opcional y la tarjeta se adapta: sin
  `imagen_url` muestra un marcador con las iniciales del tipo, y sin `precio` muestra "Precio no
  disponible".
- `tipo`: usa estos valores para que la etiqueta salga bonita: `audifonos`, `teclado`, `mouse`,
  `monitor`, `webcam`, `microfono`, `control`, `bocina`. Otros valores se muestran tal cual.
- `puntuacion`: de 0 a 1. Se muestra como "coincidencia" con una barra.
- `sentimiento`: `positivo`, `neutral` o `negativo`. Sale del análisis de reseñas de A.
- `fecha_precio`: cuándo se consultó el precio. Se muestra junto a él.
- `url` e `imagen_url`: solo se aceptan `http`/`https`.
- `es_ejemplo`: `true` solo para datos de prueba. Muestra la etiqueta "Ejemplo".

### Comparación (`comparison`)

```json
{
  "criterios": ["Conexión", "Batería", "Peso"],
  "productos": [
    {"id": "a", "nombre": "Producto A", "imagen_url": null, "precio": 1399, "moneda": "MXN",
     "valores": {"Conexión": "2.4 GHz", "Batería": "15 h", "Peso": "290 g"}},
    {"id": "b", "nombre": "Producto B", "imagen_url": null, "precio": 799, "moneda": "MXN",
     "valores": {"Conexión": "3.5 mm", "Batería": "No aplica", "Peso": "250 g"}}
  ],
  "ganador_id": "a",
  "resumen": "Para tu caso conviene A porque...",
  "es_ejemplo": false
}
```

- Mínimo 2 productos. Las claves de `valores` deben coincidir con `criterios`; si falta alguna, la
  celda muestra "—".
- `ganador_id` resalta la columna con la etiqueta "Recomendado".
- Si llegan `comparison` y `recommendations` a la vez, la comparación se dibuja primero.

## Cómo conectar el coordinador (Persona A)

[`app/main.py`](../../app/main.py) solo llama a `agent.chat(message=..., session_id=...)` y espera
un `AgentResult` (definido en [`app/agent.py`](../../app/agent.py)):

```python
from app.agent import AgentResult
from app.schemas import ComparisonView, ProductCard

class Coordinador:
    def chat(self, message: str, session_id: str) -> AgentResult:
        ...
        return AgentResult(
            response=texto,
            agents_used=["coordinador", "buscador", "recomendador"],
            tools_used=["analizar_peticion", "buscar_productos"],
            recommendations=[ProductCard(nombre=..., motivo=..., precio=...)],
            comparison=None,  # o ComparisonView(...) si entró el comparador
        )
```

Para cambiar de agente basta con reemplazar la línea `agent = ShoppingAssistantAgent(...)` en
`app/main.py`, o agregar `AGENT_PROVIDER=multiagente` en `app/config.py`. Los campos se validan con
Pydantic: si el coordinador devuelve algo mal formado, el error aparece en los logs del API.

Nota: con sesión iniciada, `session_id` llega como `"<user_id>:<conversation_id>"` para que la
memoria de cada usuario quede aislada. El coordinador debe usarlo como clave opaca.

## Historial (Persona C, ya implementado)

Con sesión iniciada, el API guarda en Supabase cada mensaje y su `payload` (tarjetas,
comparación, agentes y tools). Así, al abrir una conversación del historial, todo se vuelve a
dibujar igual. Tablas y políticas RLS:
[`supabase/migrations/20261207000000_historial_conversaciones.sql`](../../supabase/migrations/20261207000000_historial_conversaciones.sql).

| Método | Ruta | Uso |
|---|---|---|
| `GET` | `/conversations` | Lista las conversaciones del usuario |
| `GET` | `/conversations/{id}/messages` | Mensajes con su `payload` |
| `DELETE` | `/conversations/{id}` | Borra una conversación |
| `GET` | `/config.js` | Configuración pública de la interfaz (URL del API y clave anon de Supabase) |

El log de llamadas a tools (Persona B) va en tablas propias. No hace falta tocar estas.
