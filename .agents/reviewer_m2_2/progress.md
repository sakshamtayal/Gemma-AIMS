# Progress updates

Last visited: 2026-07-15T12:53:15Z

- Run test suite and all 32 tests passed successfully.
- Conducted detailed code review and identified several critical/major issues:
  1. AIRequest JSON deserialization fails when response_schema is set.
  2. MappingProxyJSONEncoder causes ValueError: Circular reference detected on bytes or non-BaseModel types.
  3. PromptBuilder.render's history detection is fragile and fails when templates check attributes of history elements.
  4. PromptBuilder.__init__ tries to create directories inside package path, risking PermissionError in read-only environments.
  5. PromptBuilder.format_history falls back to str() for custom Pydantic model history objects.
- Next: Prepare `review.md` containing Quality Review and Adversarial Review reports.
