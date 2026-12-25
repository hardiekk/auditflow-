from datetime import date, timedelta

from fastapi.testclient import TestClient

from app.document_ai.providers import (
    CopilotCompletionResult,
    OpenRouterProvider,
    clean_prose_response,
)
from app.services.copilot_service import classify_intent


def _register(client: TestClient, org_name: str, email: str) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": org_name,
            "country_code": "IN",
            "email": email,
            "password": "Password123!",
            "full_name": "Ops Lead",
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}


def test_intent_classification_covers_all_12_intents():
    assert classify_intent("Hello", has_active_shipment_context=False)[0] == "greeting"
    assert classify_intent("Namaste", has_active_shipment_context=False)[0] == "greeting"
    assert classify_intent("How are you?", has_active_shipment_context=False)[0] == "general_conversation"
    assert classify_intent("What can you do?", has_active_shipment_context=False)[0] == "product_help"
    assert classify_intent("Explain AuditFlow AI", has_active_shipment_context=False)[0] == "product_help"
    assert classify_intent("What is demurrage?", has_active_shipment_context=False)[0] == "general_business_question"
    assert classify_intent("What is the weather in Mumbai?", has_active_shipment_context=False)[0] == "out_of_scope"
    assert classify_intent("Show delayed shipments", has_active_shipment_context=False)[0] == "shipment_query"
    assert classify_intent("Which documents are missing?", has_active_shipment_context=False)[0] == "document_query"
    assert classify_intent("Find quantity mismatches", has_active_shipment_context=False)[0] == "findings_query"
    assert classify_intent("Show chain-of-custody anomalies", has_active_shipment_context=False)[0] == "custody_query"
    assert classify_intent("Show high-risk shipments", has_active_shipment_context=False)[0] == "risk_query"
    assert classify_intent("Show Control Tower route deviations", has_active_shipment_context=False)[0] == "logistics_query"
    assert classify_intent("Summarize today's verification report", has_active_shipment_context=False)[0] == "report_query"


def test_clean_prose_response_strips_raw_json():
    assert clean_prose_response('{"response": "Hello! How can I help you today?"}') == "Hello! How can I help you today?"
    assert clean_prose_response('```json\n{"answer": "All shipments are on track."}\n```') == "All shipments are on track."
    cleaned = clean_prose_response('{"open_findings": []}')
    assert "{" not in cleaned and "}" not in cleaned
    assert "No matching items found." in cleaned


