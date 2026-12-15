"""Exécutant du studio LOUK : prend les missions de la tour de contrôle et les lance avec Claude Code.
Il fait aussi répondre Claude au chat de la tour, avec le même abonnement (fil à part, en parallèle).

Tourne sur le PC fixe, côté Windows, là où Claude Code est installé et connecté à ton abonnement.
Aucune dépendance : Python 3.10+ suffit.

    python runner.py            # tourne en continu
    python runner.py --once     # une seule mission puis s'arrête (pour tester)
    python runner.py --check    # vérifie la configuration et la connexion à la tour
"""

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = HERE / "config.json"
LOG = HERE / "runner.log"

# Ce que Claude peut faire sans demander, selon le profil de la mission.
# Tout le reste est refusé (personne n'est là pour dire oui).
TOWER_TOOLS = "mcp__plugin_louk-studio_louk-tower__*"
# Commandes de lecture, sans effet : utiles à tous les profils.
READ_ONLY = [
    "Bash(cd *)", "Bash(ls *)", "Bash(ls)", "Bash(dir *)", "Bash(pwd)", "Bash(cat *)", "Bash(head *)",
    "Bash(tail *)", "Bash(wc *)", "Bash(grep *)", "Bash(rg *)", "Bash(find *)", "Bash(sort *)",
    "Bash(echo *)", "Bash(which *)", "Bash(where *)", "Bash(type *)", "Bash(diff *)",
    "Bash(git status *)", "Bash(git status)", "Bash(git log *)", "Bash(git log)", "Bash(git diff *)",
    "Bash(git diff)", "Bash(git show *)", "Bash(git branch)", "Bash(git branch --show-current)",
    "Bash(git rev-parse *)", "Bash(git remote -v)", "Bash(git check-ignore *)", "Bash(git ls-files *)",
]
BASE_ALLOW = READ_ONLY + [
    "Read", "Glob", "Grep", "Write", "Edit", "MultiEdit", "NotebookEdit", "TodoWrite",
    "WebSearch", "WebFetch", "Agent", "Task", "Skill", TOWER_TOOLS,
    "Bash(python *)", "Bash(py *)", "Bash(uv run *)", "Bash(git add *)", "Bash(git commit *)",
    "Bash(mkdir *)",
]
# Profil code : de quoi faire avancer un projet de bout en bout, les mêmes droits pour tous
# les projets. Aucun réglage n'est à faire dans le .claude/settings.local.json d'une appli.
CODE_ALLOW = [
    "Bash(npm *)", "Bash(npx *)", "Bash(node *)", "Bash(pnpm *)", "Bash(yarn *)",
    "Bash(pytest *)", "Bash(uv *)", "Bash(pip *)",
    "Bash(curl -s http://localhost*)", "Bash(curl -s http://127.0.0.1*)",
    "Bash(curl http://localhost*)", "Bash(curl http://127.0.0.1*)",
    "Bash(git checkout *)", "Bash(git switch *)", "Bash(git branch *)", "Bash(git merge *)",
    "Bash(git fetch *)", "Bash(git fetch)", "Bash(git pull *)", "Bash(git pull)", "Bash(git stash *)",
    "Bash(git stash)", "Bash(git tag *)", "Bash(git mv *)", "Bash(git rm *)", "Bash(git restore *)",
    # Push autorisé ; les consignes limitent main aux demandes de l'humain, et le push forcé est refusé.
    "Bash(git push *)", "Bash(git push)",
    # Docker tourne dans WSL sur le PC fixe (sans sudo) ; « docker » seul, si un jour il est sous Windows.
    "Bash(wsl docker *)", "Bash(wsl -e docker *)", "Bash(docker *)",
    # GitHub (gh, compte de l'humain) : suivre les déploiements et les PR, et les fusionner.
    # Les consignes limitent la fusion vers main aux demandes de l'humain, et --admin est refusé.
    # Pas de suppression ; les secrets et réglages du dépôt restent à l'humain.
    "Bash(gh run list*)", "Bash(gh run view*)", "Bash(gh run watch*)", "Bash(gh workflow list*)",
    "Bash(gh workflow view*)", "Bash(gh pr list*)", "Bash(gh pr view*)", "Bash(gh pr checks*)",
    "Bash(gh pr create*)", "Bash(gh pr merge*)", "Bash(gh pr diff*)", "Bash(gh pr status*)", "Bash(gh repo view*)",
    "Bash(gh auth status*)",
]
DENY = [
    "Bash(git push --force*)", "Bash(git push -f*)", "Bash(git push * --force*)", "Bash(git push * -f*)",
    "Bash(git push * +*)", "Bash(git push --delete *)", "Bash(git push * --delete *)",
    # Fusion qui contourne les protections de la branche.
    "Bash(gh pr merge*--admin*)",
    "Bash(git reset --hard *)", "Bash(git clean *)", "Bash(git rebase *)",
    "Bash(ssh *)", "Bash(scp *)", "Bash(rsync *)", "Bash(rm -rf *)", "Bash(rm -r *)",
    # Les données des bases Docker : jamais effacées sans l'humain.
    "Bash(wsl docker compose down -v*)", "Bash(wsl docker compose * down -v*)", "Bash(docker compose down -v*)",
    "Bash(wsl docker volume rm *)", "Bash(docker volume rm *)", "Bash(wsl docker system prune*)",
    "Bash(docker system prune*)", "Bash(wsl docker volume prune*)", "Bash(docker volume prune*)",
    # Secrets.
    "Read(./.env)", "Read(./**/.env)", "Bash(cat .env*)", "Bash(cat */.env*)",
]


