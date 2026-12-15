"""Missions : déclenchement par l'humain ou après un jalon, prise par l'exécutant, état des projets."""

import json
import os

os.environ.setdefault("TOWER_DATABASE_URL", "sqlite://")
os.environ.setdefault("TOWER_ADMIN_TOKEN", "secret-test")

import pytest  # noqa: E402

from app import mcp_server  # noqa: E402
from app.config import settings  # noqa: E402
from app.db import Base, engine  # noqa: E402

ADMIN = {"X-Tower-Token": "secret-test"}
RUNNER = {"X-Runner-Token": "runner-test"}


@pytest.fixture(autouse=True)
def fresh_db(monkeypatch):
    from app import models  # noqa: F401

    monkeypatch.setattr(settings, "admin_token", "secret-test")
    monkeypatch.setattr(settings, "runner_token", "runner-test")
    monkeypatch.setattr(settings, "auto_resume", True)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


def tool(name, **kwargs):
    return json.loads(getattr(mcp_server, name)(**kwargs))


def projet(path=r"D:\DATA\2025-11-24_archivizai\archivizai"):
    tool("creer_projet", nom="ArchivizAI", chemin_local=path)


def status(client):
    return client.get("/api/projects").json()[0]["status"]


def test_mission_exige_un_dossier(client):
    projet(path="")
    r = client.post("/api/projects/archivizai/missions", json={"kind": "audit"}, headers=ADMIN)
    assert r.status_code == 422 and "dossier" in r.json()["detail"]
    r = client.post("/api/projects/archivizai/location", json={"local_path": r"D:\DATA\x"}, headers=ADMIN)
    assert r.status_code == 200
    assert client.post("/api/projects/archivizai/missions", json={"kind": "audit"}, headers=ADMIN).status_code == 201


def test_cycle_mission_par_l_executant(client):
    projet()
    assert status(client)["code"] == "repos"
    m = client.post("/api/projects/archivizai/missions", json={"kind": "audit", "instructions": "Insiste sur le prix"}, headers=ADMIN).json()
    assert m["status"] == "en_file" and m["created_by"] == "humain"
    # Exécutant arrêté : la tour le dit.
    st = status(client)
    assert st["code"] == "file" and "arrêté" in st["detail"]
    # Une seule mission active par projet.
    assert client.post("/api/projects/archivizai/missions", json={"kind": "plan"}, headers=ADMIN).status_code == 422

    # Sans jeton, l'exécutant n'a rien.
    assert client.post("/api/runner/claim", json={"host": "pc"}).status_code == 401
    got = client.post("/api/runner/claim", json={"host": "pc-fixe"}, headers=RUNNER).json()["mission"]
    assert got["prompt"] == "/louk-studio:etude-strategique audit"
    assert got["local_path"].endswith("archivizai") and "Insiste sur le prix" in got["system"]
    assert client.get("/api/runner").json()["online"] is True

    client.post(f"/api/missions/{got['id']}/progress", json={"activity": "Lance l'agent Analyste finance", "session_id": "s-1"}, headers=RUNNER)
    st = status(client)
    assert st["code"] == "mission" and st["detail"] == "Lance l'agent Analyste finance"
    # Pas de seconde mission prise tant que la première tourne.
    assert client.post("/api/runner/claim", json={"host": "pc-fixe"}, headers=RUNNER).json()["mission"] is None

    # L'agent demande la validation, la mission se termine : le projet attend l'humain.
    tool("demander_validation", slug="archivizai", type_jalon="go_no_go", titre="Audit", resume="r")
    client.post(f"/api/missions/{got['id']}/finish", json={"status": "terminee", "result": "Jalon demandé"}, headers=RUNNER)
    assert status(client)["code"] == "validation"


