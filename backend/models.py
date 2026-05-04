from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Text, Boolean, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
from database import Base


class ProfileType(str, enum.Enum):
    GENERAL = "general"
    DIABETIC = "diabetic"
    GYM = "gym"


class ActivityLevel(str, enum.Enum):
    SEDENTARY = "sedentary"
    LIGHT = "light"
    MODERATE = "moderate"
    ACTIVE = "active"
    VERY_ACTIVE = "very_active"


class Gender(str, enum.Enum):
    MALE = "male"
    FEMALE = "female"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    username = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    full_name = Column(String, nullable=True)

    # Physical attributes
    age = Column(Integer, nullable=True)
    gender = Column(String, nullable=True)
    weight_kg = Column(Float, nullable=True)
    height_cm = Column(Float, nullable=True)
    activity_level = Column(String, default="moderate")

    # Profile type
    profile_type = Column(String, default="general")

    # Computed goals (stored after calculation)
    daily_calorie_goal = Column(Float, nullable=True)
    protein_goal_g = Column(Float, nullable=True)
    carb_goal_g = Column(Float, nullable=True)
    fat_goal_g = Column(Float, nullable=True)

    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    food_logs = relationship("FoodLog", back_populates="user", cascade="all, delete-orphan")


class FoodLog(Base):
    __tablename__ = "food_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    food_name = Column(String, nullable=False)
    portion_size = Column(String, nullable=True)
    portion_grams = Column(Float, nullable=True)

    # Nutrition info
    calories = Column(Float, nullable=False, default=0)
    protein_g = Column(Float, nullable=False, default=0)
    carbs_g = Column(Float, nullable=False, default=0)
    fat_g = Column(Float, nullable=False, default=0)
    fiber_g = Column(Float, nullable=True, default=0)
    sugar_g = Column(Float, nullable=True, default=0)
    sodium_mg = Column(Float, nullable=True, default=0)

    # Metadata
    meal_type = Column(String, nullable=True)  # breakfast, lunch, dinner, snack
    image_path = Column(String, nullable=True)
    ai_recognized = Column(Boolean, default=False)
    ai_confidence = Column(Float, nullable=True)
    notes = Column(Text, nullable=True)

    logged_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    user = relationship("User", back_populates="food_logs")
