from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from ung_dung.loi.cau_hinh import cau_hinh


def _url_tuong_thich_asyncpg(duong_dan: str) -> URL:
    url_csdl = make_url(duong_dan)
    if url_csdl.drivername == "postgresql+asyncpg":
        # asyncpg does not support PostgreSQL's channel_binding connection option.
        url_csdl = url_csdl.difference_update_query(["channel_binding"])
    return url_csdl


url_csdl = _url_tuong_thich_asyncpg(cau_hinh.duong_dan_csdl)

engine = create_async_engine(
    url_csdl,
    echo=False,  # Đổi thành True nếu muốn xem câu SQL thực thi
    pool_pre_ping=True,
)

PhienLamViec = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


class CoSoMoHinh(DeclarativeBase):
    """Lớp cơ sở cho mọi model SQLAlchemy."""

    pass


async def lay_phien_csdl():
    """
    Dependency cấp một phiên làm việc (session) CSDL cho mỗi request.
    Session tự động đóng sau khi request kết thúc.
    """
    async with PhienLamViec() as phien:
        try:
            yield phien
        finally:
            await phien.close()
