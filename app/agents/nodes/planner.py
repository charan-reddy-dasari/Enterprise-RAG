from app.agents.state import AgentState
from langchain_groq import ChatGroq
from app.config import Settings
import logfire

llm = ChatGroq(model=Settings.GROQ_MODEL_NAME, api_key=Settings.GROQ_API_KEY)

def planner_node(state : AgentState):
    history = ""

    message_history = state['messages'][0:-1]
    for message in message_history:
        role = "User" if message['role'] == 'user' else "Assistant"
        history += f"{role} : {message['content']}\n"

    user_message = state['messages'][-1]['content'] if state['messages'] else ""

    prompt = f'''
        You are a intelligent Assitance planner
        Analyze the complete chat history and latest chat history

        CONVERSATION HISTORY : {history}

        LATEST MESSAGE : {user_message}


        TASK:

        Task:
        1. If the latest message is a greeting (hi, hello) or a question that can be answered using ONLY the conversation history above (e.g., "what is my name"), respond with 'CONVERSATIONAL'.
        2. If it is a technical question about Kubernetes, Intel, or Networking that requires fresh documentation, output a refined search query.
        
        Output ONLY 'CONVERSATIONAL' or the search query.
    '''

    with logfire.span("Planner Decision"):
        decision = llm.invoke(prompt).content.strip()
        logfire.info(f"Intent indentified {decision}")

        if decision == 'CONVERSATIONAL':
            return {
                "current_query" : "CONVERSATIONAL",
                "plan" : ["Intent : conversational/memory", "Retrieval : skipped"],
                "status" : "Handling Conversational (using memory...)"
            }
        return {
            'current_query' : f"{decision}",
            'plan' : ['Intent : technical query', f"search term : {decision}" ],
            'status': f"Technical search needed. Search query : {decision}"
        }