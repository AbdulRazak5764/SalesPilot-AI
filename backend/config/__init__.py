import pymysql

pymysql.install_as_MySQLdb()

try:
    from .celery import app as celery_app  # noqa: F401
    __all__ = ("celery_app",)
except ImportError:
    __all__ = ()
