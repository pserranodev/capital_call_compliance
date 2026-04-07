"""
Database initialization script.
Executes the schema.sql file to create tables in PostgreSQL.
"""
import os
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

# Load environment variables
load_dotenv()



def init_database(*, database_url: str, schema_path: str):
    """
    Initialize the database by executing the schema.sql file.
    Creates all tables, indexes, and constraints.
    """
    # Create SQLAlchemy engine
    engine = create_engine(database_url, echo=True)
    
    with open(schema_path, 'r') as f:
        schema_sql = f.read()
    
    # Execute schema SQL
    with engine.connect() as connection:
        # Split by semicolon to execute multiple statements
        statements = [stmt.strip() for stmt in schema_sql.split(';') if stmt.strip()]
        
        for statement in statements:
            connection.execute(text(statement))
        
        connection.commit()
    
    print("✓ Database schema initialized successfully")
    engine.dispose()

if __name__ == '__main__': 
    init_database(
        database_url=os.getenv('POSTGRESQL_DATABASE_URL'),
        schema_path=os.getenv('POSTGRESQL_SCHEMA_PATH')
    )
