"""
AI Food Recognition Service using Google Gemini Vision API.
Falls back to a curated food database if Gemini is unavailable.
"""
import base64
import json
import re
import logging
from typing import Optional
from pathlib import Path

logger = logging.getLogger(__name__)

# ---------- Fallback Nutrition Database ----------
FOOD_DATABASE = {
    "apple": {"calories": 95, "protein_g": 0.5, "carbs_g": 25, "fat_g": 0.3, "fiber_g": 4.4, "sugar_g": 19, "sodium_mg": 2, "portion": "1 medium (182g)", "grams": 182},
    "banana": {"calories": 105, "protein_g": 1.3, "carbs_g": 27, "fat_g": 0.4, "fiber_g": 3.1, "sugar_g": 14, "sodium_mg": 1, "portion": "1 medium (118g)", "grams": 118},
    "orange": {"calories": 62, "protein_g": 1.2, "carbs_g": 15, "fat_g": 0.2, "fiber_g": 3.1, "sugar_g": 12, "sodium_mg": 0, "portion": "1 medium (131g)", "grams": 131},
    "grapes": {"calories": 104, "protein_g": 1.1, "carbs_g": 27, "fat_g": 0.2, "fiber_g": 1.4, "sugar_g": 23, "sodium_mg": 3, "portion": "1 cup (151g)", "grams": 151},
    "strawberry": {"calories": 49, "protein_g": 1, "carbs_g": 12, "fat_g": 0.5, "fiber_g": 3, "sugar_g": 7, "sodium_mg": 1, "portion": "1 cup (152g)", "grams": 152},
    "mango": {"calories": 135, "protein_g": 1, "carbs_g": 35, "fat_g": 0.6, "fiber_g": 3.7, "sugar_g": 31, "sodium_mg": 2, "portion": "1 cup (165g)", "grams": 165},
    "watermelon": {"calories": 86, "protein_g": 1.7, "carbs_g": 22, "fat_g": 0.4, "fiber_g": 1.1, "sugar_g": 18, "sodium_mg": 3, "portion": "2 cups (280g)", "grams": 280},
    "rice": {"calories": 206, "protein_g": 4.3, "carbs_g": 45, "fat_g": 0.4, "fiber_g": 0.6, "sugar_g": 0, "sodium_mg": 1, "portion": "1 cup cooked (186g)", "grams": 186},
    "brown rice": {"calories": 216, "protein_g": 5, "carbs_g": 45, "fat_g": 1.8, "fiber_g": 3.5, "sugar_g": 0, "sodium_mg": 10, "portion": "1 cup cooked (195g)", "grams": 195},
    "pasta": {"calories": 220, "protein_g": 8, "carbs_g": 43, "fat_g": 1.3, "fiber_g": 2.5, "sugar_g": 0.6, "sodium_mg": 1, "portion": "1 cup cooked (140g)", "grams": 140},
    "bread": {"calories": 79, "protein_g": 2.7, "carbs_g": 15, "fat_g": 1, "fiber_g": 0.6, "sugar_g": 1.4, "sodium_mg": 144, "portion": "1 slice (30g)", "grams": 30},
    "oatmeal": {"calories": 166, "protein_g": 5.9, "carbs_g": 28, "fat_g": 3.6, "fiber_g": 4, "sugar_g": 1.1, "sodium_mg": 9, "portion": "1 cup cooked (234g)", "grams": 234},
    "chicken breast": {"calories": 165, "protein_g": 31, "carbs_g": 0, "fat_g": 3.6, "fiber_g": 0, "sugar_g": 0, "sodium_mg": 74, "portion": "100g", "grams": 100},
    "chicken": {"calories": 239, "protein_g": 27, "carbs_g": 0, "fat_g": 14, "fiber_g": 0, "sugar_g": 0, "sodium_mg": 77, "portion": "100g", "grams": 100},
    "beef": {"calories": 250, "protein_g": 26, "carbs_g": 0, "fat_g": 15, "fiber_g": 0, "sugar_g": 0, "sodium_mg": 72, "portion": "100g", "grams": 100},
    "salmon": {"calories": 208, "protein_g": 20, "carbs_g": 0, "fat_g": 13, "fiber_g": 0, "sugar_g": 0, "sodium_mg": 59, "portion": "100g", "grams": 100},
    "tuna": {"calories": 132, "protein_g": 29, "carbs_g": 0, "fat_g": 1.2, "fiber_g": 0, "sugar_g": 0, "sodium_mg": 42, "portion": "100g", "grams": 100},
    "egg": {"calories": 78, "protein_g": 6, "carbs_g": 0.6, "fat_g": 5, "fiber_g": 0, "sugar_g": 0.6, "sodium_mg": 62, "portion": "1 large egg (50g)", "grams": 50},
    "eggs": {"calories": 156, "protein_g": 12, "carbs_g": 1.2, "fat_g": 10, "fiber_g": 0, "sugar_g": 1.2, "sodium_mg": 124, "portion": "2 large eggs (100g)", "grams": 100},
    "milk": {"calories": 149, "protein_g": 8, "carbs_g": 12, "fat_g": 8, "fiber_g": 0, "sugar_g": 12, "sodium_mg": 105, "portion": "1 cup (244ml)", "grams": 244},
    "yogurt": {"calories": 100, "protein_g": 17, "carbs_g": 6, "fat_g": 0.7, "fiber_g": 0, "sugar_g": 6, "sodium_mg": 65, "portion": "170g", "grams": 170},
    "cheese": {"calories": 113, "protein_g": 7, "carbs_g": 0.4, "fat_g": 9, "fiber_g": 0, "sugar_g": 0.1, "sodium_mg": 174, "portion": "30g slice", "grams": 30},
    "pizza": {"calories": 285, "protein_g": 12, "carbs_g": 36, "fat_g": 10, "fiber_g": 2.3, "sugar_g": 3.6, "sodium_mg": 640, "portion": "1 slice (107g)", "grams": 107},
    "burger": {"calories": 540, "protein_g": 30, "carbs_g": 40, "fat_g": 28, "fiber_g": 1.5, "sugar_g": 8, "sodium_mg": 900, "portion": "1 burger (220g)", "grams": 220},
    "sandwich": {"calories": 350, "protein_g": 18, "carbs_g": 42, "fat_g": 12, "fiber_g": 3, "sugar_g": 5, "sodium_mg": 700, "portion": "1 sandwich (200g)", "grams": 200},
    "salad": {"calories": 150, "protein_g": 5, "carbs_g": 12, "fat_g": 9, "fiber_g": 4, "sugar_g": 4, "sodium_mg": 250, "portion": "1 bowl (300g)", "grams": 300},
    "soup": {"calories": 100, "protein_g": 6, "carbs_g": 14, "fat_g": 2, "fiber_g": 3, "sugar_g": 4, "sodium_mg": 800, "portion": "1 bowl (245g)", "grams": 245},
    "french fries": {"calories": 312, "protein_g": 3.4, "carbs_g": 41, "fat_g": 15, "fiber_g": 3.8, "sugar_g": 0, "sodium_mg": 210, "portion": "medium serving (117g)", "grams": 117},
    "potato": {"calories": 161, "protein_g": 4.3, "carbs_g": 37, "fat_g": 0.2, "fiber_g": 3.8, "sugar_g": 1.7, "sodium_mg": 17, "portion": "1 medium (173g)", "grams": 173},
    "broccoli": {"calories": 55, "protein_g": 3.7, "carbs_g": 11, "fat_g": 0.6, "fiber_g": 5.1, "sugar_g": 2.6, "sodium_mg": 64, "portion": "1 cup (156g)", "grams": 156},
    "carrot": {"calories": 52, "protein_g": 1.2, "carbs_g": 12, "fat_g": 0.3, "fiber_g": 3.6, "sugar_g": 6, "sodium_mg": 88, "portion": "1 cup (128g)", "grams": 128},
    "spinach": {"calories": 41, "protein_g": 5.3, "carbs_g": 6.8, "fat_g": 0.5, "fiber_g": 4.3, "sugar_g": 0.8, "sodium_mg": 126, "portion": "1 cup cooked (180g)", "grams": 180},
    "almonds": {"calories": 164, "protein_g": 6, "carbs_g": 6, "fat_g": 14, "fiber_g": 3.5, "sugar_g": 1.2, "sodium_mg": 0, "portion": "1 oz (28g)", "grams": 28},
    "peanut butter": {"calories": 188, "protein_g": 8, "carbs_g": 6, "fat_g": 16, "fiber_g": 1.9, "sugar_g": 3.4, "sodium_mg": 147, "portion": "2 tbsp (32g)", "grams": 32},
    "chocolate": {"calories": 170, "protein_g": 2, "carbs_g": 22, "fat_g": 9, "fiber_g": 2, "sugar_g": 18, "sodium_mg": 25, "portion": "1 oz (28g)", "grams": 28},
    "cake": {"calories": 257, "protein_g": 3, "carbs_g": 38, "fat_g": 11, "fiber_g": 0.7, "sugar_g": 26, "sodium_mg": 231, "portion": "1 slice (90g)", "grams": 90},
    "ice cream": {"calories": 207, "protein_g": 3.5, "carbs_g": 24, "fat_g": 11, "fiber_g": 0.7, "sugar_g": 20, "sodium_mg": 80, "portion": "1 cup (132g)", "grams": 132},
    "coffee": {"calories": 2, "protein_g": 0.3, "carbs_g": 0, "fat_g": 0, "fiber_g": 0, "sugar_g": 0, "sodium_mg": 5, "portion": "1 cup (240ml)", "grams": 240},
    "orange juice": {"calories": 112, "protein_g": 1.7, "carbs_g": 26, "fat_g": 0.5, "fiber_g": 0.5, "sugar_g": 21, "sodium_mg": 2, "portion": "1 cup (248ml)", "grams": 248},
    "dal": {"calories": 230, "protein_g": 17, "carbs_g": 38, "fat_g": 1, "fiber_g": 15, "sugar_g": 2, "sodium_mg": 400, "portion": "1 cup (198g)", "grams": 198},
    "roti": {"calories": 71, "protein_g": 2.7, "carbs_g": 15, "fat_g": 0.4, "fiber_g": 2.7, "sugar_g": 0, "sodium_mg": 1, "portion": "1 roti (30g)", "grams": 30},
    "chapati": {"calories": 71, "protein_g": 2.7, "carbs_g": 15, "fat_g": 0.4, "fiber_g": 2.7, "sugar_g": 0, "sodium_mg": 1, "portion": "1 chapati (30g)", "grams": 30},
    "biryani": {"calories": 350, "protein_g": 15, "carbs_g": 52, "fat_g": 10, "fiber_g": 2.5, "sugar_g": 2, "sodium_mg": 550, "portion": "1 serving (300g)", "grams": 300},
    "idli": {"calories": 39, "protein_g": 1.7, "carbs_g": 8, "fat_g": 0.2, "fiber_g": 0.4, "sugar_g": 0, "sodium_mg": 150, "portion": "1 idli (40g)", "grams": 40},
    "dosa": {"calories": 133, "protein_g": 3.5, "carbs_g": 25, "fat_g": 2.5, "fiber_g": 1, "sugar_g": 0, "sodium_mg": 170, "portion": "1 dosa (90g)", "grams": 90},
    "samosa": {"calories": 262, "protein_g": 5, "carbs_g": 28, "fat_g": 14, "fiber_g": 2, "sugar_g": 1, "sodium_mg": 450, "portion": "1 medium (115g)", "grams": 115},
    "naan": {"calories": 262, "protein_g": 9, "carbs_g": 45, "fat_g": 5, "fiber_g": 1.9, "sugar_g": 3, "sodium_mg": 507, "portion": "1 piece (90g)", "grams": 90},
    "paneer": {"calories": 265, "protein_g": 18, "carbs_g": 3.4, "fat_g": 20, "fiber_g": 0, "sugar_g": 0, "sodium_mg": 350, "portion": "100g", "grams": 100},
    "protein shake": {"calories": 150, "protein_g": 25, "carbs_g": 8, "fat_g": 2, "fiber_g": 1, "sugar_g": 4, "sodium_mg": 200, "portion": "1 scoop (35g)", "grams": 35},
    "whey protein": {"calories": 120, "protein_g": 25, "carbs_g": 3, "fat_g": 1.5, "fiber_g": 0, "sugar_g": 2, "sodium_mg": 130, "portion": "1 scoop (30g)", "grams": 30},
}