def test_validation_relance_le_directeur(client):
    projet()
    jalon = tool("demander_validation", slug="archivizai", type_jalon="go_no_go", titre="Audit", resume="r")
    client.post(f"/api/milestones/{jalon['id']}/decision", json={"status": "valide", "comment": "Entreprise, SIRET ok"}, headers=ADMIN)
    active = client.get("/api/missions?active=true").json()
    assert len(active) == 1
    auto = active[0]
    assert auto["kind"] == "reprendre" and auto["created_by"] == "auto" and "validé" in auto["reason"]
    got = client.post("/api/runner/claim", json={"host": "pc"}, headers=RUNNER).json()["mission"]
    assert got["prompt"] == "/louk-studio:reprendre" and "Entreprise, SIRET ok" in got["system"]


def test_pas_de_relance_sans_dossier_ni_si_desactivee(client, monkeypatch):
    projet(path="")
    jalon = tool("demander_validation", slug="archivizai", type_jalon="go_no_go", titre="A", resume="r")
    client.post(f"/api/milestones/{jalon['id']}/decision", json={"status": "refuse"}, headers=ADMIN)
    assert client.get("/api/missions?active=true").json() == []
    client.post("/api/projects/archivizai/location", json={"local_path": r"D:\DATA\x"}, headers=ADMIN)
    monkeypatch.setattr(settings, "auto_resume", False)
    jalon = tool("demander_validation", slug="archivizai", type_jalon="stack", titre="B", resume="r")
    client.post(f"/api/milestones/{jalon['id']}/decision", json={"status": "valide"}, headers=ADMIN)
    assert client.get("/api/missions?active=true").json() == []


def test_session_ouverte_bloque_la_mission_et_etats(client):
    projet()
    folder = "/mnt/d/DATA/2025-11-24_archivizai/archivizai/backend"
    client.post("/api/work", json={"session_id": "humain-1", "event": "debut", "folder": folder})
    assert status(client)["code"] == "actif"
    m = client.post("/api/projects/archivizai/missions", json={"kind": "plan"}, headers=ADMIN).json()
    assert client.post("/api/runner/claim", json={"host": "pc"}, headers=RUNNER).json()["mission"] is None
    assert "session" in client.get("/api/missions?active=true").json()[0]["activity"]
    # Claude a fini son tour : la session reste ouverte et attend une demande.
    client.post("/api/work", json={"session_id": "humain-1", "event": "pause", "folder": folder})
    got = client.post("/api/runner/claim", json={"host": "pc"}, headers=RUNNER).json()["mission"]
    assert got["id"] == m["id"]
    client.post(f"/api/missions/{m['id']}/finish", json={"status": "terminee"}, headers=RUNNER)
    assert status(client)["code"] == "pret"
    client.post("/api/work", json={"session_id": "humain-1", "event": "attente", "folder": folder})
    assert status(client)["code"] == "attente"
    client.post("/api/work", json={"session_id": "humain-1", "event": "fin", "folder": folder})
    assert status(client)["code"] == "repos"


def test_annulation_et_echec(client):
    projet()
    m = client.post("/api/projects/archivizai/missions", json={"kind": "libre", "instructions": "Corrige le modèle Gemini", "profile": "code"}, headers=ADMIN).json()
    got = client.post("/api/runner/claim", json={"host": "pc"}, headers=RUNNER).json()["mission"]
    assert got["profile"] == "code" and "Corrige le modèle Gemini" in got["system"]
    assert client.post(f"/api/missions/{m['id']}/cancel", headers=ADMIN).json()["cancel_requested"] is True
    assert client.post("/api/runner/heartbeat", json={"host": "pc", "mission_id": m["id"]}, headers=RUNNER).json()["cancel"] is True
    client.post(f"/api/missions/{m['id']}/finish", json={"status": "annulee", "result": "Arrêtée à ta demande"}, headers=RUNNER)
    m2 = client.post("/api/projects/archivizai/missions", json={"kind": "audit"}, headers=ADMIN).json()
    client.post("/api/runner/claim", json={"host": "pc"}, headers=RUNNER)
    client.post(f"/api/missions/{m2['id']}/finish", json={"status": "echec", "result": "claude introuvable"}, headers=RUNNER)
    st = status(client)
    assert st["code"] == "echec" and "introuvable" in st["detail"]
    # Annuler une mission en file la clôt tout de suite.
    m3 = client.post("/api/projects/archivizai/missions", json={"kind": "audit"}, headers=ADMIN).json()
    assert client.post(f"/api/missions/{m3['id']}/cancel", headers=ADMIN).json()["status"] == "annulee"


