from alembic import context
from app.db import Row, engine

with engine.connect() as conn:
    context.configure(connection=conn, target_metadata=Row.metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()
