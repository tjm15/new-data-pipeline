import sys
from tpa_ingest.database import create_db_and_tables, engine
from sqlalchemy import text

def verify():
    print("Attempting to connect to database...")
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1"))
            print(f"Connection successful: {result.scalar()}")
            
            # Check for extensions
            result = conn.execute(text("SELECT extname FROM pg_extension"))
            extensions = [row[0] for row in result]
            print(f"Installed extensions: {extensions}")
            if "vector" not in extensions:
                print("WARNING: 'vector' extension not found!")
            if "postgis" not in extensions:
                print("WARNING: 'postgis' extension not found!")

    except Exception as e:
        print(f"Connection failed: {e}")
        sys.exit(1)

    print("Creating tables...")
    try:
        create_db_and_tables()
        print("Tables created successfully.")
    except Exception as e:
        print(f"Table creation failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    verify()
