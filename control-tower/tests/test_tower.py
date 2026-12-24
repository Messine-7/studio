"""Tests de bout en bout : API, règles des jalons et outils MCP, sur une base SQLite en mémoire."""

import json
import os
from types import SimpleNamespace

os.environ["TOWER_DATABASE_URL"] = "sqlite://"
os.environ["TOWER_ADMIN_TOKEN"] = "secret-test"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import chat, mcp_server  # noqa: E402
from app.db import Base, engine  # noqa: E402
from app.main import app, safe_file  # noqa: E402

ADMIN = {"X-Tower-Token": "secret-test"}


@pytest.fixture(autouse=True)
def fresh_db():
    from app import models  # noqa: F401

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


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


def test_parcours_perso_sans_strategie_ni_croissance(client):
    perso = tool("creer_projet", nom="RAG local", parcours="perso")
    assert perso["track"] == "perso"
    assert tool("creer_projet", nom="Vitrine")["track"] == "entreprise"
    assert "erreur" in tool("creer_projet", nom="X", parcours="associatif")

    # Un projet perso n'a ni stratégie ni croissance ; il peut toujours être abandonné.
    assert "erreur" in tool("changer_phase", slug="rag-local", phase="strategie")
    assert "erreur" in tool("changer_phase", slug="rag-local", phase="croissance")
    assert tool("changer_phase", slug="rag-local", phase="usine")["phase"] == "usine"
    assert tool("changer_phase", slug="vitrine", phase="strategie")["phase"] == "strategie"

    # Le parcours se change depuis l'interface, pas sans jeton, et pas vers une phase qu'il n'a pas.
    assert client.post("/api/projects/rag-local/track", json={"track": "entreprise"}).status_code == 401
    r = client.post("/api/projects/rag-local/track", json={"track": "entreprise"}, headers=ADMIN)
    assert r.status_code == 200 and r.json()["track"] == "entreprise"
    r = client.post("/api/projects/vitrine/track", json={"track": "perso"}, headers=ADMIN)
    assert r.status_code == 422
    assert tool("changer_parcours", slug="rag-local", parcours="perso")["track"] == "perso"
    assert {p["slug"]: p["track"] for p in client.get("/api/projects").json()} == {"rag-local": "perso", "vitrine": "entreprise"}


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
    # Un sous-agent interne de Claude Code, sans nom, ne pollue pas le journal.
    client.post("/api/agent-runs", json={"agent_type": "inconnu", "summary": "<analysis>résumé</analysis>"})
    assert [r["agent_type"] for r in client.get("/api/agent-runs").json()] == ["louk-studio:analyste-finance"]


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


# --- Chat -------------------------------------------------------------------

class FakeClaude:
    """Remplace le client Anthropic : renvoie un texte et, au besoin, une proposition de projet."""

    def __init__(self, text="Bonjour", tool_input=None, stop_reason=None, error=None):
        blocks = [SimpleNamespace(type="text", text=text)]
        if tool_input:
            blocks.append(SimpleNamespace(type="tool_use", input=tool_input))
        self.final = SimpleNamespace(content=blocks, stop_reason=stop_reason or ("tool_use" if tool_input else "end_turn"))
        self.text, self.error, self.calls = text, error, []
        self.beta = SimpleNamespace(messages=self)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    def stream(self, **kwargs):
        self.calls.append(kwargs)
        return self

    @property
    async def text_stream(self):
        if self.error:
            raise self.error
        yield self.text

    async def get_final_message(self):
        return self.final


@pytest.fixture
def claude(monkeypatch):
    def install(**kwargs):
        fake = FakeClaude(**kwargs)
        monkeypatch.setattr(chat, "make_client", lambda: fake)
        return fake

    monkeypatch.setattr(chat.settings, "anthropic_api_key", "cle-test")
    return install


def send(client, message, project=""):
    r = client.post("/api/chat", json={"project": project, "message": message}, headers=ADMIN)
    assert r.status_code == 200, r.text
    return [json.loads(line) for line in r.text.splitlines()]


