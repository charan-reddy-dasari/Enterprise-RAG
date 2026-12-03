from app.config import Settings
from app.agents.graph import rag_agent
from fastapi import FastAPI, Response
import os
from pydantic import BaseModel
from typing import Optional
import logfire
from dotenv import load_dotenv

load_dotenv()
logfire.configure(token=os.getenv('LOGFIRE_TOKEN'))


app = FastAPI(title="Production Grade RAG Application")

class QueryRequest(BaseModel):
    q : str
    thread_id : Optional[str] = "default_user"


@app.get("/")
def home():
    return {"message" : "Welcome to Production Grade RAG"}

@app.get("/graph")
def graph():
    try:
        png = rag_agent.get_graph().draw_mermaid_png()
        return Response(content=png, media_type='image/png')
    except Exception as e:
        return {"error" : "couldn't find the image of the graph"}



@app.post("/query")
def query(request : QueryRequest):

    with logfire.span("Query processing Started..."):
        q = request.q

        initial_state = {
                "messages" : [{'role' : 'user' , 'content' : q}],
                "current_query" : q,
                "documents" : [],
                'plan' : ['start'],
                'status' : "Initializing Graph",
                'final_answer' : ""
            }

        logfire.info("Initial State ready.. ")

        config = {'configurable' : {'thread_id' : request.thread_id}}

        try:

            llm_output = rag_agent.invoke(initial_state, config=config)

            logfire.info("LLM responsed, It returns the final state of the graph")

            result = {
                'question' : q,
                'thought_process' : llm_output['plan'],
                'answer' : llm_output['final_answer'],
                'status': llm_output['status'],
                'sources' : llm_output.get('documents', [])
            }

            logfire.info("final result given to user")

            return result
        except Exception as e:
            logfire.error("Backend Execution failed")
            raise e

            return {
                'question' : q,
                'thought_process' : "failed due to internal error",
                'answer' : 'I apoligize, I encounterd an internal error.',
                'status': 'error',
                'sources' : []
            }


