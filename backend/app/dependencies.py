from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session as UnitOfWork

from .db import Session


def session():
    with Session.begin() as s:
        yield s


DB = Annotated[UnitOfWork, Depends(session, scope="function")]


def get(s, model, key):
    obj = s.get(model, key)
    if obj is None:
        raise HTTPException(404, "Record not found")
    return obj