def thread(client, project=""):
    return client.get(f"/api/chat?project={project}", headers=ADMIN).json()


def test_chat_exige_le_jeton_et_la_cle(client, monkeypatch):
    monkeypatch.setattr(chat.settings, "anthropic_api_key", "")
    monkeypatch.setattr(chat.settings, "runner_token", "")  # ni clé API ni exécutant
    assert client.get("/api/chat").status_code == 401
    assert client.post("/api/chat", json={"message": "x"}).status_code == 401
    assert client.delete("/api/chat").status_code == 401
    assert client.post("/api/chat/project", json={"name": "x"}).status_code == 401
    assert thread(client)["configured"] is False
    assert client.post("/api/chat", json={"message": "x"}, headers=ADMIN).status_code == 422
    assert thread(client)["messages"] == []


def test_chat_d_un_projet(client, claude):
    tool("creer_projet", nom="ArchivizAI")
    tool("signaler_bug", slug="archivizai", titre="Connexion e-mail refusée")
    fake = claude(text="Il y a un bug.")
    events = send(client, "Où en est-on ?", "archivizai")
    assert [e["type"] for e in events] == ["text", "done"]
    call = fake.calls[0]
    assert "Connexion e-mail refusée" in call["system"] and call["tools"] == []

    send(client, "Et ensuite ?", "archivizai")
    assert [x["role"] for x in fake.calls[1]["messages"]] == ["user", "assistant", "user"]
    lu = thread(client, "archivizai")
    assert len(lu["messages"]) == 4 and lu["busy"] is False
    assert thread(client)["messages"] == []  # les fils ne se mélangent pas

    assert client.delete("/api/chat?project=archivizai", headers=ADMIN).status_code == 200
    assert thread(client, "archivizai")["messages"] == []
    assert client.get("/api/chat?project=inconnu", headers=ADMIN).status_code == 404


def test_chat_nouveau_projet(client, claude):
    idea = {"nom": "Ma Raclette", "description": "Calcule les parts", "resume": "Cible : familles"}
    fake = claude(text="Je propose :", tool_input=idea)
    events = send(client, "Une appli de raclette")
    assert events[-1]["message"]["proposal"] == idea
    assert client.get("/api/projects").json() == []  # Claude propose, il ne crée pas

    send(client, "Change le nom")
    assert "Cible : familles" in fake.calls[1]["messages"][-1]["content"]

    body = {"name": "Raclette", "description": idea["description"], "summary": idea["resume"]}
    r = client.post("/api/chat/project", json=body, headers=ADMIN)
    assert r.status_code == 201 and r.json()["slug"] == "raclette"
    overview = client.get("/api/projects/raclette").json()
    assert overview["project"]["phase"] == "idee"
    assert overview["decisions"][0]["rationale"] == "Cible : familles"
    # La conversation suit le projet, et le fil « nouveau projet » repart à vide.
    assert len(thread(client, "raclette")["messages"]) == 4
    assert thread(client)["messages"] == []
    assert client.post("/api/chat/project", json=body, headers=ADMIN).status_code == 422


