"""Corre los casos de docs/demo/casos_demo.json contra un servidor y genera un reporte.

Uso:
    python scripts/probar_casos_demo.py                          # API local en el puerto 8010
    python scripts/probar_casos_demo.py --url https://compratech-api-xxxx.run.app

El reporte queda en docs/demo/resultados/ para revisar las respuestas y marcar cuáles
se muestran en la demo. Con AGENT_PROVIDER=groq cada caso consume tokens del LLM.
"""
from __future__ import annotations

import argparse
import json
import time
import uuid
from datetime import datetime
from pathlib import Path

import httpx


ROOT = Path(__file__).resolve().parents[1]
CASES_FILE = ROOT / "docs" / "demo" / "casos_demo.json"
RESULTS_DIR = ROOT / "docs" / "demo" / "resultados"


def run_case(client: httpx.Client, url: str, case: dict) -> list[dict]:
    session_id = str(uuid.uuid4())
    turns = []
    for message in case["mensajes"]:
        started = time.perf_counter()
        try:
            response = client.post(f"{url}/chat", json={"message": message, "session_id": session_id})
            elapsed = time.perf_counter() - started
            payload = response.json() if response.content else {}
            if response.status_code >= 400:
                payload = {"response": f"Error {response.status_code}: {payload.get('detail', '')}"}
        except httpx.HTTPError as error:
            elapsed = time.perf_counter() - started
            payload = {"response": f"Sin conexión: {error}"}
        turns.append({"mensaje": message, "segundos": elapsed, **payload})
    return turns


def format_turn(turn: dict) -> str:
    lines = [f"**Usuario:** {turn['mensaje']}", ""]
    lines.append(f"**CompraTech** ({turn['segundos']:.1f} s):")
    lines.append("")
    lines.extend(f"> {line}" if line else ">" for line in str(turn.get("response", "")).splitlines())
    lines.append("")
    agents = " → ".join(turn.get("agents_used") or []) or "—"
    tools = ", ".join(turn.get("tools_used") or []) or "—"
    lines.append(f"- Agentes: {agents}")
    lines.append(f"- Tools: {tools}")
    cards = turn.get("recommendations") or []
    if cards:
        names = "; ".join(
            f"{card['nombre']} ({card.get('precio') or 'sin precio'})" for card in cards
        )
        lines.append(f"- Tarjetas ({len(cards)}): {names}")
    comparison = turn.get("comparison")
    if comparison:
        products = " vs ".join(item["nombre"] for item in comparison["productos"])
        lines.append(f"- Comparación: {products} — criterios: {', '.join(comparison['criterios'])}")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", default="http://127.0.0.1:8010", help="URL base del API")
    parser.add_argument("--casos", nargs="*", help="Ids de casos a correr (por defecto todos)")
    args = parser.parse_args()

    url = args.url.rstrip("/")
    cases = json.loads(CASES_FILE.read_text(encoding="utf-8"))
    if args.casos:
        cases = [case for case in cases if case["id"] in args.casos]

    with httpx.Client(timeout=90) as client:
        health = client.get(f"{url}/health").json()
        print(f"Servidor {url} — proveedor: {health.get('provider')}")
        report = [
            "# Resultados de casos de demo",
            "",
            f"- Fecha: {datetime.now():%Y-%m-%d %H:%M}",
            f"- Servidor: {url}",
            f"- Proveedor: {health.get('provider')}",
            "",
            "Marca con [x] los casos que entran a la demo.",
            "",
        ]
        for case in cases:
            print(f"  {case['id']} {case['titulo']}...")
            turns = run_case(client, url, case)
            report.append(f"## [ ] {case['id']} — {case['titulo']}")
            report.append("")
            report.append(f"*Esperado:* {case['esperado']}")
            report.append("")
            report.extend(format_turn(turn) for turn in turns)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    output = RESULTS_DIR / f"resultados_{datetime.now():%Y%m%d_%H%M}.md"
    output.write_text("\n".join(report), encoding="utf-8")
    print(f"Reporte: {output}")


if __name__ == "__main__":
    main()
