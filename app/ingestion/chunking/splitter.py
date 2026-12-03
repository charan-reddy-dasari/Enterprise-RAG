from langchain_text_splitters import RecursiveCharacterTextSplitter
import logfire


def chunk_text(text:str , chunk_size : int = 1500) -> list[str]:
    """ this method chunk the text into chunks of size 1500"""

    with logfire.span("chunking text"):
        if not text.strip():
            return []
        splitter = RecursiveCharacterTextSplitter(
            chunk_size = chunk_size,
            chunk_overlap = 200
        )

        chunks = splitter.split_text(text)

        logfire.info(f"done chunking, total chunks : {len(chunks)}")

        return chunks

        
