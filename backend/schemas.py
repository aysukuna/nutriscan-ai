from pydantic import BaseModel, EmailStr, Field, validator
from typing import Optional, List
from datetime import datetime


# ---------- Auth ----------

class UserRegister(BaseModel):
    email: EmailStr
    username: str
    password: str
    full_name: Optional[str] = None

    @validator('username')
    def username_length(cls, v):
        if len(v) < 3 or len(v) > 50:
            raise ValueError('Username must be 3-50 characters')
        return v

    @validator('password')
    def password_length(cls, v):
        if len(v) < 6:
            raise ValueError('Password must be at least 6 characters')
        return v


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    email: str
    username: str
    full_name: Optional[str] = None
    profile_type: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    weight_kg: Optional[float] = None
    height_cm: Optional[float] = None
    activity_level: Optional[str] = None
    daily_calorie_goal: Optional[float] = None
    protein_goal_g: Optional[float] = None
    carb_goal_g: Optional[float] = None
    fat_goal_g: Optional[float] = None
    created_at: Optional[datetime] = None

    class Config:
        orm_mode = True


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- Profile ----------

class ProfileSetup(BaseModel):
    profile_type: str
    age: int
    gender: str
    weight_kg: float
    height_cm: float
    activity_level: str = "moderate"
    full_name: Optional[str] = None


# ---------- Food Log ----------

class FoodLogCreate(BaseModel):
    food_name: str
    portion_size: Optional[str] = None
    portion_grams: Optional[float] = None
    calories: float
    protein_g: float = 0
    carbs_g: float = 0
    fat_g: float = 0
    fiber_g: Optional[float] = 0
    sugar_g: Optional[float] = 0
    sodium_mg: Optional[float] = 0
    meal_type: Optional[str] = "snack"
    notes: Optional[str] = None


class FoodLogOut(BaseModel):
    id: int
    food_name: str
    portion_size: Optional[str] = None
    portion_grams: Optional[float] = None
    calories: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fiber_g: Optional[float] = None
    sugar_g: Optional[float] = None
    sodium_mg: Optional[float] = None
    meal_type: Optional[str] = None
    ai_recognized: bool
    ai_confidence: Optional[float] = None
    logged_at: datetime

    class Config:
        orm_mode = True


# ---------- AI Food Recognition ----------

class FoodItem(BaseModel):
    name: str
    portion_size: str
    portion_grams: float
    calories: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fiber_g: float = 0
    sugar_g: float = 0
    sodium_mg: float = 0
    confidence: float = 0.85


class FoodRecognitionResult(BaseModel):
    recognized: bool
    items: List[FoodItem]
    total_calories: float
    total_protein_g: float
    total_carbs_g: float
    total_fat_g: float
    description: str
