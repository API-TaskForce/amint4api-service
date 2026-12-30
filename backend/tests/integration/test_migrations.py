from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect

from amint4api_service import migrations_folder
from amint4api_service.models import Base


def test_up_down_and_up_again(empty_database):
    url = empty_database()
    config = Config()
    config.set_main_option("script_location", migrations_folder())
    config.set_main_option("sqlalchemy.url", url)
    engine = create_engine(url)
    command.upgrade(config, "head")
    with engine.connect() as connection:  # the tables are those of the code
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []
    command.downgrade(config, "base")
    assert inspect(engine).get_table_names() == ["alembic_version"]
    command.upgrade(config, "head")
    engine.dispose()