def test_demande_dans_le_chat_lance_une_mission(client, claude, monkeypatch):
    """L'humain demande une modification : elle part en mission, sans rien copier dans Claude Code."""
    monkeypatch.setattr(chat.settings, "runner_token", "runner-test")
    runner = {"X-Runner-Token": "runner-test"}
    tool("creer_projet", nom="ArchivizAI", chemin_local=r"D:\\DATA\\archi")
    claude(text="Je passe le bouton en bleu.\n<mission>Mettre le bouton d'accueil en bleu.</mission>")
    body = {"project": "archivizai", "message": "Passe ce bouton en bleu", "images": [{"media_type": "image/png", "data": PNG}]}
    r = client.post("/api/chat", json=body, headers=ADMIN)
    events = [json.loads(line) for line in r.text.splitlines()]
    affiche = "".join(e["text"] for e in events if e["type"] == "text")
    assert affiche.strip() == "Je passe le bouton en bleu."
    reponse = events[-1]["message"]
    assert reponse["content"] == "Je passe le bouton en bleu." and reponse["mission"]["status"] == "en_file"

    # L'exécutant reçoit la consigne, les mots de l'humain et l'image.
    prise = client.post("/api/runner/claim", json={"host": "pc"}, headers=runner).json()["mission"]
    assert prise["id"] == reponse["mission"]["id"] and prise["profile"] == "code"
    assert "Mettre le bouton d'accueil en bleu." in prise["system"] and "Passe ce bouton en bleu" in prise["system"]
    piece = int(prise["system"].rsplit(" : ", 1)[1])
    assert client.get(f"/api/pieces-jointes/{piece}").headers["content-type"] == "image/png"

    # Une deuxième demande attend derrière la première, sans reprendre l'image déjà transmise.
    claude(text="Je m'occupe aussi du titre.<mission>Agrandir le titre.</mission>")
    suite = send(client, "Et agrandis le titre", "archivizai")[-1]["message"]
    assert suite["mission"]["status"] == "en_file"
    consigne = client.get("/api/missions?limit=1").json()[0]["instructions"]
    assert "Agrandir le titre." in consigne and "lire_piece_jointe" not in consigne

    # Le compte rendu revient dans le fil, et Claude le connaît au message suivant.
    client.post(f"/api/missions/{prise['id']}/finish", json={"status": "terminee", "result": "Bouton bleu poussé."}, headers=runner)
    assert thread(client, "archivizai")["messages"][1]["mission"]["result"] == "Bouton bleu poussé."
    fake = claude(text="C'est fait.")
    assert send(client, "Alors ?", "archivizai")[-1]["message"]["mission"] is None
    assert "Bouton bleu poussé." in fake.calls[0]["messages"][2]["content"]


def test_image_vide_deja_enregistree_ne_bloque_pas_la_mission(client, claude, monkeypatch):
    """Le fil peut contenir des images vides envoyées par l'ancienne interface."""
    from app import models
    from app.db import SessionLocal

    monkeypatch.setattr(chat.settings, "runner_token", "runner-test")
    projet = tool("creer_projet", nom="ArchivizAI", chemin_local=r"D:\DATA\archi")
    assert projet
    with SessionLocal() as db:
        vide = [{"media_type": "image/jpeg", "data": ""}]
        db.add(models.ChatMessage(project_id=1, role="user", content="Ça dépasse", images=vide))
        db.commit()
    fake = claude(text="Je corrige.<mission>Corriger le haut.</mission>")
    assert send(client, "Vas-y", "archivizai")[-1]["message"]["mission"]["status"] == "en_file"
    assert fake.calls[0]["messages"][0]["content"].endswith("Ça dépasse")  # du texte, sans bloc image vide


def test_chat_dit_quand_la_mission_ne_part_pas(client, claude, monkeypatch):
    monkeypatch.setattr(chat.settings, "runner_token", "runner-test")
    tool("creer_projet", nom="Sans dossier")
    claude(text="Je corrige.<mission>Corriger.</mission>")
    reponse = send(client, "Corrige", "sans-dossier")[-1]["message"]
    assert reponse["mission"] is None and "n'a pas pu être lancé" in reponse["content"]
    # Réponse coupée au milieu de la consigne : rien ne part.
    claude(text="Je corrige.<mission>Corriger la moi")
    assert "incomplète" in send(client, "Corrige", "sans-dossier")[-1]["message"]["content"]
    assert client.get("/api/missions").json() == []


@pytest.mark.parametrize("panne", [{"error": RuntimeError("coupure")}, {"stop_reason": "refusal"}])
def test_chat_echec_ne_laisse_pas_de_message(client, claude, panne):
    claude(**panne)
    assert send(client, "Bonjour")[-1]["type"] == "error"
    lu = thread(client)
    assert lu["messages"] == [] and lu["busy"] is False


# --- Claude travaille-t-il ? --------------------------------------------------

def work(client, event, session="s1", folder=r"d:\data\Archi\backend"):
    r = client.post("/api/work", json={"session_id": session, "event": event, "folder": folder})
    assert r.status_code == 204, r.text
    found = client.get("/api/projects").json()[0]["work"]
    return found and found["state"]


