from collections import Counter
from threading import Lock

_requests: Counter[tuple[str, str, int]] = Counter()
_lock = Lock()


def observe_request(method: str, path: str, status_code: int) -> None:
    normalized = path if path in ("/", "/metrics") else path.rsplit("/", 1)[0] or path
    with _lock:
        _requests[(method, normalized, status_code)] += 1


def render_metrics() -> str:
    lines = [
        "# HELP enterprise_ai_http_requests_total Total HTTP requests.",
        "# TYPE enterprise_ai_http_requests_total counter",
    ]
    with _lock:
        for (method, path, status), count in sorted(_requests.items()):
            lines.append(
                "enterprise_ai_http_requests_total"
                f'{{method="{method}",path="{path}",status="{status}"}} {count}'
            )
    return "\n".join(lines) + "\n"
