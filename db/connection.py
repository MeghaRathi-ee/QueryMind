from sqlalchemy import create_engine
from dotenv import load_dotenv
import os

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://localhost/nl2sql_db")

engine = create_engine(DATABASE_URL)

def get_engine():
    return engine