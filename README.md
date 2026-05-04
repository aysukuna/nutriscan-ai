# NutriScan AI – Calorie & Nutrition Tracker

A full-stack AI-powered nutrition tracking application.

## Quick Start

```powershell
# 1. Install dependencies (first time only)
pip install -r backend/requirements.txt

# 2. Start the server
python start.py
```

Then open **http://localhost:8000** in your browser.

---

## Architecture

```
Calorie Calculator/
├── backend/
│   ├── main.py                  # FastAPI app entry point
│   ├── models.py                # SQLAlchemy ORM models
│   ├── schemas.py               # Pydantic request/response schemas
│   ├── auth.py                  # JWT authentication helpers
│   ├── config.py                # App settings (pydantic-settings)
│   ├── database.py              # Async SQLite engine
│   ├── routers/
│   │   ├── auth_router.py       # /api/auth/*
│   │   └── food_router.py       # /api/food/*
│   ├── services/
│   │   ├── ai_food_recognition.py   # Gemini Vision + food DB
│   │   └── nutrition_calculator.py  # BMR/TDEE + recommendations
│   └── requirements.txt
├── frontend/
│   ├── index.html               # Single-page application
│   └── assets/
│       ├── style.css            # Design system (dark glassmorphism)
│       └── app.js               # All frontend logic
└── start.py                     # One-command launcher
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | /api/auth/register | Register new user |
| POST | /api/auth/login | Login & get JWT |
| GET  | /api/auth/me | Get current user |
| PUT  | /api/auth/profile | Update profile & recalculate goals |
| POST | /api/food/scan | Upload image for AI food recognition |
| GET  | /api/food/lookup | Search food by name |
| POST | /api/food/log | Log a food entry |
| DELETE | /api/food/log/{id} | Delete a log entry |
| GET  | /api/food/logs/today | Today's summary + recommendations |
| GET  | /api/food/history | 7-day history |

## Enabling AI Food Recognition (Gemini)

1. Get a free API key at https://aistudio.google.com/
2. Edit `backend/.env`:
   ```
   GEMINI_API_KEY=your_key_here
   ```
3. Restart the server

Without a key, the food scanner still works via the manual search (50+ foods in the built-in database).

## Profile Types & Goals

| Profile | Calorie Adjustment | Macros |
|---------|--------------------|--------|
| General | TDEE (maintenance) | 50% carbs / 25% protein / 25% fat |
| Diabetic | −5% (slight deficit) | 35% carbs / 30% protein / 35% fat |
| Gym/Fitness | +10% (muscle gain) | 40% carbs / 35% protein / 25% fat |

BMR is calculated using the **Mifflin-St Jeor** formula.
