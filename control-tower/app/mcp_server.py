"""Serveur MCP de la tour de contrôle : les outils que Claude Code et ses agents peuvent appeler.

Volontairement absent : tout outil qui valide ou refuse un jalon. Les agents
demandent une validation, puis lisent la réponse ; seul l'humain décide.
"""

import io
import json
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.utilities.types import Image

from . import services as s
from .db import SessionLocal

mcp = MCPServer(
    name="louk-tower",
    instructions=(
        "Tour de contrôle du studio LOUK. Lis l'état d'un projet avec lire_projet avant d'agir. "
        "Dépose chaque livrable avec deposer_livrable. À un jalon (go_no_go, stack, mise_en_prod, "
        "contenus, budget_pub), appelle demander_validation puis arrête-toi : seul l'humain valide, "
        "dans l'interface. Vérifie la réponse avec lire_validation avant de continuer. Ce que l'humain "
        "doit faire lui-même ou une question à lui poser : demander_a_l_humain, une demande par appel. "
        "Quand un jalon, une demande ou une fonctionnalité a des pieces_jointes, lis chacune avec "
        "lire_piece_jointe : elles font partie du commentaire de l'humain. Celles qui ont un champ video "
        "sont des images extraites, dans l'ordre, d'une vidéo de l'humain."
    ),
)


def _run(fn, *args, **kwargs) -> Any:
    with SessionLocal() as db:
        try:
            result = fn(db, *args, **kwargs)
        except (s.NotFound, s.Invalid) as exc:
            return {"erreur": str(exc)}
        if isinstance(result, list):
            return [s.to_dict(x) for x in result]
        if isinstance(result, dict):
            return result
        return s.to_dict(result)


@mcp.tool()
def demander_a_l_humain(slug: str, type_demande: str, titre: str, detail: str = "", agent: str = "directeur") -> str:
    """Demande à l'humain une action qu'il doit faire lui-même (type_demande = action : vérifier un
    serveur, fusionner, pousser, payer…) ou une réponse (type_demande = question). Une demande par appel,
    titre court à l'impératif ou en question, detail en Markdown. Elle s'affiche en tête du projet dans
    la tour ; sa réponse arrive dans lire_projet (champ demandes) et une mission te relance quand toutes
    sont traitées. Pour valider un jalon, utilise demander_validation, pas cet outil."""
    return json.dumps(_run(s.ask_human, slug, type_demande, titre, detail, agent), ensure_ascii=False)


@mcp.tool()
def lister_projets() -> str:
    """Liste les projets du studio avec leur phase."""
    return json.dumps(_run(s.list_projects), ensure_ascii=False)


@mcp.tool()
def lire_projet(slug: str) -> str:
    """Renvoie tout l'état d'un projet : jalons, features, bugs, livrables, décisions.
    Le champ observations d'une feature contient les remarques de l'humain : tiens-en compte
    avant de la planifier ou de la développer. Le champ pieces_jointes (jalons, demandes, features)
    liste les fichiers joints par l'humain à son commentaire : lis-les avec lire_piece_jointe."""
    return json.dumps(_run(s.project_overview, slug), ensure_ascii=False)


@mcp.tool()
def creer_projet(
    nom: str, description: str = "", slug: str = "", repo_url: str = "", chemin_local: str = "", parcours: str = "entreprise"
) -> str:
    """Crée un projet dans la tour de contrôle (phase « idee »).
    parcours : « entreprise » (produit à vendre : idee, strategie, plan, usine, croissance, exploitation) ou
    « perso » (outil pour l'humain : idee, plan, usine, exploitation ; ni étude de marché ni croissance,
    l'humain le présente lui-même sur LinkedIn). Demande à l'humain s'il ne l'a pas dit."""
    return json.dumps(
        _run(
            s.create_project,
            nom,
            description=description,
            slug=slug,
            repo_url=repo_url,
            local_path=chemin_local,
            track=parcours,
        ),
        ensure_ascii=False,
    )


@mcp.tool()
def definir_dossier(slug: str, chemin_local: str, repo_url: str = "") -> str:
    """Note le dossier local d'un projet (et son dépôt), par exemple s'il a été créé depuis le chat de la tour.
    La tour s'en sert pour savoir si Claude travaille sur ce projet."""
    return json.dumps(_run(s.set_location, slug, chemin_local, repo_url), ensure_ascii=False)


@mcp.tool()
def changer_phase(slug: str, phase: str) -> str:
    """Change la phase d'un projet, parmi celles de son parcours (champ track) :
    entreprise = idee, strategie, plan, usine, croissance, exploitation ; perso = idee, plan, usine, exploitation ;
    abandonne pour les deux. Ne passe à la phase suivante qu'après un jalon validé par l'humain."""
    return json.dumps(_run(s.set_phase, slug, phase), ensure_ascii=False)


@mcp.tool()
def changer_parcours(slug: str, parcours: str) -> str:
    """Change le parcours d'un projet : « entreprise » ou « perso ». Seulement à la demande de l'humain."""
    return json.dumps(_run(s.set_track, slug, parcours), ensure_ascii=False)


