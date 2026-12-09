import logging
from dataclasses import dataclass
from io import BytesIO
from urllib.parse import unquote, urlsplit

import cloudinary
import cloudinary.uploader
from cloudinary.exceptions import Error as CloudinaryError
from fastapi import HTTPException
from requests.exceptions import RequestException
from starlette.concurrency import run_in_threadpool

from ung_dung.loi.cau_hinh import cau_hinh

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AnhCloudinary:
    url: str
    public_id: str


@dataclass(frozen=True)
class TepCloudinary:
    url: str
    public_id: str
    resource_type: str


def _cau_hinh_cloudinary() -> None:
    cloudinary_url = cau_hinh.cloudinary_url
    if not cloudinary_url:
        raise HTTPException(status_code=503, detail="Chưa cấu hình Cloudinary.")

    thong_tin = urlsplit(cloudinary_url)
    if (
        thong_tin.scheme != "cloudinary"
        or not thong_tin.hostname
        or not thong_tin.username
        or not thong_tin.password
    ):
        raise HTTPException(status_code=503, detail="Cấu hình Cloudinary không hợp lệ.")

    cloudinary.config(
        cloud_name=thong_tin.hostname,
        api_key=unquote(thong_tin.username),
        api_secret=unquote(thong_tin.password),
        secure=True,
    )


async def tai_anh_len_cloudinary(noi_dung: bytes, thu_muc: str) -> AnhCloudinary:
    _cau_hinh_cloudinary()
    try:
        ket_qua = await run_in_threadpool(
            cloudinary.uploader.upload,
            BytesIO(noi_dung),
            folder=thu_muc,
            resource_type="image",
        )
    except (CloudinaryError, RequestException) as exc:
        raise HTTPException(
            status_code=502, detail="Không thể tải ảnh lên Cloudinary."
        ) from exc

    url = ket_qua.get("secure_url")
    public_id = ket_qua.get("public_id")
    if not isinstance(url, str) or not isinstance(public_id, str):
        raise HTTPException(
            status_code=502, detail="Cloudinary không trả về thông tin ảnh hợp lệ."
        )
    return AnhCloudinary(url=url, public_id=public_id)


async def tai_tep_len_cloudinary(
    noi_dung: bytes, thu_muc: str, ten_tep: str
) -> TepCloudinary:
    _cau_hinh_cloudinary()
    try:
        ket_qua = await run_in_threadpool(
            cloudinary.uploader.upload,
            BytesIO(noi_dung),
            folder=thu_muc,
            resource_type="auto",
            filename_override=ten_tep,
        )
    except (CloudinaryError, RequestException) as exc:
        raise HTTPException(
            status_code=502, detail="Không thể tải tệp lên Cloudinary."
        ) from exc

    url = ket_qua.get("secure_url")
    public_id = ket_qua.get("public_id")
    resource_type = ket_qua.get("resource_type")
    if (
        not isinstance(url, str)
        or not isinstance(public_id, str)
        or resource_type not in {"image", "raw"}
    ):
        raise HTTPException(
            status_code=502, detail="Cloudinary không trả về thông tin tệp hợp lệ."
        )
    return TepCloudinary(
        url=url, public_id=public_id, resource_type=resource_type
    )


async def xoa_tep_cloudinary(tep: TepCloudinary) -> None:
    _cau_hinh_cloudinary()
    try:
        await run_in_threadpool(
            cloudinary.uploader.destroy,
            tep.public_id,
            resource_type=tep.resource_type,
            invalidate=True,
        )
    except (CloudinaryError, RequestException):
        logger.exception(
            "Không thể dọn tệp Cloudinary sau khi cập nhật database: %s",
            tep.public_id,
        )


async def xoa_anh_cloudinary(public_ids: list[str]) -> None:
    _cau_hinh_cloudinary()
    for public_id in public_ids:
        try:
            await run_in_threadpool(
                cloudinary.uploader.destroy,
                public_id,
                resource_type="image",
                invalidate=True,
            )
        except (CloudinaryError, RequestException):
            logger.exception(
                "Không thể dọn ảnh Cloudinary sau khi cập nhật database: %s",
                public_id,
            )
