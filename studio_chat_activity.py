"""Small public activity records; no model messages, configuration or credentials."""
import re


def public_arguments(arguments, allowed):
    if not isinstance(arguments, dict):
        return {}
    def clean(value):
        if isinstance(value, (list, dict, int, float, bool)) or value is None:
            import json
            value = json.dumps(value, ensure_ascii=False)
        if not isinstance(value, str):
            return '[invalid argument type]'
        value = re.sub(r'(?i)(\b(?:api[_-]?key|password|secret|token)\s*[:=]\s*)\S+', r'\1[redacted]', value)
        value = re.sub(r'(?i)\bBearer\s+\S+', 'Bearer [redacted]', value)
        return value[:8000]
    return {key: clean(value) for key, value in arguments.items() if key in allowed}
