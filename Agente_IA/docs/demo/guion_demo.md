# Guion de la demo en vivo

## Antes de presentar (el día anterior)

- [ ] El servidor en Cloud Run responde: `https://compratech-api-xxxx.run.app/health` dice
      `"provider": "groq"`.
- [ ] Correr los casos contra el servidor y elegir los que salen bien:
      ```powershell
      python scripts/probar_casos_demo.py --url https://compratech-api-xxxx.run.app
      ```
      Revisa el reporte en `docs/demo/resultados/` y marca con `[x]` los que entran.
- [ ] Crear la cuenta de la demo en Supabase y dejar una o dos conversaciones guardadas para
      mostrar el historial.
- [ ] Probar en el navegador y la computadora de la presentación. La voz depende de las voces
      instaladas; Edge trae Dalia y Jorge (es-MX).
- [ ] Plan B: dejar listo `docker compose up` en local con el mismo `.env`. Si no hay Internet,
      `AGENT_PROVIDER=mock` muestra tarjetas y comparación con datos de ejemplo.

## Recorrido sugerido (5–7 min)

| # | Qué se muestra | Qué decir | Caso |
|---|---|---|---|
| 1 | Abrir la URL pública | Interfaz, FastAPI, agentes y MCP corren en Cloud Run | — |
| 2 | Entrar con la cuenta de la demo | Supabase Auth; cada usuario ve solo su historial (RLS) | — |
| 3 | Petición con presupuesto | Tarjetas con imagen, precio y motivo; abajo los agentes y tools que participaron | C01 |
| 4 | Seguimiento | La memoria conserva presupuesto y uso | C02 |
| 5 | Comparación | Entra el comparador; tabla lado a lado con ganador | C03 |
| 6 | Compatibilidad | Las reglas evitan recomendaciones incorrectas | C04 |
| 7 | Fuera de dominio | El asistente se mantiene en su tema | C07 |
| 8 | Abrir el historial | La conversación se guardó con sus tarjetas | — |

## Si algo falla en vivo

- **"Groq alcanzó el límite de uso"**: esperar un minuto o pasar al siguiente caso. Conviene tener
  capturas de los casos elegidos.
- **La primera respuesta tarda**: Cloud Run arranca la instancia en frío. Abre la URL unos minutos
  antes para despertarla.
- **La sesión expiró**: volver a entrar. El historial sigue en Supabase.
