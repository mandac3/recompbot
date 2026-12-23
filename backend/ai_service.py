import os
from typing import Literal, Optional
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise RuntimeError(
        "Missing GEMINI_API_KEY in .env. Please add it from Google AI Studio."
    )

client = genai.Client(api_key=GEMINI_API_KEY)
MODEL_NAME = "gemini-3.5-flash-lite"


# ---------------------------------------------------------------------------
# Pydantic Schemas (Strictly enforced JSON outputs)
# ---------------------------------------------------------------------------
class MealEstimate(BaseModel):
    meal_type: Literal["breakfast", "lunch", "dinner", "snack"] = Field(
        description="Best matching meal category."
    )
    description: str = Field(
        description="Concise summary of the identified dishes and estimated portions."
    )
    calories: int = Field(ge=0, description="Total estimated calories (kcal).")
    protein_g: int = Field(ge=0, description="Estimated protein in grams.")
    carbs_g: int = Field(ge=0, description="Estimated carbohydrates in grams.")
    fat_g: int = Field(ge=0, description="Estimated fat in grams.")


class ExerciseItem(BaseModel):
    name: str
    sets: int = Field(ge=1, le=10)
    reps: str = Field(description="Rep range, e.g. '8-12' or '30s'.")
    rest_seconds: int = Field(ge=15, le=300)
    notes: Optional[str] = None


class WorkoutDay(BaseModel):
    day_number: int = Field(ge=1, le=7)
    focus: str = Field(description="e.g. 'Upper Body A' or 'Lower Body & Core'.")
    exercises: list[ExerciseItem]


class WorkoutPlanSchema(BaseModel):
    title: str
    days_per_week: int = Field(ge=1, le=7)
    days: list[WorkoutDay]


# ---------------------------------------------------------------------------
# 1. Meal Analysis (Text or Photo)
# ---------------------------------------------------------------------------
def analyze_meal(
    text_description: Optional[str] = None,
    image_bytes: Optional[bytes] = None,
    mime_type: str = "image/jpeg",
) -> MealEstimate:
    """
    Analyze a meal from a photo, a text description, or both.
    Returns a validated MealEstimate Pydantic object.
    """
    if not text_description and not image_bytes:
        raise ValueError("Provide at least text_description or image_bytes.")

    prompt = (
        "You are an expert Indian and global nutritionist. "
        "Estimate the portion sizes, calories, protein, carbs, and fat for this meal. "
        "Assume typical home-cooked Indian preparation (moderate/low oil unless visibly fried) "
        "when portions look homemade. Return realistic integer estimates."
    )

    contents: list = [prompt]
    if text_description:
        contents.append(f"User note: {text_description}")
    if image_bytes:
        contents.append(
            types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
        )

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=contents,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=MealEstimate,
            temperature=0.2,
        ),
    )
    return MealEstimate.model_validate_json(response.text)


# ---------------------------------------------------------------------------
# 2. Workout Plan Generation
# ---------------------------------------------------------------------------
def generate_workout_plan(
    goal: str = "recomp",
    days_per_week: int = 5,
    equipment: str = "dumbbells and gym machines",
    session_minutes: int = 55,
) -> WorkoutPlanSchema:
    """Generate a structured, joint-safe weekly workout split."""
    prompt = (
        f"Design a {days_per_week}-day per week workout plan for {goal}. "
        f"Available equipment: {equipment}. "
        f"Target session length: {session_minutes} minutes. "
        "Prioritize safe, balanced compound and isolation movements with clear rep ranges."
    )

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=WorkoutPlanSchema,
            temperature=0.3,
        ),
    )
    return WorkoutPlanSchema.model_validate_json(response.text)


# Quick local sanity test (uses text so you don't need an image file yet)
if __name__ == "__main__":
    print("Testing Gemini meal analysis...")
    sample_meal = analyze_meal(
        text_description="2 small besan chillas with 2.5 tbsp peanut roasted chana curd chutney"
    )
    print("Validated MealEstimate:", sample_meal.model_dump())