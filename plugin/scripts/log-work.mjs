// Hooks de session : dit à la tour de contrôle si Claude travaille, attend l'humain ou a fini.
// N'envoie que l'événement, la session et le dossier ; jamais le contenu des messages.
// Ne bloque jamais Claude : si la tour est éteinte, on ignore l'erreur.
const TOWER = process.env.LOUK_TOWER_URL || "http://localhost:8010";
const EVENTS = {
  UserPromptSubmit: "debut",
  PostToolUse: "activite",
  PreToolUse: "attente", // seulement les outils qui posent une question, voir hooks.json
  Notification: "attente",
  Stop: "fin",
  StopFailure: "fin",
  Interrupt: "fin",
  SessionEnd: "fin",
};

let raw = "";
for await (const chunk of process.stdin) raw += chunk;

try {
  const event = JSON.parse(raw || "{}");
  const name = EVENTS[event.hook_event_name];
  if (name && event.session_id) {
    await fetch(`${TOWER}/api/work`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: event.session_id,
        event: name,
        folder: process.env.CLAUDE_PROJECT_DIR || event.cwd || "",
      }),
      signal: AbortSignal.timeout(1500),
    });
  }
} catch {
  // Tour injoignable : rien à faire.
}
process.exit(0);
