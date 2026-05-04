import logging
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from database import get_db
from models import User, FoodLog
from schemas import FoodLogCreate, FoodLogOut, FoodRecognitionResult
from routers.auth_router import get_authenticated_user
from services.ai_food_recognition import recognize_food, search_food_database
from services.nutrition_calculator import generate_recommendations
from config import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/food", tags=["food"])


@router.post("/scan", response_model=FoodRecognitionResult)
async def scan_food_image(
    file: UploadFile = File(...),
    current_user: User = Depends(get_authenticated_user),
):
    allowed_types = {"image/jpeg", "image/png", "image/webp", "image/gif"}
    if file.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail="Only image files are supported.")

    contents = await file.read()
    if len(contents) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image too large. Max 10MB.")

    result = await recognize_food(contents, api_key=settings.GEMINI_API_KEY)

    return FoodRecognitionResult(
        recognized=result["recognized"],
        items=result.get("items", []),
        total_calories=result.get("total_calories", 0),
        total_protein_g=result.get("total_protein_g", 0),
        total_carbs_g=result.get("total_carbs_g", 0),
        total_fat_g=result.get("total_fat_g", 0),
        description=result.get("description", ""),
    )


@router.get("/lookup")
async def lookup_food(
    food_name: str,
    current_user: User = Depends(get_authenticated_user)
):
    result = search_food_database(food_name)
    if not result:
        raise HTTPException(status_code=404, detail=f"Food '{food_name}' not found.")
    return {
        "food_name": food_name,
        "portion_size": result["portion"],
        "portion_grams": result["grams"],
        "calories": result["calories"],
        "protein_g": result["protein_g"],
        "carbs_g": result["carbs_g"],
        "fat_g": result["fat_g"],
        "fiber_g": result.get("fiber_g", 0),
        "sugar_g": result.get("sugar_g", 0),
        "sodium_mg": result.get("sodium_mg", 0),
    }


@router.post("/log", response_model=FoodLogOut)
async def log_food(
    data: FoodLogCreate,
    current_user: User = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db)
):
    log = FoodLog(
        user_id=current_user.id,
        food_name=data.food_name,
        portion_size=data.portion_size,
        portion_grams=data.portion_grams,
        calories=data.calories,
        protein_g=data.protein_g,
        carbs_g=data.carbs_g,
        fat_g=data.fat_g,
        fiber_g=data.fiber_g or 0,
        sugar_g=data.sugar_g or 0,
        sodium_mg=data.sodium_mg or 0,
        meal_type=data.meal_type or "snack",
        ai_recognized=False,
        notes=data.notes,
    )
    db.add(log)
    await db.commit()
    await db.refresh(log)
    return FoodLogOut.from_orm(log)


@router.delete("/log/{log_id}")
async def delete_food_log(
    log_id: int,
    current_user: User = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(FoodLog).where(FoodLog.id == log_id, FoodLog.user_id == current_user.id)
    )
    log = result.scalar_one_or_none()
    if not log:
        raise HTTPException(status_code=404, detail="Food log not found")
    await db.delete(log)
    await db.commit()
    return {"message": "Deleted"}


@router.get("/logs/today")
async def get_today_logs(
    current_user: User = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db)
):
    today = date.today()
    result = await db.execute(
        select(FoodLog).where(
            FoodLog.user_id == current_user.id,
            func.date(FoodLog.logged_at) == today
        ).order_by(FoodLog.logged_at.desc())
    )
    logs = result.scalars().all()

    total_cal    = sum(l.calories for l in logs)
    total_protein = sum(l.protein_g for l in logs)
    total_carbs  = sum(l.carbs_g for l in logs)
    total_fat    = sum(l.fat_g for l in logs)
    total_fiber  = sum(l.fiber_g or 0 for l in logs)
    total_sugar  = sum(l.sugar_g or 0 for l in logs)

    cal_goal     = current_user.daily_calorie_goal or 2000
    protein_goal = current_user.protein_goal_g or 50
    carb_goal    = current_user.carb_goal_g or 250
    fat_goal     = current_user.fat_goal_g or 65

    recommendations = []
    if current_user.daily_calorie_goal:
        recommendations = generate_recommendations(
            profile_type=current_user.profile_type or "general",
            calories_consumed=total_cal,
            calorie_goal=cal_goal,
            protein_g=total_protein,
            protein_goal=protein_goal,
            carbs_g=total_carbs,
            carb_goal=carb_goal,
            fat_g=total_fat,
            fat_goal=fat_goal,
            fiber_g=total_fiber,
            sugar_g=total_sugar,
        )

    return {
        "date": today.isoformat(),
        "total_calories": round(total_cal, 1),
        "total_protein_g": round(total_protein, 1),
        "total_carbs_g": round(total_carbs, 1),
        "total_fat_g": round(total_fat, 1),
        "total_fiber_g": round(total_fiber, 1),
        "total_sugar_g": round(total_sugar, 1),
        "calorie_goal": cal_goal,
        "protein_goal_g": protein_goal,
        "carb_goal_g": carb_goal,
        "fat_goal_g": fat_goal,
        "calorie_percentage": round(total_cal / cal_goal * 100, 1),
        "protein_percentage": round(total_protein / protein_goal * 100, 1),
        "carb_percentage": round(total_carbs / carb_goal * 100, 1),
        "fat_percentage": round(total_fat / fat_goal * 100, 1),
        "meals": [FoodLogOut.from_orm(l).dict() for l in logs],
        "recommendations": recommendations,
    }


@router.get("/history")
async def get_food_history(
    days: int = 7,
    current_user: User = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(FoodLog).where(
            FoodLog.user_id == current_user.id
        ).order_by(FoodLog.logged_at.desc()).limit(days * 15)
    )
    logs = result.scalars().all()

    by_date = {}
    for log in logs:
        d = log.logged_at.date().isoformat()
        if d not in by_date:
            by_date[d] = {"calories": 0, "protein_g": 0, "carbs_g": 0, "fat_g": 0, "entries": 0}
        by_date[d]["calories"] += log.calories
        by_date[d]["protein_g"] += log.protein_g
        by_date[d]["carbs_g"] += log.carbs_g
        by_date[d]["fat_g"] += log.fat_g
        by_date[d]["entries"] += 1

    return {
        "history": [{"date": k, **v} for k, v in sorted(by_date.items(), reverse=True)[:days]],
        "calorie_goal": current_user.daily_calorie_goal or 2000,
    }
