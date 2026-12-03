import logfire
from flashrank import Ranker, RerankRequest
import time


_ranker = None

def get_reranker()->Ranker:

    global _ranker
    if not _ranker:
        logfire.info("reranker is not loaded yet, loading now TinyBERT")
        try:
            _ranker = Ranker(cache_dir='tmp/flashrank')
        except Exception as e:
            logfire.info("failed to load flashranker")
    return _ranker

def rerank_documents(query: str, documents : list[str], top_n : int = 5)->list[str]:

    if not documents:
        return []
    try:

        reranker = get_reranker()

        logfire.info(f"reranking started, dcouments of length {len(documents)}")

        start = time.time()
        passages = []

        # flash reranker expects a list of dictionaries of keys id and text
        for i,doc in enumerate(documents):
            passages.append({
                'id' : i,
                'text' : doc
            })

        request = RerankRequest(query=query, passages=passages)
        results = reranker.rerank(request=request)

        reranked_docs = []

        for res in results[:top_n]:
            reranked_docs.append(res['text'])

        duration = time.time()-start
        top_score = results[0]['score'] if results else 'N/A'

        logfire.info(f"reranking completed total time taken : {duration}")
        logfire.info(f"top semantic score of document is {top_score}")

        return reranked_docs

    except Exception as e:
        logfire.error(f"failed to rerank the document {e}")
