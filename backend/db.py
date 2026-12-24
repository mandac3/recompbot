import os
from datetime import date, datetime
from zoneinfo import ZoneInfo
from typing import Any, Optional
from dotenv import load_dotenv
from supabase import Client, create_client

# Load environment variables from local .env
load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise RuntimeError(
        "Missing SUPABASE_URL or SUPABASE_KEY in .env. Please check your local .env file."
    )

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
APP_TIMEZONE = ZoneInfo("Asia/Kolkata")


def get_today_ist() -> str:
    """Return today's date in IST as 'YYYY-MM-DD'."""
    return datetime.now(APP_TIMEZONE).date().isoformat()


# ---------------------------------------------------------------------------
# 1. Users
# ---------------------------------------------------------------------------
def get_user_by_phone(phone_number: str) -> Optional[dict[str, Any]]:
    """Fetch a single user by their WhatsApp phone number."""
    res = (
        supabase.table("users")
        .select("*")
        .eq("phone_number", phone_number)
        .limit(1)
        .execute()
    )
    return res.data[0] if res.data else None


def upsert_user(
    phone_number: str,
    name: str,
    weight_kg: float,
    height_cm: float,
    age: int,
    sex: str,
    activity_level: str,
    goal: str = "recomp",
) -> dict[str, Any]:
    """Create a new user or update an existing user keyed by phone_number."""
    payload = {
        "phone_number": phone_number,
        "name": name,
        "weight_kg": weight_kg,
        "height_cm": height_cm,
        "age": age,
        "sex": sex,
        "activity_level": activity_level,
        "goal": goal,
    }
    res = (
        supabase.table("users")
        .upsert(payload, on_conflict="phone_number")
        .execute()
    )
    return res.data[0]


# ---------------------------------------------------------------------------
# 2. Nutrition Targets
# ---------------------------------------------------------------------------
def save_nutrition_targets(user_id: str, targets: dict[str, Any]) -> dict[str, Any]:
    """Deactivate previous targets for the user and insert a new active target."""
    supabase.table("nutrition_targets").update({"is_active": False}).eq(
        "user_id", user_id
    ).eq("is_active", True).execute()

    payload = {
        "user_id": user_id,
        "bmr": targets["bmr"],
        "tdee": targets["tdee"],
        "daily_calories": targets["daily_calories"],
        "protein_g": targets["protein_g"],
        "carbs_g": targets["carbs_g"],
        "fat_g": targets["fat_g"],
        "safety_floor_applied": targets.get("safety_floor_applied", False),
        "is_active": True,
    }
    res = supabase.table("nutrition_targets").insert(payload).execute()
    return res.data[0]


def get_active_nutrition_targets(user_id: str) -> Optional[dict[str, Any]]:
    """Fetch the user's currently active nutrition targets."""
    res = (
        supabase.table("nutrition_targets")
        .select("*")
        .eq("user_id", user_id)
        .eq("is_active", True)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    return res.data[0] if res.data else None


# ---------------------------------------------------------------------------
# 3. Workout Plans
# ---------------------------------------------------------------------------
def save_workout_plan(
    user_id: str,
    title: str,
    days_per_week: int,
    plan_json: dict[str, Any],
) -> dict[str, Any]:
    """Deactivate previous workout plans and insert a new active plan."""
    supabase.table("workout_plans").update({"is_active": False}).eq(
        "user_id", user_id
    ).eq("is_active", True).execute()

    payload = {
        "user_id": user_id,
        "title": title,
        "days_per_week": days_per_week,
        "plan_json": plan_json,
        "is_active": True,
    }
    res = supabase.table("workout_plans").insert(payload).execute()
    return res.data[0]


def get_active_workout_plan(user_id: str) -> Optional[dict[str, Any]]:
    """Fetch the user's currently active workout plan."""
    res = (
        supabase.table("workout_plans")
        .select("*")
        .eq("user_id", user_id)
        .eq("is_active", True)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    return res.data[0] if res.data else None


# ---------------------------------------------------------------------------
# 4. Meal Logs
# ---------------------------------------------------------------------------
def log_meal(
    user_id: str,
    description: str,
    calories: int,
    protein_g: int,
    carbs_g: int,
    fat_g: int,
    meal_type: Optional[str] = None,
    source: str = "whatsapp_photo",
    raw_ai_response: Optional[dict[str, Any]] = None,
    logged_date: Optional[str] = None,
) -> dict[str, Any]:
    """Insert a new meal log entry for a user."""
    payload = {
        "user_id": user_id,
        "logged_date": logged_date or get_today_ist(),
        "meal_type": meal_type,
        "description": description,
        "calories": calories,
        "protein_g": protein_g,
        "carbs_g": carbs_g,
        "fat_g": fat_g,
        "source": source,
        "raw_ai_response": raw_ai_response,
    }
    res = supabase.table("meal_logs").insert(payload).execute()
    return res.data[0]


def get_meals_for_date(user_id: str, target_date: Optional[str] = None) -> list[dict[str, Any]]:
    """Fetch all meals logged by a user on a given date (defaults to today)."""
    d = target_date or get_today_ist()
    res = (
        supabase.table("meal_logs")
        .select("*")
        .eq("user_id", user_id)
        .eq("logged_date", d)
        .order("created_at", desc=False)
        .execute()
    )
    return res.data or []


def get_daily_totals(user_id: str, target_date: Optional[str] = None) -> dict[str, int]:
    """Sum calories and macros logged by a user for a given date."""
    meals = get_meals_for_date(user_id, target_date)
    return {
        "calories": sum(m["calories"] for m in meals),
        "protein_g": sum(m["protein_g"] for m in meals),
        "carbs_g": sum(m["carbs_g"] for m in meals),
        "fat_g": sum(m["fat_g"] for m in meals),
    }


def get_latest_workout_plan(user_id: str):
    """Fetch the most recently saved workout plan for a user."""
    res = (
        supabase.table("workout_plans")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    return res.data[0] if res.data else None


# Quick local connection test
if __name__ == "__main__":
    print("Testing Supabase connection...")
    test_res = supabase.table("users").select("id").limit(1).execute()
    print(f"Connected successfully! Rows returned from 'users': {len(test_res.data)}")