"""Address printed inside bottle QR codes."""


def public_base_url(configured, host_url, forwarded_proto=""):
    """PUBLIC_BASE_URL wins; otherwise the request host, as https behind a TLS proxy."""
    if configured:
        return configured.strip().rstrip("/")
    url = host_url.rstrip("/")
    if forwarded_proto.split(",")[0].strip() == "https" and url.startswith("http://"):
        url = "https://" + url[len("http://"):]
    return url
