from typing import TypedDict, List, Annotated
import operator

class AgentState(TypedDict):
    '''state the carries the information across the nodes in our RAG application'''
    messages : Annotated[List[dict], operator.add]
    current_query : str
    documents : List[str]
    plan : List[str]
    status : str
    final_answer : str