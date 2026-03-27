import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.schemas.user import UserCreate, UserResponse

router = APIRouter(prefix="/users", tags=["users"])


@router.post("/", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate, db: Session = Depends(get_db)):
    user = User(display_name=payload.display_name, role=payload.role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.get("/", response_model=list[UserResponse])
def list_users(db: Session = Depends(get_db)):
    return db.query(User).order_by(User.created_at).all()


@router.get("/{user_id}", response_model=UserResponse)
def get_user(user_id: uuid.UUID, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.get("/{user_id}/view/{target_user_id}")
def view_target_user(
    user_id: uuid.UUID,
    target_user_id: uuid.UUID,
    db: Session = Depends(get_db),
):
    """Parent read-only view of another user's collection and wishlist."""
    requesting_user = db.query(User).filter(User.id == user_id).first()
    if not requesting_user:
        raise HTTPException(status_code=404, detail="Requesting user not found")

    if requesting_user.role != "parent":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only parent profiles can view other users' data",
        )

    target_user = db.query(User).filter(User.id == target_user_id).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="Target user not found")

    return {
        "user": UserResponse.model_validate(target_user).model_dump(),
        "collection": [],
        "wishlist": [],
    }
