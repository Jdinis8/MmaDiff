"""Optional display settings, shared by the Git driver and notebook exporters."""

from pathlib import Path

_DEFAULTS = {
    "include_outputs": None,
    "include_print": False,
    "include_messages": False,
    "graphics": "fingerprint",
}


def preferences():
    here = Path.cwd()
    settings = _DEFAULTS.copy()
    for root in (here, *here.parents):
        path = root / ".mmadiff.toml"
        if path.is_symlink():
            raise ValueError("Refusing to read a symbolic link for .mmadiff.toml")
        if path.is_file():
            try:
                import tomllib
            except ImportError:  # Python 3.10
                import tomli as tomllib
            try:
                values = tomllib.loads(path.read_text(encoding="utf-8"))
            except ValueError as exc:
                raise ValueError(f"{path}: {exc}") from exc
            # v0.1.0 used this setting only for the retired Markdown renderer.
            values.pop("math_inputs", None)
            for key, value in values.items():
                if key not in settings:
                    raise ValueError(f"{path}: unknown setting {key!r}")
                if key == "graphics":
                    if value not in ("fingerprint", "source"):
                        raise ValueError(f"{path}: graphics must be 'fingerprint' or 'source'")
                elif not isinstance(value, bool):
                    raise ValueError(f"{path}: {key} must be true or false")
                settings[key] = value
            break
        if (root / ".git").exists():
            break
    settings["fingerprints"] = settings.pop("graphics") == "fingerprint"
    # Leave the default to the Git driver or text exporter unless explicitly configured.
    if settings["include_outputs"] is None:
        del settings["include_outputs"]
    return settings
