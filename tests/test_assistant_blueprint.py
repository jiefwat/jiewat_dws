from dingmemo.assistant_blueprint import build_assistant_blueprint, render_blueprint_markdown, render_blueprint_html


def test_blueprint_contains_market_inspired_pillars_and_dingmemo_priorities():
    blueprint = build_assistant_blueprint()
    pillar_keys = {pillar.key for pillar in blueprint.pillars}
    assert {"context", "recap", "meeting", "time", "search", "execution", "governance", "evaluation"} <= pillar_keys
    assert blueprint.total_market_patterns >= 8
    assert any(item.priority == "P0" for item in blueprint.roadmap)
    assert any("项目实体" in item.title for item in blueprint.roadmap)


def test_blueprint_renderers_explain_people_project_task_value():
    blueprint = build_assistant_blueprint()
    md = render_blueprint_markdown(blueprint)
    html = render_blueprint_html(blueprint)
    for text in ["人的一天", "项目进展", "任务闭环", "企业治理"]:
        assert text in md
        assert text in html
