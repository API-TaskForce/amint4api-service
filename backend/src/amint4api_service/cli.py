"""Commands of the service: api, worker, migrate, create-admin and import-runs."""

import argparse
import getpass
import os
import sys
from pathlib import Path

from . import migrations_folder
from .settings import get_settings


def migrate() -> None:
    from alembic import command
    from alembic.config import Config

    from .catalogue.service import complete_old_versions
    from .db import new_session

    config = Config()
    config.set_main_option("script_location", migrations_folder())
    config.set_main_option("sqlalchemy.url", get_settings().database_url.replace("%", "%%"))
    command.upgrade(config, "head")
    with new_session() as db:
        complete_old_versions(db)
        db.commit()


def api(host: str, port: int) -> None:
    import uvicorn

    uvicorn.run("amint4api_service.main:create_app", factory=True, host=host, port=port)


def create_admin(username: str, email: str) -> None:
    """The password comes from A4A_ADMIN_PASSWORD, or is asked. Never from the arguments, which others can see."""
    from pydantic import ValidationError

    from .accounts.schemas import Registration
    from .accounts.service import save
    from .db import new_session
    from .errors import ApiError
    from .models import User
    from .security import hash_password

    password = os.environ.get("A4A_ADMIN_PASSWORD") or getpass.getpass("Password (10 characters or more): ")
    try:
        data = Registration(username=username, email=email, password=password)
        with new_session() as db:
            save(
                db, User(username=data.username, email=data.email, role="admin", password_hash=hash_password(password))
            )
            db.commit()
    except ValidationError as exc:
        sys.exit("\n".join(f"{e['loc'][0]}: {e['msg']}" for e in exc.errors()))
    except ApiError as exc:
        sys.exit(exc.detail)
    print(f"Administrator created: {username}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="amint4api-service", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("api", help="start the API")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8080)
    commands.add_parser("worker", help="run the extractions")
    commands.add_parser("migrate", help="create or update the tables")
    admin = commands.add_parser("create-admin", help="create an administrator")
    admin.add_argument("--username", required=True)
    admin.add_argument("--email", required=True)
    runs = commands.add_parser("import-runs", help="put runs of the pipeline in the catalogue of a user")
    runs.add_argument("folder", type=Path)
    runs.add_argument("--owner", required=True)
    runs.add_argument("--pipeline", action="append", default=[], help="only the runs of this version. Can be repeated")
    runs.add_argument("--collections", type=Path, help="JSON with the collections, such as examples/jcis2027.json")
    runs.add_argument("--public", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "api":
        api(args.host, args.port)
    elif args.command == "worker":
        from .worker import run

        run()
    elif args.command == "import-runs":
        from .import_runs import import_runs

        import_runs(args.folder, args.owner, args.collections, args.public, args.pipeline)
    elif args.command == "migrate":
        migrate()
    else:
        create_admin(args.username, args.email)
