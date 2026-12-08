import uuid


async def test_health_endpoint(client):
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"
    assert data["app_name"] == "NEXUS AI"


async def test_session_lifecycle(client):
    # 1. Create a research session
    create_resp = await client.post(
        "/api/v1/sessions",
        json={"initial_query": "How do multi-agent systems verify sources?"},
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    session_id = created["id"]
    assert created["status"] == "pending"
    assert created["langgraph_thread_id"] == session_id

    # 2. List sessions
    list_resp = await client.get("/api/v1/sessions")
    assert list_resp.status_code == 200
    sessions = list_resp.json()
    assert len(sessions) == 1
    assert sessions[0]["id"] == session_id

    # 3. Add an agent_step message with metadata
    msg_resp = await client.post(
        f"/api/v1/sessions/{session_id}/messages",
        json={
            "role": "agent_step",
            "agent_node": "planner",
            "content": "Generated 3 sub-questions.",
            "metadata": {"sub_questions": 3},
        },
    )
    assert msg_resp.status_code == 201
    msg_data = msg_resp.json()
    assert msg_data["agent_node"] == "planner"
    assert msg_data["metadata"] == {"sub_questions": 3}

    # 4. Get session details with ordered messages
    detail_resp = await client.get(f"/api/v1/sessions/{session_id}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert len(detail["messages"]) == 2
    assert detail["messages"][0]["role"] == "user"
    assert detail["messages"][1]["role"] == "agent_step"

    # 5. Delete session and verify 404 afterwards
    del_resp = await client.delete(f"/api/v1/sessions/{session_id}")
    assert del_resp.status_code == 204

    missing_resp = await client.get(f"/api/v1/sessions/{session_id}")
    assert missing_resp.status_code == 404


async def test_get_unknown_session_returns_404(client):
    unknown_id = uuid.uuid4()
    resp = await client.get(f"/api/v1/sessions/{unknown_id}")
    assert resp.status_code == 404
