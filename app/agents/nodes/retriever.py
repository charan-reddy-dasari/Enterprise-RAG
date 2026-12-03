import logfire
from app.services.retrieval.context_retriever import enterprise_knowledge_retriever
from app.services.retrieval.reranking import rerank_documents
from app.agents.state import AgentState



def retriever_node(state : AgentState):

    '''The Retriever node fetches relevant documents from the knowledge base using 
    cosine similarity search and reranks the retrieved documents based on their 
    relevance to the user query.'''

    query = state['current_query']

    with logfire.span("knowledge retrieval"):
        logfire.info("fetching top k docs from Qdrant")
        documents = enterprise_knowledge_retriever(query)
        logfire.info("top k docs fetched from Qdrant")

        content_docs = [doc['content'] for doc in documents]

        logfire.info("reranking the retrieved docs using flashrank")

        reranked_docs = rerank_documents(query, content_docs)

        logfire.info("reranking of retrieved docs using flashrank is completed")

        formated_docs = [f'CONTENT : {doc}' for doc in reranked_docs]


    return {
        'documents' : formated_docs,
        'status' : 'found techincal context',
        'plan' : state['plan'] + ['context retrieved']
    }


