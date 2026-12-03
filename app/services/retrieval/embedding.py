import time
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from app.config import Settings
import logfire

BATCH_SIZE = 50
_GEMINI_DIM = 3072
_FALLBACK_DIM = 768 # all-mpnet-base-v2

_active_model = None
_model_type : str | None = None


def _probe_gemini():
    """ checking whether gemini embedding model is working or not"""
    try:
        embedding_model = GoogleGenerativeAIEmbeddings(
            model="models/gemini-embedding-2-preview",
            api_key= Settings.GEMINI_API_KEY
        )

        embedding_model.embed_query("probe")

        logfire.info("gemini model is wokring fine")

        return None

    except Exception as e:
        logfire.warning(f"gemini model is not responding {e}")

        return None


def load_fallback():
    from sentence_transformers import SentenceTransformer
    logfire.info("loading sentence transformer fallback model (all-mpnet-base-v2), 768 dim")

    return SentenceTransformer("all-mpnet-base-v2")


def _init():
    global _active_model, _model_type

    gemini = _probe_gemini()

    if gemini:
        _active_model = gemini
        _model_type = "gemini"
    else:
        _active_model = load_fallback()
        _model_type = "fallback"

    return _model_type


def get_embedding_dimensions() -> int:

    _model_type = _init()

    return _GEMINI_DIM if _model_type == "gemini" else _FALLBACK_DIM 


def embed_batch(batch : list[str])->list[list[float]]:
    if _model_type == 'gemini':
        for i in range(4):
            try:
                return _active_model.embed_documents(batch)
            except Exception as e:
                error = str(e).lower()

                is_rate_limit = any(x in error for x in ('429', "rate", "quota", "resource_exhausted"))

                if is_rate_limit and i < 3:
                    wait = 2 ** i
                    logfire.warning(f"gemini rate limit hit {wait} sec")
                    time.sleep(wait)
                else:
                    logfire.error(f"gemini embeddings failed {e}")
                    raise

        raise RuntimeError("Gemini rate limit persisted over 4 attempts")
    else:
        return _active_model.encode(batch, show_progress_bar = False).tolist()



def embed_texts(texts : list[str])->list[list[float]]:
    _init()
    text_embeddings = []

    for i in range(0, len(texts), BATCH_SIZE):
        batch = texts[i:i+BATCH_SIZE]
        batch_embeddings = embed_batch(batch)
        with logfire.span(f"batch embeddings for batch {(i/BATCH_SIZE)+1} model : {_model_type},  size: {len(batch)}"):
            text_embeddings.extend(batch_embeddings)

    return text_embeddings


def embed_query(query : str)-> list[float]:
    logfire.info("Query embedding")
    _init()

    if _model_type == 'gemini':
        return _active_model.embed_query(query)

    return _active_model.encode([query])[0].tolist()








