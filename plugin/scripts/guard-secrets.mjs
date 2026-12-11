// Hook PreToolUse : refuse d'écrire un fichier .env ou d'ajouter un secret à git.
// Exit 2 = action bloquée, le message sur stderr est montré à Claude.
let raw = "";
for await (const chunk of process.stdin) raw += chunk;

let event = {};
try {
  event = JSON.parse(raw || "{}");
} catch {
  process.exit(0);
}

const input = event.tool_input || {};
const isSecretFile = (p) => /(^|[\\/])\.env(\.[\w-]+)?$/.test(p) && !/\.env\.(example|sample|template)$/.test(p);
const block = (msg) => {
  process.stderr.write(`[louk-studio] ${msg}\n`);
  process.exit(2);
};

if (["Write", "Edit"].includes(event.tool_name) && isSecretFile(String(input.file_path || ""))) {
  block("Écriture d'un fichier .env refusée : les secrets se saisissent à la main. Mets les clés attendues dans .env.example, sans valeur.");
}

if (event.tool_name === "Bash") {
  const cmd = String(input.command || "");
  if (/git\s+add\b[^\n;&|]*(\s|\/)\.env(\.[\w-]+)?(\s|$)/.test(cmd) && !/\.env\.(example|sample|template)/.test(cmd)) {
    block("git add d'un fichier .env refusé : il doit rester hors du dépôt (vérifie .gitignore).");
  }
  if (/git\s+add\s+(-A|--all|\.)(\s|$)/.test(cmd)) {
    // Pas bloquant, mais on rappelle la règle à Claude via stdout (visible dans le transcript).
    process.stdout.write("Rappel LOUK : vérifie `git status` avant de commiter, aucun secret ni fichier de debug.\n");
  }
}
process.exit(0);
