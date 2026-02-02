#!/usr/bin/env python3
"""Initialize Scenery database tables.

Run after setup_db.py to create the schema.
"""

from scenery.db import Base, get_scenery_engine


def main() -> None:
    """Create all tables in the database."""
    engine = get_scenery_engine()

    print("Creating tables...")
    Base.metadata.create_all(engine)
    print("Tables created successfully!")

    # List created tables
    print("\nCreated tables:")
    for table in Base.metadata.tables:
        print(f"  - {table}")


if __name__ == "__main__":
    main()
