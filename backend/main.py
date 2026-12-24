from datetime import date
from typing import Literal, Optional
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from backend import ai_service, db, math_engine

app = FastAPI(
    title="RecompBot API",
    description="Deterministic macro engine + Gemini meal & workout perception layer.",
    version="0.1.0",
)


# ---------------------------------------------------------------------------
# Request Models
# ---------------------------------------------------------------------------
class OnboardRequest(BaseModel):
    phone_number: str = Field(..., examples=["+919876543210"])
    name: str = Field(..., examples=["Chiranjit"])
    weight_kg: float = Field(..., gt=25, lt=300, examples=[83.0])
    height_cm: float = Field(..., gt=100, lt=250, examples=[172.7])
    age: int = Field(..., ge=13, le=100, examples=[32])
    sex: Literal["male", "female"] = Field(..., examples=["male"])
    activity_level: Literal["sedentary", "light", "moderate", "active", "very_active"] = Field(
        ..., examples=["moderate"]
    )
    goal: Literal["fat_loss", "recomp", "maintenance", "muscle_gain"] = Field(
        default="recomp", examples=["recomp"]
    )


class WorkoutRequest(BaseModel):
    phone_number: str = Field(..., examples=["+919876543210"])
    days_per_week: int = Field(default=5, ge=1, le=7)
    equipment: str = Field(default="dumbbells and gym machines")
    session_minutes: int = Field(default=55, ge=20, le=120)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@app.get("/health")
def health_check():
    return {"status": "ok", "service": "RecompBot API"}


@app.post("/users/onboard")
def onboard_user(req: OnboardRequest):
    """Create/update user profile and compute deterministic daily nutrition targets."""
    user = db.upsert_user(
        phone_number=req.phone_number,
        name=req.name,
        weight_kg=req.weight_kg,
        height_cm=req.height_cm,
        age=req.age,
        sex=req.sex,
        activity_level=req.activity_level,
        goal=req.goal,
    )

    targets = math_engine.calculate_nutrition_targets(
        weight_kg=req.weight_kg,
        height_cm=req.height_cm,
        age=req.age,
        sex=req.sex,
        activity_level=req.activity_level,
        goal=req.goal,
    )

    saved_targets = db.save_nutrition_targets(user_id=user["id"], targets=targets)
    return {"user": user, "nutrition_targets": saved_targets}


@app.post("/meals/log")
async def log_meal_endpoint(
    phone_number: str = Form(...),
    text_description: Optional[str] = Form(default=None),
    photo: Optional[UploadFile] = File(default=None),
):
    """Analyze a meal (text and/or photo) with Gemini, log to Supabase, and return remaining budget."""
    user = db.get_user_by_phone(phone_number)
    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found. Please call POST /users/onboard first.",
        )

    image_bytes: Optional[bytes] = None
    mime_type = "image/jpeg"
    source = "whatsapp_text"

    if photo is not None:
        image_bytes = await photo.read()
        mime_type = photo.content_type or "image/jpeg"
        source = "whatsapp_photo"

    if not text_description and not image_bytes:
        raise HTTPException(
            status_code=400,
            detail="Provide at least text_description or a photo.",
        )

    estimate = ai_service.analyze_meal(
        text_description=text_description,
        image_bytes=image_bytes,
        mime_type=mime_type,
    )

    logged = db.log_meal(
        user_id=user["id"],
        description=estimate.description,
        calories=estimate.calories,
        protein_g=estimate.protein_g,
        carbs_g=estimate.carbs_g,
        fat_g=estimate.fat_g,
        meal_type=estimate.meal_type,
        source=source,
        raw_ai_response=estimate.model_dump(),
    )

    targets = db.get_active_nutrition_targets(user["id"])
    consumed = db.get_daily_totals(user["id"])
    remaining = (
        math_engine.calculate_remaining_budget(targets, consumed)
        if targets
        else None
    )

    return {
        "logged_meal": logged,
        "today_consumed": consumed,
        "today_remaining": remaining,
    }


@app.get("/budget/today")
def get_today_budget(phone_number: str):
    """Return today's logged meals, totals, targets, and remaining macro budget."""
    user = db.get_user_by_phone(phone_number)
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    targets = db.get_active_nutrition_targets(user["id"])
    if not targets:
        raise HTTPException(status_code=404, detail="No active nutrition targets found.")

    meals = db.get_meals_for_date(user["id"])
    consumed = db.get_daily_totals(user["id"])
    remaining = math_engine.calculate_remaining_budget(targets, consumed)

    return {
        "date": date.today().isoformat(),
        "targets": targets,
        "consumed": consumed,
        "remaining": remaining,
        "meals": meals,
    }


@app.post("/workouts/generate")
def create_workout_plan(req: WorkoutRequest):
    """Generate a structured workout split using Gemini and save it to Supabase."""
    user = db.get_user_by_phone(req.phone_number)
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    plan = ai_service.generate_workout_plan(
        goal=user["goal"],
        days_per_week=req.days_per_week,
        equipment=req.equipment,
        session_minutes=req.session_minutes,
    )

    saved = db.save_workout_plan(
        user_id=user["id"],
        title=plan.title,
        days_per_week=plan.days_per_week,
        plan_json=plan.model_dump(),
    )
    return {"workout_plan": saved}

@app.get("/workouts/latest")
def get_latest_workout(phone_number: str):
    user = db.get_user_by_phone(phone_number)
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    plan = db.get_latest_workout_plan(user["id"])
    if not plan:
        raise HTTPException(status_code=404, detail="No workout plan found yet.")

    return {"workout_plan": plan}