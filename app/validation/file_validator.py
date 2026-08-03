# ¿El archivo existe?

# Valida:

# existencia
# extensión
# archivo vacío
from pathlib import Path

from app.exceptions.validation_exception import (
    ValidationException
)


VALID_EXTENSIONS = [
    ".xlsx",
    ".xls"
]


def validate_excel_file(
    file_path
):

    path = Path(
        file_path
    )

    if not path.exists():

        raise ValidationException(
            f"Archivo no encontrado: {file_path}"
        )

    if path.suffix not in VALID_EXTENSIONS:

        raise ValidationException(
            "Formato inválido"
        )

    if path.stat().st_size == 0:

        raise ValidationException(
            "Archivo vacío"
        )