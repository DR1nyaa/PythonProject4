from fastapi import Depends, HTTPException, status
from . import schemas, models
from .auth import get_current_user

def check_user_permission(user_id: int, current_user: schemas.User = Depends(get_current_user)):
    if current_user.role == schemas.UserRole.ADMIN:
        return current_user
    if current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to perform this action"
        )
    return current_user

def check_admin_permission(current_user: schemas.User = Depends(get_current_user)):
    if current_user.role != schemas.UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required"
        )
    return current_user

def check_ad_owner(ad_id: int, db: Session = Depends(models.get_db), current_user: schemas.User = Depends(get_current_user)):
    ad = db.query(models.Advertisement).filter(models.Advertisement.id == ad_id).first()
    if not ad:
        raise HTTPException(status_code=404, detail="Advertisement not found")
    if current_user.role == schemas.UserRole.ADMIN or ad.owner_id == current_user.id:
        return ad
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You don't have permission to perform this action"
    )