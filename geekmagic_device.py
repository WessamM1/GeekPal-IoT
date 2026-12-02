import io, socket, re, ipaddress
from urllib.parse import urlparse
from typing import Any
import requests
from PIL import Image

def validate_ip(config: dict[str, Any]) -> str:
    ip = str(config.get("device_ip", "")).strip()
    if ip in ("", "YOUR_GEEKMAGIC_IP", "192.168.1.XXX"):
        raise ValueError("Enter your GeekMagic's local IP in config.json (device_ip).")
    if "://" not in ip:
        ip = "http://" + ip
    url = urlparse(ip)
    if url.scheme != "http" or not url.hostname or url.username or url.password or url.path not in ("", "/"):
        raise ValueError("device_ip must be an HTTP local address, e.g. 192.168.1.42")
    import ipaddress
    try:
        address = ipaddress.ip_address(url.hostname)
    except ValueError as e:
        raise ValueError("Use the numeric local IPv4 address shown on your GeekMagic screen") from e
    if not address.is_private or address.is_loopback or address.is_link_local or address.is_multicast:
        raise ValueError("Only private-network device IPs are permitted")
    if url.port not in (None, 80):
        raise ValueError("GeekMagic stock firmware normally uses HTTP port 80")
    return f"http://{url.hostname}"


def device_profile(session: requests.Session, base: str) -> str:
    for path in ("/app.json", "/v.json"):
        try:
            r = session.get(base + path, timeout=4)
            if r.ok and isinstance(r.json(), dict):
                data = r.json()
                model = " ".join(str(x) for x in data.values()).lower()
                if "smalltv-pro" in model:
                    raise RuntimeError("This is a SmallTV-PRO. This kit targets SmallTV Ultra stock firmware.")
                if "ultra" in model or "theme" in data or "brt" in data:
                    return "stock-ultra"
        except (requests.RequestException, ValueError):
            pass
    try:
        r = session.get(base + "/theme/list", timeout=4)
        if r.ok and ("json" in r.headers.get("Content-Type", "").lower() or r.text.strip().startswith(("[", "{"))):
            raise RuntimeError("Detected SD_PRO-style firmware, which uses a different upload API. This package currently supports stock Ultra firmware.")
    except requests.RequestException:
        pass
    raise RuntimeError("Couldn't identify stock GeekMagic Ultra firmware. Open the device IP in your browser and confirm its model/firmware.")


def local_device_request(base: str, method: str, path: str, *,
                         params: dict[str, Any] | None = None,
                         files: dict[str, Any] | None = None,
                         timeout: float = 20) -> int:
    """Send a request directly to the LAN cube, tolerating its malformed HTTP replies.

    Some GeekMagic firmware returns TWO unequal Content-Length values in a
    response, which urllib3/requests correctly rejects. The cube is controlled
    on a validated private-network IP. For these local image-upload/control
    endpoints, we send a conventional multipart request but read only the HTTP
    status line/headers. We never trust or use the ambiguous Content-Length.
    """
    prepared = requests.Request(method, base + path, params=params, files=files).prepare()
    parsed = urlparse(prepared.url)
    if parsed.scheme != "http" or not parsed.hostname:
        raise ValueError("Invalid GeekMagic LAN endpoint")
    # This function is only called with `base` returned by validate_ip.
    import ipaddress
    ip = ipaddress.ip_address(parsed.hostname)
    if not ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast:
        raise ValueError("Refusing to contact a non-private or loopback address")
    if parsed.port not in (None, 80):
        raise ValueError("GeekMagic stock firmware should use HTTP port 80")
    body = prepared.body or b""
    if isinstance(body, str):
        body = body.encode("utf-8")
    headers = {k: str(v) for k, v in prepared.headers.items()}
    headers["Host"] = parsed.hostname
    headers["Connection"] = "close"
    if body:
        headers["Content-Length"] = str(len(body))
    request_head = (
        f"{method} {prepared.path_url} HTTP/1.1\r\n"
        + "".join(f"{k}: {v}\r\n" for k, v in headers.items())
        + "\r\n"
    ).encode("ascii")
    with socket.create_connection((parsed.hostname, 80), timeout=timeout) as sock:
        sock.settimeout(timeout)
        sock.sendall(request_head + body)
        response_head = b""
        while b"\r\n\r\n" not in response_head and b"\n\n" not in response_head:
            fragment = sock.recv(4096)
            if not fragment:
                raise RuntimeError("GeekMagic closed the connection before sending HTTP headers")
            response_head += fragment
            if len(response_head) > 16384:
                raise RuntimeError("GeekMagic response headers are unexpectedly large")
    status_line = response_head.splitlines()[0]
    match = re.match(rb"HTTP/1\.[01]\s+(\d{3})(?:\s|$)", status_line)
    if not match:
        raise RuntimeError(f"Unrecognized GeekMagic response: {status_line[:120]!r}")
    status = int(match.group(1))
    if not 200 <= status < 400:
        raise RuntimeError(f"GeekMagic returned HTTP {status} for {method} {path}")
    return status


def upload_robot(config, img):
    base = validate_ip(config)
    with requests.Session() as session:
        device_profile(session, base)
    output = io.BytesIO()
    img.convert("RGB").save(output, format="JPEG", quality=90, optimize=True)
    content = output.getvalue()
    local_device_request(base, "POST", "/doUpload", params={"dir": "/image/"},
                         files={"file": ("geek_pal.jpg", content, "image/jpeg")}, timeout=30)
    local_device_request(base, "GET", "/set", params={"theme": 3}, timeout=15)
    local_device_request(base, "GET", "/set", params={"img": "/image/geek_pal.jpg"}, timeout=15)
    print(f"GEEK PAL uploaded ({len(content)} bytes) to {base}")
