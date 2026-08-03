from datetime import datetime, timedelta
from pathlib import Path


MAX_DATASET_AGE_DAYS = 30


def is_dataset_fresh(
    path,
    max_age_days=MAX_DATASET_AGE_DAYS
):

    file_path = Path(path)

    if not file_path.exists():
        return False

    modified_at = datetime.fromtimestamp(
        file_path.stat().st_mtime
    )

    max_age = timedelta(
        days=max_age_days
    )

    return datetime.now() - modified_at <= max_age