def test_etat_du_travail_de_claude(client, monkeypatch):
    tool("creer_projet", nom="Archi", chemin_local=r"D:\DATA\Archi")
    assert client.get("/api/projects").json()[0]["work"] is None
    assert work(client, "fin") is None  # fin d'une session inconnue : rien à noter
    assert work(client, "debut") == "actif"
    assert work(client, "attente") == "attente"
    assert work(client, "activite") == "actif"
    assert work(client, "fin") == "fini"
    assert client.get("/api/work").json() == []
    assert work(client, "activite") == "fini"  # signal en retard, ignoré
    assert work(client, "debut", session="s2") == "actif"  # une autre session prend le dessus

    # Sans nouvelle depuis longtemps, la session est tenue pour arrêtée.
    from app import models, services

    later = models.now() + services.WORK_TIMEOUT["actif"] * 2
    monkeypatch.setattr(services.m, "now", lambda: later)
    assert client.get("/api/projects").json()[0]["work"]["state"] == "fini"


def test_session_rattachee_au_bon_projet(client):
    from app import services
    from app.db import SessionLocal

    tool("creer_projet", nom="Parent", chemin_local="D:/DATA")
    tool("creer_projet", nom="Archi", chemin_local="D:\\DATA\\Archi\\")
    tool("creer_projet", nom="Sans dossier")
    with SessionLocal() as db:
        slug = lambda f: getattr(services.project_of_folder(db, f), "slug", None)  # noqa: E731
        assert slug("/mnt/d/data/archi/x") == "archi"
        assert slug("D:\\DATA\\Archi2") == "parent"
        assert slug("C:\\ailleurs") is None and slug("") is None


def test_dossier_d_un_projet_cree_sans_chemin(client):
    tool("creer_projet", nom="Archi", chemin_local="D:/DATA/Archi")
    tool("creer_projet", nom="Raclette")
    assert tool("definir_dossier", slug="raclette", chemin_local="D:/DATA/Raclette")["local_path"] == "D:/DATA/Raclette"
    assert "erreur" in tool("definir_dossier", slug="inconnu", chemin_local="x")


def test_signal_de_travail_invalide_refuse(client):
    assert client.post("/api/work", json={"session_id": "s", "event": "x"}).status_code == 422


def test_chat_avec_image(client, claude):
    tool("creer_projet", nom="ArchivizAI")
    fake = claude(text="Je vois une maquette.")
    png = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg=="
    body = {"project": "archivizai", "message": "", "images": [{"media_type": "image/png", "data": png}]}
    r = client.post("/api/chat", json=body, headers=ADMIN)
    assert r.status_code == 200, r.text
    contenu = fake.calls[0]["messages"][0]["content"]
    assert contenu[0]["type"] == "image" and contenu[0]["source"]["data"] == png
    assert thread(client, "archivizai")["messages"][0]["images"][0]["media_type"] == "image/png"

    # Format refusé, base64 invalide, message vide : rien n'est enregistré.
    for images in ([{"media_type": "image/heic", "data": png}], [{"media_type": "image/png", "data": "pas-du-base64"}], [{"media_type": "image/jpeg", "data": ""}], []):
        body = {"project": "archivizai", "message": "", "images": images}
        assert client.post("/api/chat", json=body, headers=ADMIN).status_code == 422
    assert len(thread(client, "archivizai")["messages"]) == 2


PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg=="


