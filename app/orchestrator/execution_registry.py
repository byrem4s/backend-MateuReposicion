#  guarda:
#  ejecuciones, timestamps y estados
from app.db.repositories.execution_repository import (
    create_execution_log
)


def save_execution_log(
    status,
    message
):

    create_execution_log(

        status=status,

        message=message
    )