from dingmemo.dws_capability_radar import build_dws_capability_radar, render_dws_capability_radar_html
from dingmemo.cli import main


def test_dws_capability_radar_groups_products_into_agent_surfaces():
    schema = {
        "products": [
            {"name": "钉钉群聊", "tools": [{"name": "search_messages_by_keyword", "description": "按关键词搜索消息"}, {"name": "send_direct_message_as_user", "description": "发单聊"}]},
            {"name": "钉钉日历", "tools": [{"name": "list_calendar_events", "description": "查询日程"}]},
            {"name": "钉钉文档", "tools": [{"name": "get_document_content", "description": "读取文档"}, {"name": "create_document", "description": "创建文档"}]},
            {"name": "钉钉待办", "tools": [{"name": "create_personal_todo", "description": "创建待办"}]},
        ]
    }

    radar = build_dws_capability_radar(schema)

    assert radar.summary["products"] == 4
    assert radar.summary["tools"] == 6
    assert any(domain.name == "沟通现场" for domain in radar.domains)
    assert any(s.name == "项目进展分析" for s in radar.scenarios)
    assert any("先预览" in rule for rule in radar.safety_rules)


def test_dws_capability_radar_html_is_product_not_tutorial():
    radar = build_dws_capability_radar({"products": [{"name": "钉钉AI听记", "tools": [{"name": "get_minutes_ai_summary", "description": "摘要"}]}]})
    html = render_dws_capability_radar_html(radar)

    assert "系统能力" in html
    assert "应用场景" in html
    assert "可读" in html
    assert "可写" in html


def test_cli_help_exposes_dws_radar(capsys):
    try:
        main(["--help"])
    except SystemExit as exc:
        assert exc.code == 0
    assert "dws-radar" in capsys.readouterr().out
