from pathlib import Path

import pandas as pd


OUTPUT_FOLDER = "outputs"


def export_excel(
    rows,
    file_name
):

    Path(
        OUTPUT_FOLDER
    ).mkdir(
        parents=True,
        exist_ok=True
    )

    dataframe = pd.DataFrame(
        rows
    )

    output_path = (
        f"{OUTPUT_FOLDER}/{file_name}"
    )

    dataframe.to_excel(

        output_path,

        index=False
    )

    return output_path