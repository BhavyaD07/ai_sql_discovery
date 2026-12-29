import os 
from sqlalchemy.orm import sessionmaker,declarative_base
from sqlalchemy import create_engine
from dotenv import load_dotenv

load_dotenv()
db_url = os.getenv("db_url")

if not db_url :
    raise ValueError("db_url not matched")

engine = create_engine(db_url)

SessionLocal = sessionmaker(autoflush=False,autocommit = False,bind = engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()