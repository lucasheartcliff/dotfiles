# team-sync

Skill do Claude Code que transforma a equipe virtual definida no Obsidian em subagentes do Claude Code.

- **Fonte:** vault Obsidian — `Equipe/*.md` (personas), `Equipe/Processos/*.md` (processos), `Normativas/*.md` (regras).
- **Saída:** `~/.claude/agents/<agent_name>.md`, um por persona com `status: ativa`.
- **Design:** vault, `Projects/Equipe Virtual/Design - Equipe Virtual de Agentes.md` (issue lucasheartcliff/dotfiles#8).

## Como funciona

1. Calcula um hash de `Equipe/` e `Normativas/` (insensível a CRLF/BOM). Se for igual ao do último sync (`~/.claude/agents/.team-sync-state.json`), termina sem fazer nada.
2. Valida as personas: campos obrigatórios (`title`, `agent_name`, `description`, `normativas`), `agent_name` em kebab-case e único, `model` ∈ inherit/sonnet/opus/haiku, links resolvidos, e persona ↔ processo citando um ao outro.
3. Monta cada agente: corpo da persona + Normativas e Processos linkados, sem regras pausadas (`- [ ]`), sem histórico, comentários e introdução. `Normativas/CLAUDE` não é copiada (o CLAUDE.md global já é carregado).
4. Grava só o que mudou e remove agentes de personas renomeadas ou pausadas. **Arquivos sem o marcador `gerado por team-sync` nunca são tocados.**

Se o vault não estiver acessível, nada é alterado.

## Uso

```sh
S=~/.claude/skills/team-sync/team-sync.py
uv run --quiet --script $S --dry-run   # mostra o diff
uv run --quiet --script $S             # força a sincronização
uv run --quiet --script $S --check     # modo do hook: silencioso, nunca falha
```

Opções: `--vault PATH` (padrão: `$VAULT_PATH` ou `/mnt/c/Users/lucas/Documents/Obsidian`), `--out DIR` (padrão: `~/.claude/agents`).

## Instalação

1. No `dotfiles`: `stow claude` (cria o link `~/.claude/skills/team-sync`).
2. Hook em `~/.claude/settings.json`:
   ```json
   "hooks": { "SessionStart": [ { "hooks": [ {
     "type": "command",
     "command": "uv run --quiet --script ~/.claude/skills/team-sync/team-sync.py --check",
     "timeout": 30
   } ] } ] }
   ```

Requisitos: [uv](https://docs.astral.sh/uv/). A versão do Python (≥ 3.12) e o PyYAML são declarados no cabeçalho do script (PEP 723); por isso não há `.tool-versions`.

## Testes

```sh
cd claude/.claude/skills/team-sync
uv run --with pytest --with pyyaml pytest -q
```