def search_food_database(food_name: str) -> Optional[dict]:
    """Fuzzy search the local food database."""
    name_lower = food_name.lower().strip()
    # Exact match
    if name_lower in FOOD_DATABASE:
        return FOOD_DATABASE[name_lower]
    # Partial match
    for key, value in FOOD_DATABASE.items():
        if key in name_lower or name_lower in key:
            return value
    return None


async def recognize_food_with_gemini(image_bytes: bytes, api_key: str) -> dict:
    """Use Gemini Vision API to identify food and estimate nutrition."""
    try:
        import google.generativeai as genai
        genai.configure(api_key=api_key)

        model = genai.GenerativeModel("gemini-1.5-flash")
        image_b64 = base64.b64encode(image_bytes).decode("utf-8")

        prompt = """Analyze this food image and provide a detailed nutritional breakdown.
        
        Return ONLY valid JSON in exactly this format (no markdown, no extra text):
        {
          "recognized": true,
          "description": "Brief description of what you see",
          "items": [
            {
              "name": "Food Name",
              "portion_size": "1 medium piece / 1 cup / etc",
              "portion_grams": 150,
              "calories": 200,
              "protein_g": 5,
              "carbs_g": 30,
              "fat_g": 8,
              "fiber_g": 3,
              "sugar_g": 10,
              "sodium_mg": 150,
              "confidence": 0.90
            }
          ]
        }
        
        Be accurate and specific. Include ALL food items visible. Estimate realistic portion sizes.
        If you cannot identify any food, set recognized to false and return an empty items array."""

        image_part = {"mime_type": "image/jpeg", "data": image_b64}
        response = model.generate_content([prompt, image_part])
        
        text = response.text.strip()
        # Strip markdown code blocks if present
        text = re.sub(r'^```(?:json)?\s*', '', text)
        text = re.sub(r'\s*```$', '', text)
        
        result = json.loads(text)
        return result

    except Exception as e:
        logger.error(f"Gemini recognition failed: {e}")
        return None


