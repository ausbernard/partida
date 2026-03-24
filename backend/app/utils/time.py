from datetime import datetime, timezone


def generate_iso_timestamp():
    return datetime.now(timezone.utc).isoformat()

