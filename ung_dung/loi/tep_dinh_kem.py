import re
from dataclasses import dataclass
from pathlib import PurePosixPath


KICH_THUOC_TEP_TOI_DA = 5 * 1024 * 1024
_MIME_THEO_DUOI = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".pdf": "application/pdf",
}


@dataclass(frozen=True)
class TepDinhKem:
    ten_tep: str
    loai_tep: str


def kiem_tra_tep_dinh_kem(
    noi_dung: bytes, ten_tep_goc: str | None, content_type: str | None
) -> TepDinhKem | None:
    if not noi_dung:
        return None

    ten_tep = PurePosixPath((ten_tep_goc or "").replace("\\", "/")).name
    ten_tep = re.sub(r"[\x00-\x1f\x7f]", "", ten_tep).strip()
    phan_mo_rong = PurePosixPath(ten_tep).suffix.lower()
    mime_mong_doi = _MIME_THEO_DUOI.get(phan_mo_rong)
    if not mime_mong_doi:
        return None

    mime_gui_len = (content_type or "").split(";", 1)[0].strip().lower()
    if mime_gui_len not in ("", "application/octet-stream", mime_mong_doi):
        return None

    dung_dinh_dang = (
        (phan_mo_rong in (".jpg", ".jpeg") and noi_dung.startswith(b"\xff\xd8\xff"))
        or (phan_mo_rong == ".png" and noi_dung.startswith(b"\x89PNG\r\n\x1a\n"))
        or (
            phan_mo_rong == ".webp"
            and len(noi_dung) >= 12
            and noi_dung[:4] == b"RIFF"
            and noi_dung[8:12] == b"WEBP"
        )
        or (phan_mo_rong == ".pdf" and noi_dung.startswith(b"%PDF-"))
    )
    if not dung_dinh_dang:
        return None

    if not ten_tep:
        ten_tep = f"tep-dinh-kem{phan_mo_rong}"
    if len(ten_tep) > 255:
        ten_tep = f"{ten_tep[: 255 - len(phan_mo_rong)]}{phan_mo_rong}"
    return TepDinhKem(ten_tep=ten_tep, loai_tep=mime_mong_doi)
