---
name: team-sync
description: Sincroniza a equipe virtual de agentes a partir do Obsidian (Equipe/ e Normativas/) para ~/.claude/agents e o CLAUDE.md global. Use quando o usuário pedir para sincronizar ou atualizar a equipe, os agentes ou as normativas, ou depois de editar personas e normativas no vault.
allowed-tools: Bash, Read
---

# team-sync

Os agentes em `~/.claude/agents/` são **gerados** a partir do vault Obsidian. Nunca edite esses arquivos: a fonte é o vault (`Equipe/`, `Equipe/Processos/`, `Normativas/`).

## Como sincronizar

1. Mostre o que vai mudar:
   ```sh
   uv run --quiet --script ~/.claude/skills/team-sync/team-sync.py --dry-run
   ```
2. Resuma o diff para o usuário (quais agentes mudam e por quê).
3. Aplique:
   ```sh
   uv run --quiet --script ~/.claude/skills/team-sync/team-sync.py
   ```
4. Informe o resultado da linha `team-sync: …`.

## Erros

- `erro:` seguido de uma lista: problemas no vault (campo ausente, link quebrado, persona e processo que não se citam). Liste cada um com a nota a corrigir e peça para o usuário corrigir **no Obsidian**. Não corrija sozinho sem pedido.
- `existe e não foi gerado pelo team-sync`: há um agente feito à mão com o mesmo nome de uma persona. Pergunte ao usuário se renomeia a persona ou o arquivo; nunca apague o arquivo dele.
- `vault não encontrado`: o vault não está acessível (ex.: disco do Windows não montado). Os agentes atuais foram mantidos. Use `VAULT_PATH` se o vault estiver em outro lugar.

A verificação automática acontece no início de cada sessão pelo hook `SessionStart` (`--check`).
