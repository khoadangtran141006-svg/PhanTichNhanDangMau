from typing import List

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session as DBSession

from app.database import get_db
from app.models import Session
from app.schemas import SessionListItem, SessionOut
from app.services.runtime import RuntimeManager, get_runtime_manager

router = APIRouter(prefix="/sessions", tags=["Sessions"])


def get_session_or_404(db: DBSession, session_id: int) -> Session:
    session = db.get(Session, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail=f"Session #{session_id} not found")
    return session


@router.post("", response_model=SessionOut, status_code=status.HTTP_201_CREATED,
             summary="Tạo phiên nhận diện điện thoại mới")
def create_session(db: DBSession = Depends(get_db), manager: RuntimeManager = Depends(get_runtime_manager)):
    session = Session(status="ACTIVE", started_at=manager.now_dt())
    db.add(session)
    db.commit()
    db.refresh(session)
    manager.get_or_create(session.id)
    return session


@router.get("", response_model=List[SessionListItem], summary="Danh sách phiên mới nhất trước")
def list_sessions(db: DBSession = Depends(get_db)):
    return db.scalars(select(Session).order_by(Session.started_at.desc(), Session.id.desc())).all()


@router.post("/{session_id}/end", response_model=SessionOut, summary="Kết thúc phiên")
def end_session(session_id: int, db: DBSession = Depends(get_db), manager: RuntimeManager = Depends(get_runtime_manager)):
    session = get_session_or_404(db, session_id)
    if session.status == "ENDED":
        raise HTTPException(status_code=409, detail="Session has already ended")
    session.status = "ENDED"
    session.ended_at = manager.now_dt()
    db.commit()
    db.refresh(session)
    manager.drop(session_id)
    return session


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Xóa phiên")
def delete_session(session_id: int, db: DBSession = Depends(get_db), manager: RuntimeManager = Depends(get_runtime_manager)):
    session = get_session_or_404(db, session_id)
    db.delete(session)
    db.commit()
    manager.drop(session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
