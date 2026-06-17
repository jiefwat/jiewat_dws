import pytest

from dingmemo.safety import SafetyPolicy, UnsafeCommandError, redact_sensitive


def test_allows_read_only_dws_command():
    policy = SafetyPolicy()
    policy.assert_allowed(["dws", "chat", "message", "search", "--keyword", "项目"])


def test_blocks_mutation_verbs_even_with_nested_command():
    policy = SafetyPolicy()
    with pytest.raises(UnsafeCommandError):
        policy.assert_allowed(["dws", "doc", "update", "--node-id", "abc"])


def test_blocks_yes_flag_by_default():
    policy = SafetyPolicy()
    with pytest.raises(UnsafeCommandError):
        policy.assert_allowed(["dws", "todo", "task", "delete", "--yes"])


def test_redacts_common_sensitive_fields():
    payload = {
        "userId": "abc123",
        "mobile": "13800138000",
        "email": "a@example.com",
        "name": "张三",
        "nested": {"openConversationId": "cid-1"},
    }
    redacted = redact_sensitive(payload)
    assert redacted["userId"] == "<redacted:userId>"
    assert redacted["mobile"] == "<redacted:mobile>"
    assert redacted["email"] == "<redacted:email>"
    assert redacted["name"] == "张三"
    assert redacted["nested"]["openConversationId"] == "<redacted:openConversationId>"


def test_allows_forward_flag_for_read_only_message_listing():
    policy = SafetyPolicy()
    policy.assert_allowed(["dws", "chat", "message", "list", "--group", "cid", "--forward", "true"])
