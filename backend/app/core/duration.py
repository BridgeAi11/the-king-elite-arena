def format_minutes_display(minutes: int) -> str:
    safe = max(0, int(minutes))
    hrs = safe // 60
    mins = safe % 60
    return f"{hrs}h {mins}m"


def format_seconds_display(total_seconds: int) -> str:
    safe = max(0, int(total_seconds))
    hrs = safe // 3600
    mins = (safe % 3600) // 60
    secs = safe % 60
    if secs == 0:
        return f"{hrs}h {mins}m"
    if hrs > 0:
        return f"{hrs}h {mins}m {secs}s"
    return f"{mins}m {secs}s"


def format_delta_seconds_display(delta_seconds: int) -> str:
    sign = "+" if delta_seconds >= 0 else "-"
    abs_secs = abs(int(delta_seconds))
    hrs = abs_secs // 3600
    mins = (abs_secs % 3600) // 60
    secs = abs_secs % 60
    parts = []
    if hrs > 0:
        parts.append(f"{hrs}h")
    if mins > 0 or (hrs == 0 and secs == 0):
        parts.append(f"{mins}m")
    if secs > 0:
        parts.append(f"{secs}s")
    return f"{sign}{' '.join(parts)}"
