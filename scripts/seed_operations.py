import os
import sys
from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database import Base, SessionLocal, engine
import app.models  # noqa: F401
from app.services.operations_seed import seed_operations_sample_data


def main():
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        counts = seed_operations_sample_data(db)
        print(f"Operations sample data seed result: {counts}")


if __name__ == "__main__":
    main()
