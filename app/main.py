from fastapi import FastAPI
from app.database import engine,get_db


app = FastAPI()

@app.get("/")
def home ():
    return {"POSTGRES AI Discovery"}