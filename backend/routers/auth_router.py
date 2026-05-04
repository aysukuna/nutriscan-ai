from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models import User
from schemas import UserRegister, UserLogin, Token, UserOut, ProfileSetup
from auth import (
    verify_password, get_password_hash,
    create_access_token, get_user_by_email,
    get_user_by_username, get_current_user
)
from services.nutrition_calculator import calculate_goals

router = APIRouter(prefix="/api/auth", tags=["auth"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


async def get_authenticated_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db)
) -> User:
    user = await get_current_user(token, db)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


@router.post("/register", response_model=Token)
async def register(data: UserRegister, db: AsyncSession = Depends(get_db)):
    if await get_user_by_email(db, data.email):
        raise HTTPException(status_code=400, detail="Email already registered")
    if await get_user_by_username(db, data.username):
        raise HTTPException(status_code=400, detail="Username already taken")

    user = User(
        email=data.email,
        username=data.username,
        hashed_password=get_password_hash(data.password),
        full_name=data.full_name,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    token = create_access_token(data={"sub": str(user.id)})
    return Token(access_token=token, user=UserOut.from_orm(user))


@router.post("/login", response_model=Token)
async def login(data: UserLogin, db: AsyncSession = Depends(get_db)):
    user = await get_user_by_email(db, data.email)
    if not user or not verify_password(data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = create_access_token(data={"sub": str(user.id)})
    return Token(access_token=token, user=UserOut.from_orm(user))


@router.get("/me", response_model=UserOut)
async def get_me(current_user: User = Depends(get_authenticated_user)):
    return UserOut.from_orm(current_user)


@router.put("/profile", response_model=UserOut)
async def setup_profile(
    data: ProfileSetup,
    current_user: User = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db)
):
    goals = calculate_goals(
        weight_kg=data.weight_kg,
        height_cm=data.height_cm,
        age=data.age,
        gender=data.gender,
        activity_level=data.activity_level,
        profile_type=data.profile_type,
    )

    current_user.profile_type = data.profile_type
    current_user.age = data.age
    current_user.gender = data.gender
    current_user.weight_kg = data.weight_kg
    current_user.height_cm = data.height_cm
    current_user.activity_level = data.activity_level
    if data.full_name:
        current_user.full_name = data.full_name

    current_user.daily_calorie_goal = goals["daily_calorie_goal"]
    current_user.protein_goal_g = goals["protein_goal_g"]
    current_user.carb_goal_g = goals["carb_goal_g"]
    current_user.fat_goal_g = goals["fat_goal_g"]

    await db.commit()
    await db.refresh(current_user)
    return UserOut.from_orm(current_user)
