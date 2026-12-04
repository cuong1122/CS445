"""Đổi lỗi validate của Pydantic thành câu tiếng Việt (dùng cho API và upload Excel)."""

_DICH_LOI = {
    "missing": lambda c: "là bắt buộc",
    "int_parsing": lambda c: "phải là số nguyên",
    "int_type": lambda c: "phải là số nguyên",
    "decimal_parsing": lambda c: "phải là số",
    "decimal_type": lambda c: "phải là số",
    "datetime_parsing": lambda c: "sai định dạng ngày giờ",
    "datetime_type": lambda c: "sai định dạng ngày giờ",
    "date_parsing": lambda c: "sai định dạng ngày",
    "date_type": lambda c: "sai định dạng ngày",
    "greater_than": lambda c: f"phải lớn hơn {c.get('gt')}",
    "greater_than_equal": lambda c: f"phải từ {c.get('ge')} trở lên",
    "less_than_equal": lambda c: f"không được vượt quá {c.get('le')}",
    "string_too_short": lambda c: f"tối thiểu {c.get('min_length')} ký tự",
    "string_too_long": lambda c: f"tối đa {c.get('max_length')} ký tự",
    "enum": lambda c: "giá trị không hợp lệ",
}


def mo_ta_loi(loi: dict) -> str:
    truong = ".".join(str(p) for p in loi["loc"] if p != "body")
    dich = _DICH_LOI.get(loi["type"])
    if dich:
        noi_dung = dich(loi.get("ctx") or {})
    else:
        noi_dung = str(loi["msg"]).removeprefix("Value error, ")
    return f"{truong}: {noi_dung}" if truong else noi_dung


def gop_loi(danh_sach_loi) -> str:
    return "; ".join(mo_ta_loi(loi) for loi in danh_sach_loi)