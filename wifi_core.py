"""Safe parsing helpers for Wi-Fi QR payloads. No network scanning or password guessing."""
def _split_unescaped(value, separator):
    parts, current, escaped = [], [], False
    for char in value:
        if escaped:
            current.append(char)
            escaped = False
        elif char == "\\\\":
            escaped = True
        elif char == separator:
            parts.append("".join(current))
            current = []
        else:
            current.append(char)
    if escaped:
        current.append("\\\\")
    parts.append("".join(current))
    return parts


def parse_wifi_qr(payload):
    if not isinstance(payload, str) or not payload.strip().startswith("WIFI:"):
        raise ValueError("صيغة الرمز غير صحيحة. يجب أن يبدأ النص بـ WIFI:.")
    body = payload.strip()[5:]
    fields = {}
    for item in _split_unescaped(body, ";"):
        if not item:
            continue
        pair = _split_unescaped(item, ":")
        if len(pair) >= 2:
            fields[pair[0].upper()] = ":".join(pair[1:])
    ssid = fields.get("S", "")
    security = fields.get("T", "")
    password = fields.get("P", "")
    hidden = fields.get("H", "false").lower() == "true"
    if not ssid:
        raise ValueError("لا يحتوي الرمز على اسم شبكة صالح.")
    if security.lower() not in {"wpa", "wep", "nopass", ""}:
        raise ValueError("نوع الحماية في الرمز غير معروف.")
    return {"ssid": ssid, "security": security, "password": password,
            "hidden": hidden}