def log(message: str) -> None:
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}"
    print(line, flush=True)
    try:
        with LOG.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def load_config() -> dict:
    config = {
        "tower_url": "http://localhost:8010",
        "runner_token": "",
        "claude_path": "",
        "second_brain": r"G:\Mon Drive\second-brain",
        "poll_seconds": 10,
        "max_minutes": 120,
    }
    if CONFIG.exists():
        config.update(json.loads(CONFIG.read_text(encoding="utf-8")))
    config["tower_url"] = os.environ.get("LOUK_TOWER_URL", config["tower_url"]).rstrip("/")
    config["runner_token"] = os.environ.get("LOUK_RUNNER_TOKEN", config["runner_token"])
    return config


class Tower:
    def __init__(self, config: dict):
        self.url = config["tower_url"]
        self.token = config["runner_token"]
        self.host = socket.gethostname()

    def post(self, path: str, body: dict, timeout: float = 15) -> dict:
        data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            f"{self.url}/api{path}",
            data=data,
            method="POST",
            headers={"Content-Type": "application/json", "X-Runner-Token": self.token},
        )
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return json.loads(res.read() or b"{}")

    def safe_post(self, path: str, body: dict) -> dict:
        try:
            return self.post(path, body)
        except (urllib.error.URLError, OSError, ValueError) as exc:
            log(f"Tour injoignable ({path}) : {exc}")
            return {}


def find_claude(config: dict) -> str:
    path = config.get("claude_path") or shutil.which("claude") or ""
    if not path:
        raise RuntimeError("Claude Code introuvable : installe-le ou indique claude_path dans runner/config.json")
    return path


def settings_file(profile: str, config: dict) -> str:
    """Réglages de la session : permissions sans question, et accès au second brain."""
    allow = BASE_ALLOW + (CODE_ALLOW if profile == "code" else [])
    settings = {
        "permissions": {
            "allow": allow,
            "deny": DENY,
            "defaultMode": "acceptEdits",
            "denyInsteadOfPrompting": True,
        }
    }
    brain = config.get("second_brain")
    if brain and Path(brain).exists():
        settings["permissions"]["additionalDirectories"] = [brain]
    path = HERE / f".settings-{profile}.json"
    path.write_text(json.dumps(settings, indent=2, ensure_ascii=False), encoding="utf-8")
    return str(path)


def command(claude: str, mission: dict, config: dict, system_file: str) -> list[str] | str:
    args = [
        "-p", mission["prompt"],
        "--output-format", "stream-json", "--verbose",
        "--settings", settings_file(mission["profile"], config),
        "--append-system-prompt-file", system_file,
    ]
    if claude.lower().endswith((".cmd", ".bat")):
        # Installation npm sous Windows : passer par cmd.exe. Avec /s, cmd retire seulement
        # les guillemets extérieurs, ce qui garde intacts les chemins avec espaces.
        inner = subprocess.list2cmdline([claude, *args])
        return f'"{os.environ.get("COMSPEC", "cmd.exe")}" /d /s /c "{inner}"'
    return [claude, *args]


