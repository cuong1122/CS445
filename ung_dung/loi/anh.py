DINH_DANG_ANH_CHO_PHEP = {
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/pjpeg": "jpg",
    "image/png": "png",
    "image/x-png": "png",
    "image/webp": "webp",
}


def nhan_dien_dinh_dang_anh(noi_dung: bytes, content_type: str | None) -> str | None:
    mime = (content_type or "").split(";")[0].strip().lower()
    if mime and mime != "application/octet-stream" and mime not in DINH_DANG_ANH_CHO_PHEP:
        return None

    if noi_dung.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if noi_dung.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if len(noi_dung) >= 12 and noi_dung[:4] == b"RIFF" and noi_dung[8:12] == b"WEBP":
        return "webp"
    return None
