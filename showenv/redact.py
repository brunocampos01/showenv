"""Remove secrets and personal paths from text before it is shown or saved."""

from __future__ import annotations

import re

# scheme://userinfo@  — userinfo is everything up to the first "@" with no "/" or whitespace
_URL_USERINFO = re.compile(r"(?P<scheme>[a-zA-Z][a-zA-Z0-9+.-]*://)(?P<userinfo>[^/@\s]+)@")
MASK = "****"


def _mask_userinfo(match: re.Match[str]) -> str:
    scheme, userinfo = match["scheme"], match["userinfo"]
    if ":" in userinfo:
        user = userinfo.split(":", 1)[0]
        return f"{scheme}{user}:{MASK}@"
    if "ssh" in scheme:
        # git+ssh://git@host — the user is a login name, not a credential
        return match[0]
    return f"{scheme}{MASK}@"


def redact(text: str, home: str | None = None) -> str:
    """Mask credentials in URLs and, if ``home`` is given, replace it with ``~``."""
    text = _URL_USERINFO.sub(_mask_userinfo, text)
    home = (home or "").rstrip("\\/")
    # A root home ("/", "C:\\") would turn every path separator into "~".
    if home and not home.endswith(":"):
        for variant in {home, home.replace("\\", "/")}:
            pattern = re.escape(variant) + r"(?=[\\/]|$)"
            text = re.sub(pattern, "~", text, flags=re.IGNORECASE)
    return text
