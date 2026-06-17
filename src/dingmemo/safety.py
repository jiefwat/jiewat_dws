from copy import deepcopy
from typing import Any, Iterable


class UnsafeCommandError(ValueError):
    """Raised when a dws command would mutate DingTalk state."""


class SafetyPolicy:
    """Default read-only policy for all dws calls."""

    MUTATION_TOKENS = {
        "add", "approve", "batch-delete", "batch-move", "commit", "copy", "create",
        "delete", "dismiss", "forward", "insert", "modify", "move", "recall", "reject",
        "remove", "rename", "reply", "revoke", "send", "set", "transfer", "update",
        "upload", "replace-text", "quit",
    }

    def __init__(self, allow_mutation: bool = False):
        self.allow_mutation = allow_mutation

    def assert_allowed(self, command: Iterable[str]) -> None:
        parts = [str(part) for part in command]
        if self.allow_mutation:
            return
        lowered = [part.lower() for part in parts]
        if "--yes" in lowered or "-y" in lowered:
            raise UnsafeCommandError("--yes is blocked in read-only mode")
        for token in lowered:
            if token.startswith("-"):
                continue
            token_words = token.replace("_", "-").split("-")
            if token in self.MUTATION_TOKENS or any(word in self.MUTATION_TOKENS for word in token_words):
                raise UnsafeCommandError(f"mutation command token blocked: {token}")


SENSITIVE_KEYS = {
    "userid", "user_id", "userId", "openConversationId", "openconversationid",
    "mobile", "phone", "email", "mail", "openDingTalkId", "opendingtalkid",
    "unionId", "unionid", "conversationId", "conversationid",
}


def redact_sensitive(value: Any) -> Any:
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            if key in SENSITIVE_KEYS or key.lower() in {k.lower() for k in SENSITIVE_KEYS}:
                result[key] = f"<redacted:{key}>"
            else:
                result[key] = redact_sensitive(item)
        return result
    if isinstance(value, list):
        return [redact_sensitive(item) for item in value]
    return deepcopy(value)