def test_chat_avec_video(client, claude, monkeypatch):
    """Une vidéo arrive en images extraites par l'interface : Claude sait d'où elles viennent, la mission aussi."""
    monkeypatch.setattr(chat.settings, "runner_token", "runner-test")
    tool("creer_projet", nom="ArchivizAI", chemin_local=r"D:\\DATA\\archi")
    frames = [{"media_type": "image/png", "data": PNG, "video": "bug menu.mov", "t": t, "duree": 9.4} for t in (1.6, 4.7, 7.8)]
    fake = claude(text="Je corrige le menu.<mission>Corriger le menu qui saute.</mission>")
    body = {"project": "archivizai", "message": "Le menu saute", "images": [{"media_type": "image/png", "data": PNG}, *frames]}
    r = client.post("/api/chat", json=body, headers=ADMIN)
    assert r.status_code == 200, r.text
    contenu = fake.calls[0]["messages"][0]["content"]
    assert [b["type"] for b in contenu] == ["image", "text", "image", "image", "image", "text"]
    assert "bug menu.mov" in contenu[1]["text"] and "2 s, 5 s, 8 s" in contenu[1]["text"]
    gardees = thread(client, "archivizai")["messages"][0]["images"]
    assert gardees[1]["video"] == "bug menu.mov" and gardees[1]["t"] == 1.6

    consigne = client.get("/api/missions?limit=1").json()[0]["instructions"]
    assert "extraites d'une vidéo" in consigne
    ids = [int(x) for x in consigne.split("avant de commencer : ")[1].split("\n")[0].split(", ")]
    assert len(ids) == 4
    nom = client.get(f"/api/pieces-jointes/{ids[1]}").headers["content-disposition"]
    assert "video-bug-menu-a-1.6s.jpg" in nom

    # Trop d'images pour une vidéo, ou trop de vidéos : refusé.
    trop = [{**frames[0], "t": i} for i in range(9)]
    trois = [{**frames[0], "video": f"v{i}.mp4"} for i in range(3)]
    for images in (trop, trois):
        assert client.post("/api/chat", json={"project": "archivizai", "message": "", "images": images}, headers=ADMIN).status_code == 422


def b64(text: str) -> str:
    import base64

    return base64.b64encode(text.encode()).decode()


def test_pieces_jointes_aux_commentaires(client):
    from mcp_types import ImageContent, TextContent

    tool("creer_projet", nom="ArchivizAI")
    jalon = tool("demander_validation", slug="archivizai", type_jalon="stack", titre="Stack", resume="Django")
    url = f"/api/milestones/{jalon['id']}/decision"

    # Format refusé ou base64 abîmé : rien n'est décidé.
    for piece in ({"nom": "a.svg", "media_type": "image/svg+xml", "data": b64("<svg/>")}, {"nom": "a.png", "media_type": "image/png", "data": "!!"}):
        r = client.post(url, json={"status": "valide", "pieces_jointes": [piece]}, headers=ADMIN)
        assert r.status_code == 422, r.text
    assert tool("lire_validation", id_jalon=jalon["id"])["status"] == "en_attente"

    pieces = [
        {"nom": "maquette.png", "media_type": "image/png", "data": PNG},
        {"nom": "notes.md", "media_type": "text/markdown", "data": b64("# Garder Postgres")},
    ]
    r = client.post(url, json={"status": "refuse", "comment": "Voir la maquette", "pieces_jointes": pieces}, headers=ADMIN)
    assert r.status_code == 200, r.text
    lues = tool("lire_validation", id_jalon=jalon["id"])["pieces_jointes"]
    assert [p["nom"] for p in lues] == ["maquette.png", "notes.md"] and "data" not in lues[0]

    # L'interface ouvre le fichier ; les agents le lisent avec l'outil MCP.
    f = client.get(f"/api/pieces-jointes/{lues[0]['id']}")
    assert f.status_code == 200 and f.headers["content-type"] == "image/png" and f.content[:4] == b"\x89PNG"
    image = mcp_server.lire_piece_jointe(id_piece=lues[0]["id"])
    assert image[0].startswith("Pièce jointe") and image[1].to_image_content().mime_type == "image/png"
    assert "# Garder Postgres" in mcp_server.lire_piece_jointe(id_piece=lues[1]["id"])[0]
    assert "erreur" in mcp_server.lire_piece_jointe(id_piece=999)[0]

    # Une décision envoyée garde ses pièces.
    assert client.delete(f"/api/pieces-jointes/{lues[0]['id']}", headers=ADMIN).status_code == 422

    # Question : une pièce jointe seule suffit comme réponse.
    q = tool("demander_a_l_humain", slug="archivizai", type_demande="question", titre="Quel logo ?")
    r = client.post(f"/api/requests/{q['id']}/close", json={"status": "repondue", "pieces_jointes": [pieces[0]]}, headers=ADMIN)
    assert r.status_code == 200, r.text
    assert tool("lire_projet", slug="archivizai")["demandes"][0]["pieces_jointes"][0]["nom"] == "maquette.png"

    # Observation : pièces ajoutées sans texte, puis retirées.
    feat = tool("proposer_feature", slug="archivizai", titre="Export PDF")
    furl = f"/api/features/{feat['id']}/observations"
    r = client.post(furl, json={"observations": "", "pieces_jointes": [pieces[1]]}, headers=ADMIN).json()
    assert r["pieces_jointes"][0]["nom"] == "notes.md" and r["observations_at"]
    pid = r["pieces_jointes"][0]["id"]
    assert client.delete(f"/api/pieces-jointes/{pid}").status_code == 401
    assert client.delete(f"/api/pieces-jointes/{pid}", headers=ADMIN).status_code == 204
    assert client.get(f"/api/pieces-jointes/{pid}").status_code == 404
    assert client.get("/api/projects/archivizai").json()["features"][0]["pieces_jointes"] == []