def test_missions_desactivees_sans_jeton(client, monkeypatch):
    monkeypatch.setattr(settings, "runner_token", "")
    r = client.post("/api/runner/claim", json={"host": "pc"}, headers=RUNNER)
    assert r.status_code == 503


def test_slug_sans_perdre_les_accents():
    from app.services import slugify

    assert slugify("Suivi santé animale") == "suivi-sante-animale"


def test_decision_sans_reprise_est_signalee(client, monkeypatch):
    """Cas d'ArchivizAI le 12/12 : jalon validé, aucune mission ni session depuis."""
    projet()
    monkeypatch.setattr(settings, "auto_resume", False)
    jalon = tool("demander_validation", slug="archivizai", type_jalon="mise_en_prod", titre="Lot A", resume="r")
    client.post(f"/api/milestones/{jalon['id']}/decision", json={"status": "valide"}, headers=ADMIN)
    st = status(client)
    assert st["code"] == "relance" and "Reprendre" in st["detail"] and "exécutant" in st["detail"]
    client.post("/api/projects/archivizai/missions", json={"kind": "reprendre"}, headers=ADMIN)
    assert status(client)["code"] == "file"


def test_observations_de_l_humain_sur_une_feature(client):
    projet()
    f = tool("proposer_feature", slug="archivizai", titre="Retouche par masque", description="d")
    url = f"/api/features/{f['id']}/observations"
    assert client.post(url, json={"observations": "Seulement après le banc"}).status_code == 401
    r = client.post(url, json={"observations": "  Seulement après le banc de fidélité  "}, headers=ADMIN).json()
    assert r["observations"] == "Seulement après le banc de fidélité" and r["observations_at"]
    vue = tool("lire_projet", slug="archivizai")
    assert vue["features"][0]["observations"] == "Seulement après le banc de fidélité"
    assert any("Retouche par masque" in d["title"] and d["author"] == "humain" for d in vue["decisions"])
    # Même texte : rien de plus au journal ; texte vidé : observation retirée.
    client.post(url, json={"observations": "Seulement après le banc de fidélité"}, headers=ADMIN)
    assert len(tool("lire_projet", slug="archivizai")["decisions"]) == 1
    assert client.post(url, json={"observations": ""}, headers=ADMIN).json()["observations_at"] is None


def test_colonnes_ajoutees_a_une_base_existante():
    from sqlalchemy import inspect, text

    from app.db import init_db

    with engine.begin() as conn:
        conn.execute(text("DROP TABLE features"))
        conn.execute(text("CREATE TABLE features (id INTEGER PRIMARY KEY, project_id INTEGER, title VARCHAR(200), description TEXT, source VARCHAR(100), priority VARCHAR(16), status VARCHAR(16), created_at TIMESTAMP)"))
    init_db()
    assert {"observations", "observations_at"} <= {c["name"] for c in inspect(engine).get_columns("features")}


