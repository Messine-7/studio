// Hook SubagentStop : envoie à la tour de contrôle quel agent a fini et son dernier message.
// Ne bloque jamais Claude : si la tour est éteinte, on ignore l'erreur.
const TOWER = process.env.LOUK_TOWER_URL || "http://localhost:8010";

let raw = "";
for await (const chunk of process.stdin) raw += chunk;

try {
  const event = JSON.parse(raw || "{}");
  await fetch(`${TOWER}/api/agent-runs`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      agent_type: event.agent_type || "inconnu",
      session_id: event.session_id || "",
      cwd: event.cwd || "",
      summary: String(event.last_assistant_message || "").slice(0, 4000),
    }),
    signal: AbortSignal.timeout(3000),
  });
} catch {
  // Tour injoignable : rien à faire.
}
process.exit(0);
