"""Tests de bout en bout : API, règles des jalons et outils MCP, sur une base SQLite en mémoire."""

import json
import os

os.environ["TOWER_DATABASE_URL"] = "sqlite://"
os.environ["TOWER_ADMIN_TOKEN"] = "secret-test"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import mcp_server  # noqa: E402
from app.db import Base, engine  # noqa: E402
from app.main import app, safe_file  # noqa: E402

ADMIN = {"X-Tower-Token": "secret-test"}


@pytest.fixture(autouse=True)
def fresh_db():
    from app import models  # noqa: F401

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def tool(name, **kwargs):
    return json.loads(getattr(mcp_server, name)(**kwargs))


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_projet_cree_par_un_agent_visible_dans_l_interface(client):
    created = tool("creer_projet", nom="ArchivizAI", description="Rendus d'architecture par IA")
    assert created["slug"] == "archivizai"
    projects = client.get("/api/projects").json()
    assert [p["slug"] for p in projects] == ["archivizai"]
    assert projects[0]["pending_validations"] == 0


def test_cycle_jalon_complet(client):
    tool("creer_projet", nom="ArchivizAI")
    milestone = tool(
        "demander_validation",
        slug="archivizai",
        type_jalon="go_no_go",
        titre="Audit stratégique",
        resume="Modèle économique déficitaire, à revoir avant le paiement.",
        livrables=["docs/strategie/audit.md"],
    )
    assert milestone["status"] == "en_attente"
    assert client.get("/api/projects").json()[0]["pending_validations"] == 1

    # Sans jeton, l'interface ne peut pas décider.
    r = client.post(f"/api/milestones/{milestone['id']}/decision", json={"status": "valide"})
    assert r.status_code == 401

    r = client.post(
        f"/api/milestones/{milestone['id']}/decision",
        json={"status": "valide", "comment": "OK, on revoit les prix."},
        headers=ADMIN,
    )
    assert r.status_code == 200 and r.json()["status"] == "valide"

    # L'agent lit la réponse et la décision est journalisée.
    lu = tool("lire_validation", id_jalon=milestone["id"])
    assert lu["status"] == "valide" and lu["decision_comment"] == "OK, on revoit les prix."
    overview = client.get("/api/projects/archivizai").json()
    assert overview["decisions"][0]["author"] == "humain"

    # Un jalon ne se décide qu'une fois.
    r = client.post(f"/api/milestones/{milestone['id']}/decision", json={"status": "refuse"}, headers=ADMIN)
    assert r.status_code == 422


def test_aucun_outil_mcp_ne_valide_un_jalon():
    import asyncio

    names = {t.name for t in asyncio.run(mcp_server.mcp.list_tools())}
    assert "demander_validation" in names
    assert not any(word in n for n in names for word in ("valider", "decider", "approuver"))


def test_valeurs_invalides_refusees(client):
    tool("creer_projet", nom="Test")
    err = tool("demander_validation", slug="test", type_jalon="nimporte", titre="x", resume="y")
    assert "erreur" in err
    assert "erreur" in tool("lire_projet", slug="inconnu")


def test_features_bugs_livrables(client):
    tool("creer_projet", nom="ArchivizAI")
    feature = tool("proposer_feature", slug="archivizai", titre="Pages de références", source="humain", priorite="haute")
    bug = tool("signaler_bug", slug="archivizai", titre="Connexion e-mail refusée", gravite="haute", source="audit")
    tool("deposer_livrable", slug="archivizai", agent="analyste-finance", titre="Business model", chemin="docs/strategie/finance.md")
    tool("enregistrer_decision", slug="archivizai", titre="Garder Django", justification="Appli en ligne", auteur="architecte")

    r = client.post(f"/api/features/{feature['id']}/status", json={"status": "acceptee"}, headers=ADMIN)
    assert r.json()["status"] == "acceptee"
    tool("mettre_a_jour_bug", id_bug=bug["id"], statut="corrige", lien_pr="https://github.com/x/y/pull/1")

    overview = client.get("/api/projects/archivizai").json()
    assert overview["features"][0]["status"] == "acceptee"
    assert overview["bugs"][0]["status"] == "corrige"
    assert overview["deliverables"][0]["agent"] == "analyste-finance"
    assert overview["decisions"][0]["title"] == "Garder Django"


def test_journal_des_agents(client):
    r = client.post("/api/agent-runs", json={"agent_type": "louk-studio:analyste-finance", "summary": "fini"})
    assert r.status_code == 201
    assert client.get("/api/agent-runs").json()[0]["agent_type"] == "louk-studio:analyste-finance"


def test_mcp_repond_en_http(client):
    """Le serveur MCP monté sur /mcp répond à une initialisation de session."""
    r = client.post(
        "/mcp/",
        headers={"Accept": "application/json, text/event-stream", "Content-Type": "application/json", "Host": "localhost:8010"},
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}},
        },
    )
    assert r.status_code == 200, r.text
    assert "louk-tower" in r.text


def test_l_interface_ne_sert_que_ses_fichiers(tmp_path):
    root = tmp_path / "dist"
    root.mkdir()
    (root / "index.html").write_text("ok")
    secret = tmp_path / "secret.txt"
    secret.write_text("secret")
    assert safe_file(root, "index.html") is not None
    assert safe_file(root, "../secret.txt") is None
    assert safe_file(root, str(secret)) is None