def test_demandes_a_l_humain(client):
    """Les actions et questions des agents s'affichent en tête du projet ; tout traité, Claude reprend."""
    projet()
    a = tool("demander_a_l_humain", slug="archivizai", type_demande="action", titre="Vérifier SECRET_KEY sur le serveur")
    q = tool("demander_a_l_humain", slug="archivizai", type_demande="question", titre="Faut-il commiter docs/ ?", detail="**Oui** ou non")
    assert "erreur" in tool("demander_a_l_humain", slug="archivizai", type_demande="ordre", titre="x")
    assert status(client)["code"] == "demande"
    assert client.get("/api/projects").json()[0]["open_requests"] == 2
    assert [d["project_slug"] for d in client.get("/api/requests?status=ouverte").json()] == ["archivizai"] * 2
    # Réservé à l'humain ; une question demande une réponse écrite.
    assert client.post(f"/api/requests/{a['id']}/close", json={"status": "faite"}).status_code == 401
    r = client.post(f"/api/requests/{q['id']}/close", json={"status": "repondue"}, headers=ADMIN)
    assert r.status_code == 422
    client.post(f"/api/requests/{a['id']}/close", json={"status": "faite"}, headers=ADMIN)
    assert client.get("/api/missions?active=true").json() == []  # il en reste une : pas encore de relance
    client.post(f"/api/requests/{q['id']}/close", json={"status": "repondue", "answer": "Oui, commite docs/"}, headers=ADMIN)
    assert client.post(f"/api/requests/{q['id']}/close", json={"status": "faite"}, headers=ADMIN).status_code == 422
    mission = client.get("/api/missions?active=true").json()[0]
    assert mission["kind"] == "reprendre" and mission["created_by"] == "auto"
    assert "Oui, commite docs/" in mission["instructions"] and "SECRET_KEY" in mission["instructions"]
    vue = tool("lire_projet", slug="archivizai")
    assert {d["status"] for d in vue["demandes"]} == {"faite", "repondue"}
    assert any(d["title"].startswith("Réponse : Faut-il") for d in vue["decisions"])


def test_profil_par_defaut_selon_le_type(client):
    """Reprendre et libre font avancer le projet (profil code) ; les études restent en docs."""
    projet()
    m = client.post("/api/projects/archivizai/missions", json={"kind": "reprendre"}, headers=ADMIN).json()
    assert m["profile"] == "code"
    client.post(f"/api/missions/{m['id']}/cancel", headers=ADMIN)
    m = client.post("/api/projects/archivizai/missions", json={"kind": "audit"}, headers=ADMIN).json()
    assert m["profile"] == "docs"


def test_chat_par_l_abonnement_via_l_executant(client, monkeypatch):
    """Sans clé API, l'exécutant fait répondre Claude Code ; la balise de proposition n'est jamais affichée."""
    import threading

    from app import chat

    monkeypatch.setattr(settings, "anthropic_api_key", "")
    fil = client.get("/api/chat", headers=ADMIN).json()
    assert fil["configured"] is True and fil["mode"] == "abonnement"

    # Exécutant arrêté : refus clair, rien d'enregistré.
    r = client.post("/api/chat", json={"message": "Une idée"}, headers=ADMIN)
    assert r.status_code == 422 and "exécutant" in r.json()["detail"]

    client.post("/api/runner/heartbeat", json={"host": "pc-fixe"}, headers=RUNNER)
    out = {}
    envoi = threading.Thread(target=lambda: out.update(r=client.post("/api/chat", json={"message": "Une appli de recettes"}, headers=ADMIN)))
    envoi.start()
    job = None
    for _ in range(20):
        job = client.post("/api/runner/chat/claim", json={}, headers=RUNNER).json()["chat"] if job is None else job
        if job:
            break
    assert job and "proposer_projet n'existe pas" in job["system"]
    assert any("Une appli de recettes" in b.get("text", "") for b in job["content"])

    final = 'Bonne idée.\n\n<proposition>{"nom": "Recettes", "description": "Des recettes", "resume": "Cadrage"}</proposition>'
    for morceau in ("Bonne idée.\n\n<prop", 'osition>{"nom": "Recettes", "description": "Des recettes", "resume": "Cadrage"}</proposition>'):
        client.post(f"/api/runner/chat/{job['id']}/text", json={"text": morceau}, headers=RUNNER)
    client.post(f"/api/runner/chat/{job['id']}/finish", json={"text": final}, headers=RUNNER)
    envoi.join(10)

    events = [json.loads(line) for line in out["r"].text.splitlines()]
    affiche = "".join(e["text"] for e in events if e["type"] == "text")
    assert "<prop" not in affiche and affiche.startswith("Bonne idée.")
    done = events[-1]["message"]
    assert done["content"] == "Bonne idée." and done["proposal"]["nom"] == "Recettes"
    assert client.post("/api/runner/chat/inconnu/finish", json={}, headers=RUNNER).status_code == 404
    assert client.post("/api/runner/chat/claim", json={}).status_code == 401
    assert chat.split_proposal("Texte <proposition>pas du json</proposition>") == ("Texte", None)
