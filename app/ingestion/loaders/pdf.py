import logfire
from pypdf import PdfReader

def parse_pdf(filepath:str):
    """parse pdf"""

    with logfire.span("PDF parsing"):
        try:
            reader = PdfReader(filepath)
            totalpages = len(reader.pages)
            logfire.info(f"pdf has {totalpages} pages")

            full_text = []
            blank_pages = []

            for i, page in enumerate(reader.pages):
                text = page.extract_text() or ""
                if text.strip():
                    full_text.append(text.strip())
                else:
                    blank_pages.append(i+1)

            if blank_pages:
                logfire.info("pypdf returned blank pages so retrying with pyplumber")
                try:
                    import pdfplumber
                    with pdfplumber.open(filepath) as pdf:
                        for page_num in blank_pages:
                            page = pdf.page[page_num-1]
                            fall_back_text = page.extract() or ""
                            if fall_back_text.strip():
                                full_text.append(fall_back_text)
                                logfire.info("blank pages got text in pdfplumber")
                            else:
                                logfire.warning("pdfplumber also processed some blank pages")
                except Exception as e:
                    logfire.warning("pdfplumber processing failed")


            full_data = "\n".join([line for line in full_text])

            if not full_data.strip():
                logfire.warning("pdfs are empty")
            else:
                logfire.info("data successfully extracted from pdfs")

            return full_data

        except Exception as e:
            logfire.warning(f"pdf extraction failed: {e}")
            raise e


                    


