"""
Nutrition Calculator Service
Implements BMR formulas (Mifflin-St Jeor) and calculates personalized macronutrient goals
based on user profile type.
"""
from typing import Dict, Tuple


ACTIVITY_MULTIPLIERS = {
    "sedentary": 1.2,       # Little to no exercise
    "light": 1.375,         # Light exercise 1-3 days/week
    "moderate": 1.55,       # Moderate exercise 3-5 days/week
    "active": 1.725,        # Hard exercise 6-7 days/week
    "very_active": 1.9,     # Very hard exercise + physical job
}


def calculate_bmr(weight_kg: float, height_cm: float, age: int, gender: str) -> float:
    """Mifflin-St Jeor BMR formula."""
    if gender.lower() == "male":
        return (10 * weight_kg) + (6.25 * height_cm) - (5 * age) + 5
    else:
        return (10 * weight_kg) + (6.25 * height_cm) - (5 * age) - 161


def calculate_tdee(bmr: float, activity_level: str) -> float:
    """Total Daily Energy Expenditure."""
    multiplier = ACTIVITY_MULTIPLIERS.get(activity_level, 1.55)
    return round(bmr * multiplier, 1)


def calculate_goals(
    weight_kg: float,
    height_cm: float,
    age: int,
    gender: str,
    activity_level: str,
    profile_type: str
) -> Dict[str, float]:
    """
    Calculate personalized daily calorie and macronutrient goals based on profile type.

    Profile types:
    - general:  Balanced macros for healthy living
    - diabetic: Lower carbs, higher fiber focus, controlled sugars
    - gym:      Higher protein for muscle growth/performance
    """
    bmr = calculate_bmr(weight_kg, height_cm, age, gender)
    tdee = calculate_tdee(bmr, activity_level)

    if profile_type == "general":
        # Balanced: 50% carbs, 25% protein, 25% fat
        calories = round(tdee, 1)
        protein_g = round((calories * 0.25) / 4, 1)
        carbs_g = round((calories * 0.50) / 4, 1)
        fat_g = round((calories * 0.25) / 9, 1)

    elif profile_type == "diabetic":
        # Lower calorie adjustment for weight management, 35% carbs, 30% protein, 35% fat
        calories = round(tdee * 0.95, 1)  # Slight deficit
        protein_g = round((calories * 0.30) / 4, 1)
        carbs_g = round((calories * 0.35) / 4, 1)
        fat_g = round((calories * 0.35) / 9, 1)

    elif profile_type == "gym":
        # Slight surplus for muscle building, 40% carbs, 35% protein, 25% fat
        calories = round(tdee * 1.1, 1)  # 10% surplus for muscle gain
        protein_g = round((calories * 0.35) / 4, 1)
        carbs_g = round((calories * 0.40) / 4, 1)
        fat_g = round((calories * 0.25) / 9, 1)

    else:
        calories = round(tdee, 1)
        protein_g = round((calories * 0.25) / 4, 1)
        carbs_g = round((calories * 0.50) / 4, 1)
        fat_g = round((calories * 0.25) / 9, 1)

    return {
        "daily_calorie_goal": calories,
        "protein_goal_g": protein_g,
        "carb_goal_g": carbs_g,
        "fat_goal_g": fat_g,
        "bmr": round(bmr, 1),
        "tdee": round(tdee, 1),
    }


def generate_recommendations(
    profile_type: str,
    calories_consumed: float,
    calorie_goal: float,
    protein_g: float,
    protein_goal: float,
    carbs_g: float,
    carb_goal: float,
    fat_g: float,
    fat_goal: float,
    fiber_g: float = 0,
    sugar_g: float = 0
) -> list[str]:
    """Generate intelligent, profile-specific recommendations."""
    recommendations = []
    calorie_pct = (calories_consumed / calorie_goal * 100) if calorie_goal > 0 else 0
    remaining_cal = calorie_goal - calories_consumed

    # ---- Calorie recommendations ----
    if calorie_pct < 40:
        recommendations.append(
            f"⚡ You've consumed only {calorie_pct:.0f}% of your daily calories. "
            f"Add {remaining_cal:.0f} kcal more to fuel your body properly."
        )
    elif calorie_pct > 110:
        recommendations.append(
            f"⚠️ You've exceeded your calorie goal by {calories_consumed - calorie_goal:.0f} kcal. "
            "Consider lighter meals for the rest of the day."
        )
    elif calorie_pct >= 90:
        recommendations.append("✅ Great job! You're on track with your daily calorie goal.")
    else:
        recommendations.append(
            f"📊 {remaining_cal:.0f} kcal remaining today. Keep going!"
        )

    # ---- Profile-specific recommendations ----
    if profile_type == "general":
        if protein_g < protein_goal * 0.6:
            recommendations.append(
                "🥚 Boost your protein intake with eggs, chicken, legumes, or Greek yogurt."
            )
        if carbs_g > carb_goal * 1.2:
            recommendations.append(
                "🌾 Carb intake is high. Balance with complex carbs like oats, quinoa, and sweet potatoes."
            )
        if fat_g < fat_goal * 0.5:
            recommendations.append(
                "🥑 Include healthy fats like avocado, nuts, or olive oil for hormonal balance."
            )
        if fiber_g < 15:
            recommendations.append(
                "🥗 Aim for 25-30g of fibre daily. Add vegetables, fruits, and whole grains."
            )

    elif profile_type == "diabetic":
        if sugar_g > 25:
            recommendations.append(
                f"🍬 Sugar intake is {sugar_g:.1f}g — exceeds the 25g limit. Avoid sweetened beverages and desserts."
            )
        if carbs_g > carb_goal * 1.1:
            recommendations.append(
                "🌽 Carbohydrate intake is above your diabetic threshold. Choose low-GI foods "
                "like lentils, brown rice, and non-starchy vegetables."
            )
        if fiber_g < 20:
            recommendations.append(
                "🥦 Increase dietary fibre to 25-35g/day — it helps regulate blood sugar. "
                "Add leafy greens, chia seeds, and legumes."
            )
        recommendations.append(
            "⏰ Space meals evenly every 3-4 hours to maintain stable blood glucose levels."
        )
        if protein_g < protein_goal * 0.8:
            recommendations.append(
                "🐟 Include lean proteins like fish, tofu, or skinless chicken to manage blood sugar spikes."
            )

    elif profile_type == "gym":
        if protein_g < protein_goal * 0.8:
            shortfall = protein_goal - protein_g
            recommendations.append(
                f"💪 Protein deficit of {shortfall:.1f}g. Add a protein shake, chicken breast, "
                f"or Greek yogurt to hit your {protein_goal:.0f}g goal."
            )
        if carbs_g < carb_goal * 0.6:
            recommendations.append(
                "🍚 Low carb intake will impact your workout performance. "
                "Eat complex carbs like rice, pasta, or bananas pre/post-workout."
            )
        if calories_consumed < calorie_goal * 0.8:
            recommendations.append(
                "🏋️ You're in a significant calorie deficit — this can hinder muscle growth. "
                "Consider adding a high-protein meal or snack."
            )
        recommendations.append(
            "💧 Ensure adequate hydration (2.5-3L water/day) for optimal performance and recovery."
        )
        if fat_g > fat_goal * 1.3:
            recommendations.append(
                "⚖️ Fat intake is elevated. Prioritize lean protein sources and reduce saturated fats."
            )

    return recommendations[:5]  # Return top 5 recommendations
