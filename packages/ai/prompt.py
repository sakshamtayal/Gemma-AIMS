"""Prompt builder and token counter for NyayaBot AI Layer.

Contains token count estimator, Jinja2 environment management, message history
sliding-window truncation, and exception raising on context overflow.
"""

import os
from typing import Any, Dict, List, Optional
import jinja2
from packages.ai.errors import ConfigurationError, ContextOverflowError


def count_tokens(text: str) -> int:
    """Deterministic token count approximation using the formula (len(text) + 3) // 4 for ASCII, else len(text)."""
    if text.isascii():
        return (len(text) + 3) // 4
    return len(text)


class MockMessage(dict):
    """Mock message object that behaves both as a dictionary and as an object with attributes."""
    @property
    def role(self) -> str:
        return self.get("role", "user")

    @property
    def content(self) -> str:
        return self.get("content", "DUMMY_HISTORY_MARKER")


class PromptBuilder:
    """Renders Jinja2 system prompt templates and manages context/history truncation."""

    def __init__(self, template_dir: Optional[str] = None, context_window: int = 8192):
        """Initialize the prompt builder.

        Args:
            template_dir: Optional override for the Jinja2 template directory.
                Defaults to packages/ai/templates.
            context_window: Maximum total tokens (prompt + response) the target
                model can accept. Defaults to 8192 (Gemma minimum). Override
                per adapter — e.g. 4096 for ultra-compact models, 32768 for
                Gemma 2 long-context.
        """
        is_default = template_dir is None
        if template_dir is None:
            template_dir = os.path.join(os.path.dirname(__file__), "templates")
        if not is_default and not os.path.exists(template_dir):
            try:
                os.makedirs(template_dir, exist_ok=True)
            except PermissionError:
                pass
        self.template_dir = template_dir
        self.context_window = context_window
        self.env = jinja2.Environment(loader=jinja2.FileSystemLoader(self.template_dir))

    @staticmethod
    def format_history(history: List[Any]) -> str:
        """Standard formatting of history messages when template doesn't render them."""
        lines = []
        for msg in history:
            if isinstance(msg, dict):
                role = msg.get("role", "User")
                content = msg.get("content", "")
                lines.append(f"{role.capitalize()}: {content}")
            elif isinstance(msg, tuple) and len(msg) == 2:
                role, content = msg
                lines.append(f"{role.capitalize()}: {content}")
            elif hasattr(msg, "role") and hasattr(msg, "content"):
                role = getattr(msg, "role")
                content = getattr(msg, "content")
                lines.append(f"{str(role).capitalize()}: {content}")
            else:
                lines.append(str(msg))
        return "\n".join(lines)

    def get_template(self, template_name: str) -> jinja2.Template:
        """Retrieves a template by name, ensuring path safety and trying alternative extensions."""
        if ".." in template_name or "/" in template_name or "\\" in template_name:
            raise ConfigurationError("Path traversal sequences are not allowed in template name.")
        try:
            return self.env.get_template(template_name)
        except jinja2.TemplateNotFound as e:
            # Try to load template by appending common extensions
            for ext in (".j2", ".txt", ".html"):
                try:
                    return self.env.get_template(f"{template_name}{ext}")
                except jinja2.TemplateNotFound:
                    continue
            raise ConfigurationError(
                f"Template '{template_name}' not found in {self.template_dir}"
            ) from e

    def render(
        self,
        template_name: str,
        context: Dict[str, Any],
        history: List[Any],
        max_tokens: int,
        context_ceiling: Optional[int] = None,
    ) -> str:
        """Renders the template, enforcing a sliding-window truncation on history.

        Raises ContextOverflowError if context ceiling is still exceeded and history is empty.
        """
        if context_ceiling is None:
            context_ceiling = self.context_window
        template = self.get_template(template_name)

        # Check if the template renders history internally
        mock_msg = MockMessage({"role": "user", "content": "DUMMY_HISTORY_MARKER"})
        rendered_with_history = template.render({**context, "history": [mock_msg]})
        rendered_without_history = template.render({**context, "history": []})
        template_renders_history = rendered_with_history != rendered_without_history

        temp_history = list(history)
        while True:
            if template_renders_history:
                prompt = template.render({**context, "history": temp_history})
            else:
                system_prompt = template.render({**context, "history": []})
                formatted = self.format_history(temp_history)
                if formatted:
                    prompt = f"{system_prompt}\n\n{formatted}"
                else:
                    prompt = system_prompt

            total_tokens = count_tokens(prompt) + max_tokens
            if total_tokens <= context_ceiling:
                return prompt

            if not temp_history:
                raise ContextOverflowError(
                    f"Prompt and max_tokens ({total_tokens} tokens) exceed "
                    f"context ceiling ({context_ceiling}) even with empty history."
                )

            # Truncate oldest message
            temp_history.pop(0)

    # Alias build to render for flexibility
    build = render
