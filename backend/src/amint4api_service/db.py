"""Connection to PostgreSQL. Each request is one transaction."""

from collections.abc import Iterator
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from .settings import get_settings


@lru_cache
def get_engine() -> Engine:
    return create_engine(get_settings().database_url, pool_pre_ping=True)


def new_session() -> Session:
    return sessionmaker(get_engine(), expire_on_commit=False)()


def _transaction() -> Iterator[Session]:
    with new_session() as db:
        yield db
        db.commit()  # not reached if the request failed: closing it rolls back


# `function`: it is committed before the answer is sent. By default it would be after, and a client could
# get a 201 for something that was not saved.
Db = Annotated[Session, Depends(_transaction, scope="function")]
