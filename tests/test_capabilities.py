from dingmemo.capabilities import build_capability_matrix, render_capability_markdown


def test_build_capability_matrix_from_schema_products():
    schema = {
        "products": [
            {"name": "contact", "description": "通讯录", "tools": [{"canonical_name": "get_current_user_profile", "description": "获取当前用户"}]},
            {"name": "chat", "description": "群聊", "tools": [{"canonical_name": "search_messages", "description": "搜索消息"}]},
        ]
    }
    matrix = build_capability_matrix(schema)
    assert matrix[0].product == "contact"
    assert matrix[0].tool_count == 1
    assert matrix[1].tools[0].name == "search_messages"


def test_render_capability_markdown_contains_products_and_tools():
    schema = {"products": [{"name": "doc", "description": "文档", "tools": [{"canonical_name": "search_documents", "description": "搜索文档"}]}]}
    markdown = render_capability_markdown(build_capability_matrix(schema))
    assert "# dws 能力矩阵" in markdown
    assert "doc" in markdown
    assert "search_documents" in markdown
