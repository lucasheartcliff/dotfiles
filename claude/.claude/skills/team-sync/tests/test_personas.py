import pytest

from team_sync.personas import ValidationError, load_personas


def _write(vault, rel, text):
    (vault / rel).write_text(text, encoding="utf-8")


def test_loads_only_active_personas(fixture_vault):
    personas = load_personas(fixture_vault)
    assert [p.agent_name for p in personas] == ["frontend", "qa"]
    frontend = personas[0]
    assert frontend.source == "Equipe/Frontend"
    assert frontend.tools == ["Read", "Edit", "Write"]
    assert frontend.model == "inherit"
    assert frontend.normativas == ["Normativas/CLAUDE", "Normativas/Frontend", "Normativas/QA"]
    assert frontend.processos == ["Equipe/Processos/Design de Telas"]
    assert personas[1].tools is None


def test_missing_fields_and_bad_name_reported_together(fixture_vault):
    _write(fixture_vault, "Equipe/Ruim.md",
           '---\ntitle: "Ruim"\ntype: persona\nagent_name: "Nome Ruim"\nstatus: ativa\n---\n')
    with pytest.raises(ValidationError) as exc:
        load_personas(fixture_vault)
    problems = "\n".join(exc.value.problems)
    assert "Equipe/Ruim: agent_name 'Nome Ruim' inválido" in problems
    assert "Equipe/Ruim: campo obrigatório 'description' ausente" in problems
    assert "Equipe/Ruim: campo obrigatório 'normativas' ausente" in problems


def test_invalid_model_and_status(fixture_vault):
    text = (fixture_vault / "Equipe/QA.md").read_text(encoding="utf-8")
    _write(fixture_vault, "Equipe/QA.md", text.replace("model: opus", "model: gpt").replace("status: ativa", "status: talvez"))
    with pytest.raises(ValidationError) as exc:
        load_personas(fixture_vault)
    problems = "\n".join(exc.value.problems)
    assert "Equipe/QA: model 'gpt' inválido" in problems
    assert "Equipe/QA: status 'talvez' inválido" in problems


def test_duplicate_agent_name(fixture_vault):
    text = (fixture_vault / "Equipe/QA.md").read_text(encoding="utf-8")
    _write(fixture_vault, "Equipe/QA2.md", text.replace('title: "QA"', 'title: "QA2"').replace("processos:\n  - \"[[Equipe/Processos/Design de Telas]]\"\n", ""))
    with pytest.raises(ValidationError) as exc:
        load_personas(fixture_vault)
    assert any("agent_name 'qa' repetido" in p for p in exc.value.problems)


def test_unresolved_normativa_link(fixture_vault):
    text = (fixture_vault / "Equipe/QA.md").read_text(encoding="utf-8")
    _write(fixture_vault, "Equipe/QA.md", text.replace("[[Normativas/QA]]", "[[Normativas/Inexistente]]"))
    with pytest.raises(ValidationError) as exc:
        load_personas(fixture_vault)
    assert any("Equipe/QA: link [[Normativas/Inexistente]] não encontrado" in p for p in exc.value.problems)


def test_persona_lists_process_that_does_not_list_it(fixture_vault):
    proc = fixture_vault / "Equipe/Processos/Design de Telas.md"
    proc.write_text(proc.read_text(encoding="utf-8").replace('  - "[[Equipe/QA]]"\n', ""), encoding="utf-8")
    with pytest.raises(ValidationError) as exc:
        load_personas(fixture_vault)
    assert any(
        "Equipe/QA lista Equipe/Processos/Design de Telas, mas o processo não lista Equipe/QA em 'agentes'" in p
        for p in exc.value.problems
    )


def test_process_lists_persona_that_does_not_list_it(fixture_vault):
    qa = fixture_vault / "Equipe/QA.md"
    qa.write_text(qa.read_text(encoding="utf-8").replace("processos:\n  - \"[[Equipe/Processos/Design de Telas]]\"\n", ""), encoding="utf-8")
    with pytest.raises(ValidationError) as exc:
        load_personas(fixture_vault)
    assert any(
        "Equipe/Processos/Design de Telas lista Equipe/QA em 'agentes', mas a persona não lista o processo" in p
        for p in exc.value.problems
    )


def test_persona_with_invalid_frontmatter_is_reported(fixture_vault):
    _write(fixture_vault, "Equipe/Quebrada.md", "---\ntype: persona\ndate: {{date}}\n---\nx\n")
    with pytest.raises(ValidationError) as exc:
        load_personas(fixture_vault)
    assert any(p.startswith("Equipe/Quebrada: frontmatter inválido") for p in exc.value.problems)


def test_tools_as_comma_string_is_split(fixture_vault):
    fe = fixture_vault / "Equipe/Frontend.md"
    fe.write_text(fe.read_text(encoding="utf-8").replace("tools: [Read, Edit, Write]", "tools: Read, Grep"), encoding="utf-8")
    frontend = load_personas(fixture_vault)[0]
    assert frontend.tools == ["Read", "Grep"]


def test_single_link_string_is_accepted(fixture_vault):
    qa = fixture_vault / "Equipe/QA.md"
    qa.write_text(qa.read_text(encoding="utf-8").replace('normativas:\n  - "[[Normativas/QA]]"', 'normativas: "[[Normativas/QA]]"'), encoding="utf-8")
    assert load_personas(fixture_vault)[1].normativas == ["Normativas/QA"]


def test_tools_of_wrong_type_is_reported(fixture_vault):
    fe = fixture_vault / "Equipe/Frontend.md"
    fe.write_text(fe.read_text(encoding="utf-8").replace("tools: [Read, Edit, Write]", "tools: {a: 1}"), encoding="utf-8")
    with pytest.raises(ValidationError) as exc:
        load_personas(fixture_vault)
    assert any("Equipe/Frontend: 'tools' deve ser lista ou texto" in p for p in exc.value.problems)
