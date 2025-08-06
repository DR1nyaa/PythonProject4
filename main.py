from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy.orm import Session
from . import models, schemas
from .database import SessionLocal, engine
from .auth import (
    get_current_user,
    authenticate_user,
    create_access_token,
    get_password_hash,
    ACCESS_TOKEN_EXPIRE_MINUTES
)
from .dependencies import (
    check_user_permission,
    check_admin_permission,
    check_ad_owner
)
from datetime import timedelta
from typing import Optional

models.Base.metadata.create_all(bind=engine)

app = FastAPI()


# Dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.post("/login", response_model=schemas.Token)
def login(user: schemas.UserCreate, db: Session = Depends(get_db)):
    authenticated_user = authenticate_user(db, user.username, user.password)
    if not authenticated_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": authenticated_user.username}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}



@app.post("/user", response_model=schemas.User)
def create_user(user: schemas.UserCreate, db: Session = Depends(get_db)):
    db_user = db.query(models.User).filter(models.User.username == user.username).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Username already registered")
    hashed_password = get_password_hash(user.password)
    db_user = models.User(
        username=user.username,
        hashed_password=hashed_password,
        role=user.role
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


@app.get("/user/{user_id}", response_model=schemas.User)
def read_user(user_id: int, db: Session = Depends(get_db)):
    db_user = db.query(models.User).filter(models.User.id == user_id).first()
    if db_user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return db_user


@app.patch("/user/{user_id}", response_model=schemas.User)
def update_user(
        user_id: int,
        user: schemas.UserUpdate,
        db: Session = Depends(get_db),
        current_user: schemas.User = Depends(check_user_permission)
):
    db_user = db.query(models.User).filter(models.User.id == user_id).first()
    if db_user is None:
        raise HTTPException(status_code=404, detail="User not found")

    update_data = user.model_dump(exclude_unset=True)
    if "password" in update_data:
        update_data["hashed_password"] = get_password_hash(update_data.pop("password"))

    for key, value in update_data.items():
        setattr(db_user, key, value)

    db.commit()
    db.refresh(db_user)
    return db_user


@app.delete("/user/{user_id}")
def delete_user(
        user_id: int,
        db: Session = Depends(get_db),
        current_user: schemas.User = Depends(check_user_permission)
):
    db_user = db.query(models.User).filter(models.User.id == user_id).first()
    if db_user is None:
        raise HTTPException(status_code=404, detail="User not found")
    db.delete(db_user)
    db.commit()
    return {"message": "User deleted successfully"}



@app.post("/advertisement/", response_model=schemas.Advertisement, status_code=status.HTTP_201_CREATED)
def create_advertisement(
        advertisement: schemas.AdvertisementCreate,
        db: Session = Depends(get_db),
        current_user: schemas.User = Depends(get_current_user)
):
    db_ad = models.Advertisement(**advertisement.model_dump(), owner_id=current_user.id)
    db.add(db_ad)
    db.commit()
    db.refresh(db_ad)
    return db_ad


@app.get("/advertisement/{advertisement_id}", response_model=schemas.Advertisement)
def read_advertisement(advertisement_id: int, db: Session = Depends(get_db)):
    db_ad = db.query(models.Advertisement).filter(models.Advertisement.id == advertisement_id).first()
    if db_ad is None:
        raise HTTPException(status_code=404, detail="Advertisement not found")
    return db_ad


@app.patch("/advertisement/{advertisement_id}", response_model=schemas.Advertisement)
def update_advertisement(
        advertisement_id: int,
        advertisement: schemas.AdvertisementUpdate,
        db: Session = Depends(get_db),
        db_ad: models.Advertisement = Depends(check_ad_owner)
):
    update_data = advertisement.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_ad, key, value)

    db.commit()
    db.refresh(db_ad)
    return db_ad


@app.delete("/advertisement/{advertisement_id}")
def delete_advertisement(
        advertisement_id: int,
        db: Session = Depends(get_db),
        db_ad: models.Advertisement = Depends(check_ad_owner)
):
    db.delete(db_ad)
    db.commit()
    return {"message": "Advertisement deleted successfully"}


@app.get("/advertisement/")
def search_advertisements(
        title: Optional[str] = None,
        description: Optional[str] = None,
        price_min: Optional[int] = None,
        price_max: Optional[int] = None,
        db: Session = Depends(get_db)
):
    query = db.query(models.Advertisement)

    if title:
        query = query.filter(models.Advertisement.title.contains(title))
    if description:
        query = query.filter(models.Advertisement.description.contains(description))
    if price_min:
        query = query.filter(models.Advertisement.price >= price_min)
    if price_max:
        query = query.filter(models.Advertisement.price <= price_max)

    return query.all()