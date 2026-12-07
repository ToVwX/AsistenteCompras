import os

os.environ["AGENT_PROVIDER"] = "mock"

from fastapi.testclient import TestClient

from app.main import app
from app.tools import verificar_compatibilidad


client = TestClient(app)


def test_frontend_is_served() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "CompraTech" in response.text
    assert "/static/bot-compratech.png" in response.text


def test_frontend_assets_are_served() -> None:
    styles = client.get("/static/styles.css")
    script = client.get("/static/app.js")
    voice = client.get("/static/voice.js")
    assert styles.status_code == 200
    assert "overflow-y: auto" in styles.text
    assert script.status_code == 200
    assert "Escuchar" in script.text
    assert voice.status_code == 200
    assert "preferredSpanishVoice" in voice.text
    assert "pause()" in voice.text and "resume()" in voice.text
    for module in ("format.js", "examples.js", "render.js", "auth.js"):
        assert client.get(f"/static/{module}").status_code == 200


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["provider"] == "mock"


def test_chat_returns_mock_response() -> None:
    response = client.post(
        "/chat",
        json={
            "message": "Busco audifonos inalambricos por menos de 1500 pesos",
            "session_id": "test",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["session_id"] == "test"
    assert payload["provider"] == "mock"
    assert payload["response"]
    assert payload["intent"] == "buscar"
    assert payload["agents_used"] == ["coordinador", "buscador", "recomendador"]
    assert payload["plan"][-1] == "recomendador.recomendar"


def test_chat_rejects_blank_message() -> None:
    response = client.post("/chat", json={"message": "   "})
    assert response.status_code == 422


def test_reset_session() -> None:
    response = client.delete("/sessions/test")
    assert response.status_code == 200
    assert response.json()["session_id"] == "test"


def test_xbox_bluetooth_compatibility_warning() -> None:
    result = verificar_compatibilidad.invoke(
        {
            "periferico": "audifonos",
            "plataforma": "Xbox Series S",
            "conexion": "Bluetooth",
        }
    )
    assert "Bluetooth generico" in result
    assert "Xbox" in result


def test_chat_redirects_topics_unrelated_to_peripherals() -> None:
    response = client.post(
        "/chat",
        json={
            "message": "Explicame como cocinar una pizza",
            "session_id": "fuera-de-dominio",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert "Solo puedo ayudarte" in payload["response"]
    assert "perifericos" in payload["response"]
    assert payload["tools_used"] == []


def test_frontend_config_is_public_and_has_no_secrets() -> None:
    response = client.get("/config.js")
    assert response.status_code == 200
    assert "window.COMPRATECH_CONFIG" in response.text
    assert "supabaseAnonKey" in response.text
    assert "GROQ" not in response.text.upper()


def test_mock_returns_sample_product_cards() -> None:
    response = client.post(
        "/chat",
        json={"message": "Busco audifonos para Xbox, tengo 1500 pesos", "session_id": "cards"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["recommendations"]
    card = payload["recommendations"][0]
    assert {"nombre", "precio", "motivo", "imagen_url"} <= card.keys()
    assert card["es_ejemplo"] is True
    assert payload["agents_used"] == ["coordinador", "buscador", "recomendador"]
    assert "buscar_productos" in payload["tools_used"]
    assert payload["comparison"] is None


def test_mock_returns_side_by_side_comparison() -> None:
    response = client.post(
        "/chat",
        json={"message": "Compara dos teclados para programar", "session_id": "compare"},
    )
    payload = response.json()
    comparison = payload["comparison"]
    assert comparison is not None
    assert len(comparison["productos"]) == 2
    for product in comparison["productos"]:
        assert set(comparison["criterios"]) == set(product["valores"])
    assert "comparador" in payload["agents_used"]


def test_history_endpoints_need_supabase() -> None:
    assert client.get("/conversations").status_code == 503


class FakeSupabase:
    """Sustituye a Supabase en pruebas: un token valido y conversaciones en memoria."""

    def __init__(self) -> None:
        self.messages: dict[str, list[dict]] = {}

    def verify_token(self, token: str):
        from app.supabase_client import AuthUser

        return AuthUser(id="user-1", email="demo@example.com", token=token) if token == "ok" else None

    def save_exchange(self, user, conversation_id, user_text, assistant_text, payload) -> None:
        rows = self.messages.setdefault(conversation_id, [])
        rows.append({"role": "user", "content": user_text, "payload": {}, "created_at": "2026-12-07T10:00:00Z"})
        rows.append({"role": "assistant", "content": assistant_text, "payload": payload, "created_at": "2026-12-07T10:00:01Z"})

    def list_messages(self, user, conversation_id):
        return self.messages.get(conversation_id, [])

    def list_conversations(self, user, limit: int = 50):
        return [
            {"id": cid, "title": rows[0]["content"], "created_at": "2026-12-07T10:00:00Z", "updated_at": "2026-12-07T10:00:01Z"}
            for cid, rows in self.messages.items()
        ]

    def delete_conversation(self, user, conversation_id) -> None:
        self.messages.pop(conversation_id, None)


def test_signed_in_chat_is_saved_to_history(monkeypatch) -> None:
    import app.main as main

    fake = FakeSupabase()
    monkeypatch.setattr(main, "supabase", fake)
    conversation_id = "3f0c3a4e-2a7b-4c1e-9b8d-1a2b3c4d5e6f"
    headers = {"Authorization": "Bearer ok"}

    response = client.post(
        "/chat",
        headers=headers,
        json={"message": "Busco un monitor para diseño", "session_id": conversation_id},
    )
    assert response.status_code == 200
    stored = fake.messages[conversation_id]
    assert [row["role"] for row in stored] == ["user", "assistant"]
    assert stored[1]["payload"]["recommendations"]

    conversations = client.get("/conversations", headers=headers).json()
    assert conversations[0]["id"] == conversation_id
    history = client.get(f"/conversations/{conversation_id}/messages", headers=headers).json()
    assert history[1]["payload"]["agents_used"]

    assert client.delete(f"/conversations/{conversation_id}", headers=headers).status_code == 200
    assert conversation_id not in fake.messages


def test_invalid_token_and_conversation_id_are_rejected(monkeypatch) -> None:
    import app.main as main

    monkeypatch.setattr(main, "supabase", FakeSupabase())
    bad_token = client.post(
        "/chat",
        headers={"Authorization": "Bearer caducado"},
        json={"message": "Busco un mouse", "session_id": "3f0c3a4e-2a7b-4c1e-9b8d-1a2b3c4d5e6f"},
    )
    assert bad_token.status_code == 401
    bad_id = client.post(
        "/chat",
        headers={"Authorization": "Bearer ok"},
        json={"message": "Busco un mouse", "session_id": "no-es-uuid"},
    )
    assert bad_id.status_code == 422
    assert client.get("/conversations").status_code == 401


def test_supabase_client_sends_user_token_and_expected_requests() -> None:
    import json

    import httpx

    from app.config import Settings
    from app.supabase_client import SupabaseClient

    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if request.url.path == "/auth/v1/user":
            if request.headers["Authorization"] == "Bearer good":
                return httpx.Response(200, json={"id": "u1", "email": "a@b.c"})
            return httpx.Response(401, json={"msg": "invalid"})
        if request.method == "GET":
            return httpx.Response(200, json=[])
        return httpx.Response(201)

    settings = Settings(supabase_url="https://demo.supabase.co", supabase_anon_key="anon")
    supa = SupabaseClient(settings)
    supa._http = httpx.Client(transport=httpx.MockTransport(handler))

    assert supa.verify_token("bad") is None
    user = supa.verify_token("good")
    assert user.id == "u1"
    supa.verify_token("good")  # segunda vez sale de la cache
    assert sum(call.url.path == "/auth/v1/user" for call in calls) == 2

    supa.save_exchange(user, "c1", "Hola " * 30, "Respuesta", {"tools_used": ["x"]})
    insert_conv, patch_conv, insert_msgs = calls[-3:]
    assert insert_conv.headers["Prefer"].startswith("resolution=ignore-duplicates")
    assert len(json.loads(insert_conv.content)["title"]) <= 60
    assert patch_conv.method == "PATCH" and patch_conv.url.params["id"] == "eq.c1"
    rows = json.loads(insert_msgs.content)
    assert [row["role"] for row in rows] == ["user", "assistant"]
    assert rows[1]["payload"] == {"tools_used": ["x"]}
    assert all(call.headers["apikey"] == "anon" for call in calls)
    assert all(call.headers["Authorization"] == "Bearer good" for call in calls[-3:])
