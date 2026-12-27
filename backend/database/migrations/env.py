from alembic import context

from backend.database.db import Base, engine
from backend.models import tables  # noqa: F401  (registers the tables)

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