def test_video_jointe_a_un_commentaire(client):
    """Une vidéo arrive en images extraites : elle compte pour un fichier et les agents savent d'où elles viennent."""
    tool("creer_projet", nom="ArchivizAI")
    jalon = tool("demander_validation", slug="archivizai", type_jalon="stack", titre="Stack", resume="Django")
    url = f"/api/milestones/{jalon['id']}/decision"
    image = lambda video, t: {"nom": f"video-demo-a-{t}s.jpg", "media_type": "image/png", "data": PNG, "video": video}

    # 9 images pour une vidéo, ou 6 fichiers en tout (une vidéo compte pour un) : refusé.
    trop = [image("demo.mov", t) for t in range(9)]
    six = [image(f"v{i}.mov", 1) for i in range(2)] + [{"nom": f"{i}.png", "media_type": "image/png", "data": PNG} for i in range(4)]
    for pieces in (trop, six):
        assert client.post(url, json={"status": "valide", "pieces_jointes": pieces}, headers=ADMIN).status_code == 422

    # 4 photos et une vidéo de 8 images : accepté.
    pieces = [{"nom": f"{i}.png", "media_type": "image/png", "data": PNG} for i in range(4)] + [image("demo.mov", t) for t in range(8)]
    r = client.post(url, json={"status": "valide", "pieces_jointes": pieces}, headers=ADMIN)
    assert r.status_code == 200, r.text
    lues = tool("lire_validation", id_jalon=jalon["id"])["pieces_jointes"]
    assert len(lues) == 12 and "video" not in lues[0] and lues[4]["video"] == "demo.mov"
    lue = mcp_server.lire_piece_jointe(id_piece=lues[4]["id"])
    assert "vidéo « demo.mov »" in lue[0] and lue[1].to_image_content().mime_type == "image/png"


def test_piece_jointe_pdf_lue_en_texte():
    import base64
    import io

    from pypdf import PdfWriter

    from app import services as s
    from app.db import SessionLocal

    tool("creer_projet", nom="ArchivizAI")
    q = tool("demander_a_l_humain", slug="archivizai", type_demande="question", titre="Devis ?")
    writer, buf = PdfWriter(), io.BytesIO()
    writer.add_blank_page(width=200, height=200)  # page sans texte, comme un PDF scanné
    writer.write(buf)
    piece = {"nom": "devis.pdf", "media_type": "application/pdf", "data": base64.b64encode(buf.getvalue()).decode()}
    with SessionLocal() as db:
        s.close_request(db, q["id"], "repondue", "Voir le devis", [piece])
    pid = tool("lire_projet", slug="archivizai")["demandes"][0]["pieces_jointes"][0]["id"]
    texte = mcp_server.lire_piece_jointe(id_piece=pid)[0]
    assert "devis.pdf" in texte and "aucun texte extractible" in texte
