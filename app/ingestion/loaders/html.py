from bs4 import BeautifulSoup
import logfire

def parse_html(file_path:str):
    """
    Parses an HTML file and extracts the text content.

    Args:
        file_path (str): The path to the HTML file.
    """

    with logfire.span(" HTML parsing", filename = file_path):
        try:
            with open(file_path, 'r', encoding='utf-8', errors=None) as f:
                content = f.read()

                soup = BeautifulSoup(content, "html.parser")

                for tag in soup.find_all(['script', 'style', 'meta', 'noscript']):
                    tag.decompose()

                text = soup.get_text(separator="\n")

                lines = [line.strip() for line in text.splitlines()]

                chunks = [sentence.strip() for line in lines for sentence in line.split("  ")]

                return "\n".join(chunk for chunk in chunks if chunk)
        except Exception as e:
            logfire.warning(f"HTML parsing failed : {e}")
            raise e
