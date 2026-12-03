import os
import sys
import uuid
import json
import logfire
from typing import Tuple

from qdrant_client import QdrantClient
from qdrant_client.http import models

from app.config import Settings
from app.ingestion.chunking.splitter import chunk_text
from app.ingestion.loaders.html import parse_html
from app.ingestion.loaders.office import parse_office
from app.ingestion.loaders.pdf import parse_pdf
from app.ingestion.loaders.text import parse_text

from app.services.retrieval.embedding import embed_texts, get_embedding_dimensions

logfire.configure(service_name="Production RAG Application")

PROCESSED_DIR = "processed_data"

qdrant_client = QdrantClient(
    url = Settings.QDRANT_CLUSTER_ENDPOINT,
    api_key=Settings.QDRANT_API_KEY
)

def save_processed_docs_locally(data : dict, source_type: str, file_name=str):
    """ store the processed docs in local persistant directory """
    folder = os.path.join(PROCESSED_DIR, source_type)
    os.makedirs(folder, exist_ok=True)
    dest = os.path.join(folder, file_name)
    with open(dest, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=True, indent=True)
    return dest


def process_file(file_path : str, file_name: str, source_type: str):
    '''take the file and process the data and return processed data
    processed_data =
        {
            "data",
            "source_type",
            "file_name"
        }


        parse -> chunks -> embeddings -> qdrant
    '''

    with logfire.span("processing data", file_name =file_name):
        try:

            # parsing the document
            ext = file_path.rsplit(".", 1)[-1]
            if ext == 'pdf':
                text = parse_pdf(file_path)
            elif ext == 'html':
                text = parse_html(file_path)
            elif ext == 'txt':
                text = parse_text(file_path)
            elif ext in ('docx', 'pptx'):
                text = parse_office(file_path)
            else:
                logfire.warning("unsuppoted file type skipping")
                return
            if not text or not text.strip():
                logfire.warning("document is empty or parsing tools cannot parse the doc")
                return

            # chunking the text

            chunks = chunk_text(text)

            if not chunks:
                return

            processed_data = {
                "file_name" : file_name,
                "source_type" : source_type,
                "chunks" : chunks
            }

            # store locally

            local_dir = save_processed_docs_locally(processed_data, source_type, file_name)
            logfire.info(f"saved data locally at {local_dir}")

            #embeddings

            with logfire.span("vectorizing and indexing"):
                chunk_embeddings = embed_texts(chunks)
                points = [
                    models.PointStruct(
                        id = str(uuid.uuid4()),
                        vector = vector,
                        payload={
                            "text" : chunk,
                            "source" : file_name,
                            "source_type" : source_type
                        }
                    ) for chunk, vector in zip(chunks, chunk_embeddings)
                ]

                qdrant_client.upsert(
                    collection_name=Settings.QDRANT_COLLECTION_NAME,
                    points=points
                )
                logfire.info(f"indexd {len(points)} points to Qdrant from file : {file_name}")

        except Exception as e:
            logfire.error(f"failed to procces {file_name} : {e}")
            raise e
        


def process_directory(dir_path : str, source_type: str):
    """process entire directory"""

    with logfire.span("Scanning Directory", dir_path = dir_path):
        files = [file for file in os.listdir(dir_path) if os.path.isfile(os.path.join(dir_path, file))]
        logfire.info(f"found {len(files)} in {dir_path} directory")
        for file in files:
            file_path = os.path.join(dir_path, file)
            process_file(file_path, file, source_type)




def main_data_ingestion(base_dir : str, explicit_source_type : str = None, wipe: bool = False):

    with logfire.span("Main Ingestion Pipeline started..."):

        embedding_dimension = get_embedding_dimensions()
        if not qdrant_client.collection_exists(Settings.QDRANT_COLLECTION_NAME):
            qdrant_client.create_collection(
                collection_name=Settings.QDRANT_COLLECTION_NAME,
                vectors_config= models.VectorParams(
                    size=embedding_dimension,
                    distance=models.Distance.COSINE
                )
            )

            logfire.info(f"COLLECTION WITH NAME : {Settings.QDRANT_COLLECTION_NAME} CREATED with DIM : {embedding_dimension} and distance : COSINE")

        sub_dirs = [
            d for d in os.listdir(base_dir)
            if os.path.isdir(os.path.join(base_dir, d))
        ]

        if not sub_dirs:
            if explicit_source_type:
                source_type = explicit_source_type
            else:
                base_name = os.path.basename(os.path.normpath(base_dir)).lower()
                source_type = (
                    "true" if "true" in base_name
                    else "noisy" if "noisy" in base_name
                    else "general" 
                )
            logfire.info(f"No sub directories found processing {base_dir} as {source_type}")
            process_directory(dir_path=base_dir, source_type=source_type)
        else:
            for sub_dir in sub_dirs:
                source_type = (
                    "true" if "true" in sub_dirs.lower()
                    else "noisy" if "noisy" in sub_dirs.lower()
                    else "general"
                )

                process_directory(dir_path=os.path.join(base_dir, sub_dir), source_type=source_type)



if __name__ == "__main__":
    clean_args = [i for i in sys.argv if i != "--wipe"]

    target_dir = clean_args[1]
    explicit_source_type = clean_args[2]

    if not os.path.exists(target_dir):
        print(f"path not exists, give correct directory")
        sys.exit(1)

    main_data_ingestion(base_dir=target_dir, explicit_source_type=explicit_source_type)
    logfire.info("Ingestion process completed")