import logfire

def parse_text(filepath):

    """ parsing text document"""

    with logfire.span("Text file processing"):

        try:
            with open(filepath, 'r', encoding="utf-8", errors=None) as f:
                return f.read()

            logfire.info("Text file extracted successfully")
        except Exception as e:
            logfire.warning(f"Text fileextraction is failed {e}")
            raise e