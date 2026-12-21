from adclens.lab import create_app


def test_local_evidence_review():
    client = create_app().test_client()
    assert 'href="/evidence"' in client.get("/").text
    assert client.get("/evidence").text.count("<select ") == 8
    response = client.post(
        "/evidence", data={"identity": "yes", "binding": "no", "safety": "<script>"}
    )
    assert response.status_code == 200
    assert response.text.count("<strong>Unknown</strong>") == 6
    assert "<strong>Documented</strong>" in response.text
    assert "<strong>Gap reported</strong>" in response.text
    assert "<script>" not in response.text
    assert response.headers["Cache-Control"] == "no-store"
