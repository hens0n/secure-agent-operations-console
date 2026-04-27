from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session, sessionmaker

from soc.store.models import Session as DbSession
from soc.store.models import User

COOKIE_NAME = "soc_session"


def get_session_factory(request: Request) -> sessionmaker[Session]:
    factory: sessionmaker[Session] = request.app.state.session_factory
    return factory


def _open_db(factory: sessionmaker[Session]) -> Session:
    return factory()


def get_current_user(
    request: Request,
    factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
) -> User:
    """Resolve the user identified by the session cookie. 401 if absent or invalid."""
    session_id = request.cookies.get(COOKIE_NAME)
    if not session_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="No session")
    db = _open_db(factory)
    try:
        sess = db.get(DbSession, session_id)
        if sess is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session")
        user = db.get(User, sess.user_id)
        if user is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session")
        return user
    finally:
        db.close()


def require_role(required: str) -> Callable[..., User]:
    """FastAPI dependency factory enforcing a single role.

    On mismatch, raises 403 *and* writes a policy_event(role_violation)
    row that records the actor's user id, the requested role, and the
    request method+path.
    """

    def _dep(
        request: Request,
        user: Annotated[User, Depends(get_current_user)],
        factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
    ) -> User:
        if user.role != required:
            from soc.store.models import PolicyEvent

            db = factory()
            try:
                db.add(
                    PolicyEvent(
                        kind="role_violation",
                        detail_json={
                            "required_role": required,
                            "actor_role": user.role,
                            "method": request.method,
                            "path": str(request.url.path),
                        },
                        actor_user_id=user.id,
                        actor_role=user.role,
                    )
                )
                db.commit()
            finally:
                db.close()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"This action requires role={required}; current role={user.role}",
            )
        return user

    return _dep


def set_session_cookie(response: Response, session_id: str) -> None:
    """Write the session cookie. HttpOnly + Lax for demo; not Secure in dev."""
    response.set_cookie(
        key=COOKIE_NAME,
        value=session_id,
        httponly=True,
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/")