def describe(event: dict) -> str:
    """Une ligne lisible sur ce que Claude vient de faire, pour la tour."""
    if event.get("type") != "assistant":
        return ""
    for block in event.get("message", {}).get("content", []):
        if block.get("type") == "tool_use":
            name, args = block.get("name", ""), block.get("input", {}) or {}
            if name in ("Agent", "Task"):
                agent = str(args.get("subagent_type", "")).replace("louk-studio:", "")
                return f"Lance l'agent {agent or 'généraliste'} : {args.get('description', '')}".strip(" :")
            if name in ("Write", "Edit", "MultiEdit"):
                return f"Écrit {Path(str(args.get('file_path', ''))).name}"
            if name == "Read":
                return f"Lit {Path(str(args.get('file_path', ''))).name}"
            if name == "WebSearch":
                return f"Cherche sur le web : {args.get('query', '')}"
            if name == "WebFetch":
                return f"Lit une page web : {args.get('url', '')}"
            if name == "Bash":
                return f"Commande : {str(args.get('command', ''))[:120]}"
            if name == "Skill":
                return f"Applique le skill {args.get('skill', args.get('command', ''))}"
            if name.startswith("mcp__") and "louk-tower" in name:
                return f"Tour de contrôle : {name.split('__')[-1].replace('_', ' ')}"
            return f"Outil {name}"
        if block.get("type") == "text" and event.get("parent_tool_use_id") is None:
            text = " ".join(str(block.get("text", "")).split())
            if text:
                return text[:300]
    return ""