def test_copilot_conversational_memory_zero_org_leak_and_isolation(
    client: TestClient, monkeypatch
):
    h_a = _register(client, "Copilot Org Alpha", "alpha_copilot@example.com")
    h_b = _register(client, "Copilot Org Beta", "beta_copilot@example.com")

    # Enable OpenRouter on Org A via settings API
    upd = client.patch(
        "/api/v1/organization/settings",
        headers=h_a,
        json={"ai_processing_authorized": True, "ai_provider": "openrouter"},
    )
    assert upd.status_code == 200

    # Create a delayed shipment in Org A
    past_eta = (date.today() - timedelta(days=2)).isoformat()
    sh_resp = client.post(
        "/api/v1/shipments",
        headers=h_a,
        json={
            "reference_number": "SHP-DELAY-101",
            "direction": "export",
            "exporter_name": "Alpha Exports",
            "importer_name": "Berlin GmbH",
            "origin_country": "IN",
            "destination_country": "DE",
            "expected_delivery_date": past_eta,
            "operational_status": "delayed",
        },
    )
    assert sh_resp.status_code == 201
    shipment_id = sh_resp.json()["id"]

    # Create a secret shipment in Org B that must NEVER appear in Org A prompts
    client.post(
        "/api/v1/shipments",
        headers=h_b,
        json={
            "reference_number": "SHP-BETA-999",
            "direction": "import",
            "exporter_name": "Beta Secret",
            "importer_name": "Beta Corp",
            "origin_country": "US",
            "destination_country": "IN",
            "operational_status": "delayed",
        },
    )

    captured_calls: list[list[dict[str, str]]] = []

    def fake_chat_with_history(self, messages, *, temperature=0.25, max_tokens=900):
        captured_calls.append(messages)
        last_user = messages[-1]["content"]
        if "Authorized Organization Context" not in last_user:
            return CopilotCompletionResult(
                content="Hello! I'm **AuditFlow AI Copilot**. How can I assist you today?",
                status="ok",
                provider="openrouter",
                model_name="openai/gpt-4o-mini",
                usage={"prompt_tokens": 20, "completion_tokens": 12, "total_tokens": 32},
            )
        return CopilotCompletionResult(
            content="**Confirmed:** `SHP-DELAY-101` is delayed past its expected delivery date.\n\n**Next step:** Contact the carrier.",
            status="ok",
            provider="openrouter",
            model_name="openai/gpt-4o-mini",
            usage={"prompt_tokens": 120, "completion_tokens": 24, "total_tokens": 144},
        )

    monkeypatch.setattr(OpenRouterProvider, "chat_with_history", fake_chat_with_history)

    # 1. Greeting must NOT query DB or send org records to OpenRouter
    r_greet = client.post("/api/v1/copilot/query", headers=h_a, json={"question": "Hello"})
    assert r_greet.status_code == 200
    g_data = r_greet.json()
    assert g_data["intent"] == "greeting"
    assert g_data["ai_status"] == "ok"
    assert g_data["mode"] == "openrouter:openai/gpt-4o-mini"
    assert g_data["links"] == []
    assert "{" not in g_data["answer"]
    assert "SHP-DELAY-101" not in captured_calls[-1][-1]["content"]
    assert "Authorized Organization Context" not in captured_calls[-1][-1]["content"]

    conv_id = g_data["conversation_id"]

    # 2. Delayed shipments query injects ONLY Org A context and tracks focused shipment
    r_delay = client.post(
        "/api/v1/copilot/query",
        headers=h_a,
        json={"question": "Show delayed shipments.", "conversation_id": conv_id},
    )
    assert r_delay.status_code == 200
    d_data = r_delay.json()
    assert d_data["intent"] == "shipment_query"
    assert d_data["context_shipment_id"] == shipment_id
    assert "SHP-DELAY-101" in captured_calls[-1][-1]["content"]
    assert "SHP-BETA-999" not in captured_calls[-1][-1]["content"]

    # 3. Follow-up question uses conversation history & context_shipment_id automatically
    r_follow = client.post(
        "/api/v1/copilot/query",
        headers=h_a,
        json={"question": "Why is this shipment delayed?", "conversation_id": conv_id},
    )
    assert r_follow.status_code == 200
    f_data = r_follow.json()
    assert f_data["context_shipment_id"] == shipment_id
    # History contains earlier turns
    assert len(captured_calls[-1]) >= 5
    assert "focused_shipment" in captured_calls[-1][-1]["content"]

    # 4. What should I do next? stays anchored on SHP-DELAY-101
    r_next = client.post(
        "/api/v1/copilot/query",
        headers=h_a,
        json={"question": "What should I do next?", "conversation_id": conv_id},
    )
    assert r_next.status_code == 200
    assert r_next.json()["context_shipment_id"] == shipment_id

    # 5. Conversation list & isolation across organizations
    convs_a = client.get("/api/v1/copilot/conversations", headers=h_a)
    assert convs_a.status_code == 200
    assert any(c["id"] == conv_id for c in convs_a.json())

    conv_detail_b = client.get(f"/api/v1/copilot/conversations/{conv_id}", headers=h_b)
    assert conv_detail_b.status_code == 404
    conv_del_b = client.delete(f"/api/v1/copilot/conversations/{conv_id}", headers=h_b)
    assert conv_del_b.status_code == 404


def test_copilot_openrouter_failure_reports_unavailable_honestly(
    client: TestClient, monkeypatch
):
    h_a = _register(client, "Copilot Failure Org", "fail_copilot@example.com")
    upd = client.patch(
        "/api/v1/organization/settings",
        headers=h_a,
        json={"ai_processing_authorized": True, "ai_provider": "openrouter"},
    )
    assert upd.status_code == 200

    def fake_failed_openrouter(self, messages, *, temperature=0.25, max_tokens=900):
        return CopilotCompletionResult(
            content=None,
            status="unavailable",
            provider="openrouter",
            error_message="OpenRouter authentication failed (HTTP 401). Please update OPENROUTER_API_KEY.",
        )

    monkeypatch.setattr(OpenRouterProvider, "chat_with_history", fake_failed_openrouter)

    # Org query falls back cleanly to deterministic grounded mode with explicit AI unavailable error
    res = client.post(
        "/api/v1/copilot/query",
        headers=h_a,
        json={"question": "Which shipments are delayed?"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["ai_status"] == "unavailable"
    assert "401" in (body["ai_error"] or "")
    assert "openrouter:" not in body["mode"]
    assert "Confirmed records:" in body["answer"]

    # Greeting also reports unavailable cleanly without faking a model name
    greet = client.post("/api/v1/copilot/query", headers=h_a, json={"question": "Hello"})
    assert greet.status_code == 200
    g_body = greet.json()
    assert g_body["ai_status"] == "unavailable"
    assert g_body["mode"] == "assistant_unavailable"
