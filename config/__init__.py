import pymysql
from django.db.backends.base.base import BaseDatabaseWrapper

pymysql.install_as_MySQLdb()

# MySQL 8.0 version check bypass
BaseDatabaseWrapper.check_database_version_supported = lambda self: None