def kill(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    if os.name == "nt":  # arrête aussi Claude lancé par cmd.exe
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
    else:
        proc.terminate()


def run_mission(tower: Tower, mission: dict, config: dict) -> None:
    mid = mission["id"]
    log(f"Mission {mid} ({mission['label']}) sur {mission['project']} dans {mission['local_path']}")
    if not Path(mission["local_path"]).is_dir():
        tower.safe_post(f"/missions/{mid}/finish", {"status": "echec", "result": f"Dossier introuvable sur le PC : {mission['local_path']}"})
        return
    try:
        claude = find_claude(config)
    except RuntimeError as exc:
        tower.safe_post(f"/missions/{mid}/finish", {"status": "echec", "result": str(exc)})
        return

    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
        f.write(mission["system"])
        system_file = f.name
    env = {**os.environ, "LOUK_MISSION_ID": str(mid), "LOUK_TOWER_URL": config["tower_url"]}
    # gh installé après l'ouverture de la session Windows : son dossier manque au PATH hérité.
    gh_dir = r"C:\Program Files\GitHub CLI"
    if Path(gh_dir, "gh.exe").exists() and gh_dir.lower() not in env.get("PATH", "").lower():
        env["PATH"] = env.get("PATH", "") + os.pathsep + gh_dir
    proc = subprocess.Popen(
        command(claude, mission, config, system_file),
        cwd=mission["local_path"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    state = {"cancel": False, "activity": "", "sent": "", "session": "", "result": None}
    stderr_tail: list[str] = []

    def read_stderr() -> None:
        for line in proc.stderr:
            stderr_tail.append(line.rstrip())
            del stderr_tail[:-20]

    def pulse() -> None:
        """Signe de vie toutes les 10 s : envoie l'activité et écoute une demande d'annulation."""
        deadline = time.time() + config["max_minutes"] * 60
        while proc.poll() is None:
            body = {"activity": state["activity"] if state["activity"] != state["sent"] else "", "session_id": state["session"]}
            answer = tower.safe_post(f"/missions/{mid}/progress", body)
            state["sent"] = state["activity"]
            tower.safe_post("/runner/heartbeat", {"host": tower.host, "mission_id": mid})
            if answer.get("cancel") or time.time() > deadline:
                state["cancel"] = "annulee" if answer.get("cancel") else "delai"
                kill(proc)
                return
            time.sleep(config["poll_seconds"])

    threading.Thread(target=read_stderr, daemon=True).start()
    threading.Thread(target=pulse, daemon=True).start()

    for line in proc.stdout:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "system" and event.get("subtype") == "init":
            state["session"] = event.get("session_id", "")
        elif event.get("type") == "result":
            state["result"] = event
        else:
            text = describe(event)
            if text:
                state["activity"] = text
    proc.wait()
    Path(system_file).unlink(missing_ok=True)

    result = state["result"] or {}
    minutes = round(float(result.get("duration_ms", 0)) / 60000, 1)
    if state["cancel"] == "annulee":
        status, text = "annulee", "Arrêtée à ta demande depuis la tour."
    elif state["cancel"] == "delai":
        status, text = "echec", f"Arrêtée après {config['max_minutes']} minutes (délai maximal de l'exécutant)."
    elif result and not result.get("is_error") and proc.returncode == 0:
        status, text = "terminee", str(result.get("result", "")).strip() or "Mission terminée."
    else:
        detail = str(result.get("result", "")).strip() or "\n".join(stderr_tail[-5:]) or f"code de sortie {proc.returncode}"
        status, text = "echec", f"Claude Code s'est arrêté en erreur : {detail}"
    denials = result.get("permission_denials") or []
    if denials:
        # Les commandes exactes, pour voir depuis la tour ce que le studio devrait autoriser.
        seen = []
        for d in denials:
            tool_input = d.get("tool_input") or {}
            what = str(tool_input.get("command") or tool_input.get("file_path") or "")
            item = f"{d.get('tool_name', '?')} : {what[:160]}" if what else d.get("tool_name", "?")
            if item not in seen:
                seen.append(item)
        text += "\n\nActions refusées faute d'autorisation :\n" + "\n".join(f"- `{x}`" for x in seen[:10])
    if minutes:
        text += f"\n\nDurée : {minutes} min."
    tower.safe_post(f"/missions/{mid}/finish", {"status": status, "result": text})
    log(f"Mission {mid} : {status}")


# --- Chat de la tour : Claude Code sans outils, connecté à l'abonnement ---------------------

CHAT_FLUSH = 0.3  # secondes entre deux envois de texte à la tour


def chat_command(claude: str, config: dict, system_file: str) -> list[str] | str:
    """Claude Code réduit à un interlocuteur : ni outils, ni MCP, ni plugins, ni hooks, ni session gardée.
    --setting-sources local depuis un dossier vide : les plugins de l'utilisateur ne se chargent pas,
    et la session n'apparaît pas comme du travail en cours dans la tour."""
    args = [
        "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
        "--include-partial-messages", "--system-prompt-file", system_file, "--tools", "",
        "--strict-mcp-config", "--setting-sources", "local", "--settings", str(Path(system_file).with_suffix(".json")),
        "--no-session-persistence", "--model", config.get("chat_model", "opus"),
        "--effort", config.get("chat_effort", "medium"),
    ]
    if claude.lower().endswith((".cmd", ".bat")):
        inner = subprocess.list2cmdline([claude, *args])
        return f'"{os.environ.get("COMSPEC", "cmd.exe")}" /d /s /c "{inner}"'
    return [claude, *args]


def answer_chat(tower: Tower, job: dict, config: dict) -> None:
    jid = job["id"]
    workdir = Path(tempfile.mkdtemp(prefix="louk-chat-"))
    system_file = workdir.parent / f"{workdir.name}.md"
    system_file.write_text(job["system"], encoding="utf-8")
    settings = system_file.with_suffix(".json")
    settings.write_text('{"disableAllHooks": true}', encoding="utf-8")
    text, error = "", ""
    try:
        proc = subprocess.Popen(
            chat_command(find_claude(config), config, str(system_file)),
            cwd=workdir,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        stderr_tail: list[str] = []

        def read_stderr() -> None:
            for line in proc.stderr:
                stderr_tail.append(line.rstrip())
                del stderr_tail[:-10]

        threading.Thread(target=read_stderr, daemon=True).start()
        message = {"type": "user", "message": {"role": "user", "content": job["content"]}}
        proc.stdin.write(json.dumps(message, ensure_ascii=False) + "\n")
        proc.stdin.close()
        timer = threading.Timer(config.get("chat_max_seconds", 540), kill, [proc])
        timer.start()
        buffer, last, result = "", time.time(), None
        for line in proc.stdout:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if event.get("type") == "stream_event":
                delta = event.get("event", {}).get("delta", {})
                if delta.get("type") == "text_delta":
                    buffer += delta.get("text", "")
            elif event.get("type") == "result":
                result = event
            if buffer and time.time() - last >= CHAT_FLUSH:
                tower.safe_post(f"/runner/chat/{jid}/text", {"text": buffer})
                buffer, last = "", time.time()
        proc.wait()
        timer.cancel()
        if buffer:
            tower.safe_post(f"/runner/chat/{jid}/text", {"text": buffer})
        if result and not result.get("is_error"):
            text = str(result.get("result", "")).strip()
        else:
            detail = str((result or {}).get("result", "")).strip() or "\n".join(stderr_tail[-3:]) or f"code de sortie {proc.returncode}"
            error = f"Claude Code s'est arrêté en erreur : {detail[:500]}"
    except Exception as exc:  # la tour doit toujours avoir une fin
        error = f"Erreur de l'exécutant : {exc!r}"
    finally:
        system_file.unlink(missing_ok=True)
        settings.unlink(missing_ok=True)
        shutil.rmtree(workdir, ignore_errors=True)
    tower.safe_post(f"/runner/chat/{jid}/finish", {"text": text, "error": error})
    log(f"Chat {jid[:8]} : {'erreur' if error else 'répondu'}")


def chat_loop(config: dict) -> None:
    """Attend les questions du chat (la tour garde la requête ouverte jusqu'à 25 s) et y répond une à une."""
    tower = Tower(config)
    while True:
        try:
            job = tower.post("/runner/chat/claim", {}, timeout=40).get("chat")
        except urllib.error.HTTPError as exc:
            if exc.code == 404:  # tour pas encore à jour : on réessaie plus tard
                time.sleep(60)
                continue
            log(f"Chat : la tour refuse ({exc.code})")
            time.sleep(config["poll_seconds"])
            continue
        except (urllib.error.URLError, OSError, ValueError):
            time.sleep(config["poll_seconds"])
            continue
        if job:
            # Un fil par réponse : deux conversations peuvent avancer en même temps.
            threading.Thread(target=answer_chat, args=(tower, job, config), daemon=True).start()


def check(config: dict) -> int:
    ok = True
    try:
        log(f"Claude Code : {find_claude(config)}")
    except RuntimeError as exc:
        log(str(exc))
        ok = False
    if not config["runner_token"]:
        log("runner_token vide : copie config.example.json en config.json et mets la valeur de TOWER_RUNNER_TOKEN.")
        ok = False
    tower = Tower(config)
    try:
        tower.post("/runner/heartbeat", {"host": tower.host})
        log(f"Tour de contrôle joignable sur {config['tower_url']}, jeton accepté.")
    except urllib.error.HTTPError as exc:
        log(f"La tour refuse l'exécutant ({exc.code}) : {exc.read().decode('utf-8', 'replace')}")
        ok = False
    except (urllib.error.URLError, OSError) as exc:
        log(f"Tour injoignable sur {config['tower_url']} : {exc}")
        ok = False
    return 0 if ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Exécutant des missions du studio LOUK")
    parser.add_argument("--once", action="store_true", help="une seule mission puis arrêt")
    parser.add_argument("--check", action="store_true", help="vérifier la configuration")
    args = parser.parse_args()
    config = load_config()
    if args.check:
        return check(config)
    tower = Tower(config)
    log(f"Exécutant démarré sur {tower.host}, tour : {config['tower_url']}")
    if not args.once:
        threading.Thread(target=chat_loop, args=(config,), daemon=True).start()
    while True:
        answer = tower.safe_post("/runner/claim", {"host": tower.host})
        mission = answer.get("mission")
        if mission:
            try:
                run_mission(tower, mission, config)
            except Exception as exc:  # ne jamais laisser une mission « en cours » sans fin
                log(f"Erreur inattendue : {exc!r}")
                tower.safe_post(f"/missions/{mission['id']}/finish", {"status": "echec", "result": f"Erreur de l'exécutant : {exc!r}"})
            if args.once:
                return 0
            continue
        time.sleep(config["poll_seconds"])


if __name__ == "__main__":
    sys.exit(main())
