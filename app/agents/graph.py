from langgraph.graph import START, END, StateGraph
from langgraph.checkpoint.memory import MemorySaver
from app.agents.nodes.planner import planner_node
from app.agents.nodes.responder import generate_node
from app.agents.nodes.retriever import retriever_node
from app.agents.state import AgentState
import logfire

workflow = StateGraph(AgentState)

def graph_router(state : AgentState)->str:
    decision = state['current_query']
    if(decision == 'CONVERSATIONAL'):
        return 'responder'
    else:
        return 'retriever'


workflow.add_node("planner", planner_node)
workflow.add_node("responder", generate_node)
workflow.add_node("retriever", retriever_node)


workflow.add_edge(START, "planner")
workflow.add_conditional_edges('planner', graph_router, {'responder' : 'responder' , 'retriever' : "retriever"})
workflow.add_edge('retriever', 'responder')
workflow.add_edge("responder", END)


checkpointer = MemorySaver()


rag_agent = workflow.compile(checkpointer=checkpointer)