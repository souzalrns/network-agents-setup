from plan_runner.local_knowledge import LocalKnowledge


def test_devolve_excerto_real_com_citacao(tmp_path):
    f = tmp_path / "lei.txt"
    f.write_text("Artigo 6.º\n" + "A nacionalidade portuguesa pode ser atribuída aos netos de portugueses com ligação efetiva à comunidade. " * 3, encoding="utf-8")
    hits = LocalKnowledge([(tmp_path, "oficial")]).retrieve("marketing", "nacionalidade netos ligação efetiva", top_k=3, filters=None, require_citations=True)
    assert hits and hits[0]["citation"]["source"] == "lei.txt" and hits[0]["metadata"]["authority"] == "oficial"
    assert "linhas" in hits[0]["citation"]["locator"]


def test_sem_correspondencia_devolve_vazio(tmp_path):
    (tmp_path / "a.md").write_text("texto sobre culinária e receitas de bolos variados para a família inteira", encoding="utf-8")
    assert LocalKnowledge([(tmp_path, "curado")]).retrieve("marketing", "nacionalidade netos", top_k=3, filters=None, require_citations=True) == []
