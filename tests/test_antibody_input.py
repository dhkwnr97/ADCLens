from adclens.lab import create_app


def test_pair_only():
    client = create_app().test_client()
    assert 'action="/antibody"' in client.get("/").text
    response = client.post("/antibody", data={"vh": "evq l\nves", "vl": "DIQMT", "antigen": " "})
    assert "VH · 7 residues" in response.text
    assert "Record the antigen" in response.text
    assert "DIQMT" not in response.text
    assert response.headers["Cache-Control"] == "no-store"


def test_pair_and_antigen():
    response = (
        create_app()
        .test_client()
        .post("/antibody", data={"vh": "evql", "vl": "EV QL", "antigen": "ACDFG"})
    )
    assert "are identical" in response.text
    assert "Antigen · 5 residues" in response.text
    assert "isoform" in response.text


def test_invalid_pair():
    client = create_app().test_client()
    for field, value in [("vh", ""), ("vl", ">clone"), ("antigen", "AX"), ("vl", "ß")]:
        data = {"vh": "EVQL", "vl": "DIQM", field: value}
        assert client.post("/antibody", data=data).status_code == 400
