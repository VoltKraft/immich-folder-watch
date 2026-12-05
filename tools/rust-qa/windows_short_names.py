"""Read the three observations emitted by the native NTFS short-name test."""


def observations(log):
    lines = log.splitlines()
    values = {key: [line.removeprefix(key + "=") for line in lines if line.startswith(key + "=")]
              for key in ("distinct_short_name", "short_name_denial_verified", "short_config_spelling_verified")}
    return {**values, "verified": all(items == ["true"] for items in values.values())}
