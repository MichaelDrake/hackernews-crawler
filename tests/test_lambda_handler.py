from typing import Any

from hn_crawler.lambda_handler import handler


def http_api_event(method: str, path: str) -> dict[str, Any]:
    """Minimal API Gateway HTTP API (payload v2.0) event, as Lambda receives it."""
    return {
        "version": "2.0",
        "routeKey": "$default",
        "rawPath": path,
        "rawQueryString": "",
        "headers": {"host": "example.execute-api.us-east-1.amazonaws.com"},
        "requestContext": {
            "http": {"method": method, "path": path, "protocol": "HTTP/1.1", "sourceIp": "1.2.3.4"},
            "stage": "$default",
        },
        "isBase64Encoded": False,
    }


def test_handler_serves_the_api() -> None:
    response = handler(http_api_event("GET", "/filters"), None)

    assert response["statusCode"] == 200
    assert response["body"] == '["long_title_filter","short_title_filter"]'
