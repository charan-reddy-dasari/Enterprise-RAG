import logfire
from unstructured.partition.auto import partition

def parse_office(file_path : str):
    """ 
    Parse microsoft documents like ppt, word docs unlike pdf
    """

    with logfire.span("Office parsing", filename = file_path):
        try:
            data = partition(filename=file_path)
            clean_data = "\n".join([str(word) for word in data])

            if not clean_data:
                logfire.warning("Unstructured doc is empty")
            else:
                logfire.info("Unstructured data parsed successfully")

            return clean_data

        except Exception as e:
            logfire.warning("Unstructured file parsing is failed")