async def recognize_food(image_bytes: bytes, api_key: Optional[str] = None) -> dict:
    """
    Main food recognition function.
    Tries Gemini Vision API first, falls back to database lookup.
    """
    # Try Gemini Vision
    if api_key:
        result = await recognize_food_with_gemini(image_bytes, api_key)
        if result and result.get("recognized") and result.get("items"):
            # Calculate totals
            items = result["items"]
            total_cal = sum(i.get("calories", 0) for i in items)
            total_protein = sum(i.get("protein_g", 0) for i in items)
            total_carbs = sum(i.get("carbs_g", 0) for i in items)
            total_fat = sum(i.get("fat_g", 0) for i in items)
            return {
                "recognized": True,
                "items": items,
                "total_calories": round(total_cal, 1),
                "total_protein_g": round(total_protein, 1),
                "total_carbs_g": round(total_carbs, 1),
                "total_fat_g": round(total_fat, 1),
                "description": result.get("description", "AI identified food items"),
                "source": "gemini"
            }

    # Fallback: return a helpful response indicating image was processed
    return {
        "recognized": False,
        "items": [],
        "total_calories": 0,
        "total_protein_g": 0,
        "total_carbs_g": 0,
        "total_fat_g": 0,
        "description": "Could not identify food automatically. Please add manually.",
        "source": "fallback"
    }