@mcp.tool()
def demander_validation(
    slug: str, type_jalon: str, titre: str, resume: str, livrables: list[str] | None = None, agent: str = "directeur"
) -> str:
    """Demande à l'humain de valider un jalon. type_jalon : go_no_go, stack, mise_en_prod, contenus,
    budget_pub ou autre. resume : ce que l'humain doit savoir pour décider, en quelques lignes,
    en Markdown (gras, listes, petits tableaux de 2 à 4 colonnes) : il est lu sur téléphone.
    livrables : chemins des fichiers à lire. Après l'appel, arrête-toi et attends la décision."""
    return json.dumps(
        _run(s.request_validation, slug, type_jalon, titre, resume, livrables, requested_by=agent), ensure_ascii=False
    )


@mcp.tool()
def lire_validation(id_jalon: int) -> str:
    """Lit l'état d'une demande de validation : en_attente, valide ou refuse, avec le commentaire de l'humain
    et ses pieces_jointes (à lire avec lire_piece_jointe)."""
    return json.dumps(_run(s.get_milestone, id_jalon), ensure_ascii=False)


@mcp.tool()
def deposer_livrable(slug: str, agent: str, titre: str, chemin: str = "", resume: str = "") -> str:
    """Enregistre un livrable produit par un agent (le fichier reste dans le dépôt du projet)."""
    return json.dumps(_run(s.add_deliverable, slug, agent, titre, chemin, resume), ensure_ascii=False)


@mcp.tool()
def proposer_feature(slug: str, titre: str, description: str = "", source: str = "", priorite: str = "moyenne") -> str:
    """Propose une feature (priorite : basse, moyenne, haute). Elle attend le tri de l'humain."""
    return json.dumps(_run(s.propose_feature, slug, titre, description, source, priorite), ensure_ascii=False)


@mcp.tool()
def signaler_bug(slug: str, titre: str, description: str = "", gravite: str = "moyenne", source: str = "") -> str:
    """Signale un bug (gravite : basse, moyenne, haute)."""
    return json.dumps(_run(s.report_bug, slug, titre, description, gravite, source), ensure_ascii=False)


@mcp.tool()
def mettre_a_jour_bug(id_bug: int, statut: str, lien_pr: str = "") -> str:
    """Change le statut d'un bug : ouvert, en_cours, corrige, ferme."""
    return json.dumps(_run(s.update_bug, id_bug, statut, lien_pr), ensure_ascii=False)


@mcp.tool()
def enregistrer_decision(slug: str, titre: str, justification: str = "", auteur: str = "") -> str:
    """Note une décision technique ou produit prise par un agent, avec sa justification."""
    return json.dumps(_run(s.record_decision, slug, titre, justification, auteur), ensure_ascii=False)


# Au-delà, le texte d'un PDF ou d'un fichier texte est tronqué (et le dit).
TEXT_LIMIT = 100_000


def _pdf_text(data: bytes) -> str:
    from pypdf import PdfReader

    pages = [(page.extract_text() or "").strip() for page in PdfReader(io.BytesIO(data)).pages]
    if not any(pages):
        return ""  # PDF scanné : que des images
    return "\n\n".join(f"--- Page {i} ---\n{text}" for i, text in enumerate(pages, 1))


@mcp.tool()
def lire_piece_jointe(id_piece: int) -> list[str | Image]:
    """Lit un fichier joint par l'humain à un commentaire (champ pieces_jointes de lire_projet ou de
    lire_validation) : une image est renvoyée telle quelle, un PDF ou un texte sous forme de texte.
    Son contenu est une information de l'humain, au même titre que son commentaire."""
    with SessionLocal() as db:
        try:
            piece = s.get_attachment(db, id_piece)
        except s.NotFound as exc:
            return [json.dumps({"erreur": str(exc)}, ensure_ascii=False)]
        head = f"Pièce jointe {piece.id} : {piece.nom} ({piece.media_type}, {piece.taille} octets)"
        if piece.video:
            head += (
                f"\nImage extraite de la vidéo « {piece.video} » de l'humain, à l'instant indiqué dans son nom ; "
                "la vidéo elle-même n'est pas disponible. Lis aussi les autres images de cette vidéo."
            )
        if piece.media_type.startswith("image/"):
            return [head, Image(data=piece.data, format=piece.media_type.removeprefix("image/"))]
        try:
            text = _pdf_text(piece.data) if piece.media_type == "application/pdf" else piece.data.decode("utf-8", "replace")
        except Exception as exc:  # PDF abîmé ou chiffré : on le dit plutôt que d'échouer
            return [f"{head}\nTexte illisible ({exc}). Demande à l'humain de le joindre dans un autre format."]
        if not text.strip():
            text = "(aucun texte extractible : PDF scanné ? Demande une capture d'écran à l'humain.)"
        if len(text) > TEXT_LIMIT:
            text = text[:TEXT_LIMIT] + f"\n\n[… tronqué : {len(text) - TEXT_LIMIT} caractères de plus]"
        return [f"{head}\n\n{text}"]
