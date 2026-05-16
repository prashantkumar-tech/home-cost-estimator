def fill_prompt(template: str, **kwargs) -> str:
    """Replace {key} placeholders in a prompt template.
    Only substitutes keys explicitly passed in — all other braces are left alone.
    Safe to use with prompts that contain JSON examples."""
    for key, value in kwargs.items():
        template = template.replace(f"{{{key}}}", str(value))
    return template
