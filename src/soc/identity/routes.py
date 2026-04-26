from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session, sessionmaker

from soc.identity.session import (
    clear_session_cookie,
    get_current_user,
    get_session_factory,
    set_session_cookie,
)
from soc.store.models import Session as DbSession
from soc.store.models import User

router = APIRouter(prefix="/api/identity", tags=["identity"])


class UserOut(BaseModel):
    id: str
    username: str
    role: str
    display_name: str


class ActAsRequest(BaseModel):
    username: str


@router.get("/users", response_model=list[UserOut])
def list_users(
    factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
) -> list[UserOut]:
    db = factory()
    try:
        rows = db.query(User).order_by(User.username).all()
        return [
            UserOut(id=u.id, username=u.username, role=u.role, display_name=u.display_name)
            for u in rows
        ]
    finally:
        db.close()


@router.get("/me", response_model=UserOut)
def me(user: Annotated[User, Depends(get_current_user)]) -> UserOut:
    return UserOut(id=user.id, username=user.username, role=user.role, display_name=user.display_name)


@router.post("/act-as", response_model=UserOut)
def act_as(
    response: Response,
    payload: Annotated[ActAsRequest, Body()],
    factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
) -> UserOut:
    db = factory()
    try:
        user = db.query(User).filter(User.username == payload.username).one_or_none()
        if user is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="No such user")
        sess = DbSession(user_id=user.id)
        db.add(sess)
        db.commit()
        db.refresh(sess)
        set_session_cookie(response, sess.id)
        return UserOut(id=user.id, username=user.username, role=user.role, display_name=user.display_name)
    finally:
        db.close()


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> Response:
    clear_session_cookie(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response
