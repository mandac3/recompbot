from typing import Any

# Standard Mifflin-St Jeor activity multipliers
ACTIVITY_MULTIPLIERS = {
    "sedentary": 1.2,       # Desk job, little/no exercise
    "light": 1.375,         # 1–3 days/week light exercise
    "moderate": 1.55,       # 3–5 days/week moderate training
    "active": 1.725,        # 6–7 days/week hard training
    "very_active": 1.9,     # Physical job + intense daily training
}

# Calorie adjustments relative to TDEE by goal
GOAL_ADJUSTMENTS = {
    "fat_loss": -500,       # ~0.45 kg/week loss
    "recomp": -300,         # Moderate deficit for fat loss + lean muscle retention
    "maintenance": 0,
    "muscle_gain": 250,     # Lean bulk
}

# Minimum safe daily calorie floors
SAFETY_FLOORS = {
    "male": 1400,
    "female": 1200,
}


def calculate_bmr(weight_kg: float, height_cm: float, age: int, sex: str) -> int:
    """Calculate Basal Metabolic Rate using the Mifflin-St Jeor equation."""
    base = (10 * weight_kg) + (6.25 * height_cm) - (5 * age)
    if sex == "male":
        bmr = base + 5
    elif sex == "female":
        bmr = base - 161
    else:
        raise ValueError(f"Unsupported sex value: {sex}. Must be 'male' or 'female'.")
    return round(bmr)


def calculate_tdee(bmr: int, activity_level: str) -> int:
    """Calculate Total Daily Energy Expenditure from BMR and activity level."""
    multiplier = ACTIVITY_MULTIPLIERS.get(activity_level)
    if multiplier is None:
        raise ValueError(
            f"Unsupported activity_level: {activity_level}. "
            f"Choose from {list(ACTIVITY_MULTIPLIERS.keys())}."
        )
    return round(bmr * multiplier)


def calculate_nutrition_targets(
    weight_kg: float,
    height_cm: float,
    age: int,
    sex: str,
    activity_level: str,
    goal: str = "recomp",
) -> dict[str, Any]:
    """
    Deterministically compute daily calories and macro targets.
    Enforces a hard safety floor so targets never drop below safe minimums.
    """
    bmr = calculate_bmr(weight_kg, height_cm, age, sex)
    tdee = calculate_tdee(bmr, activity_level)

    adjustment = GOAL_ADJUSTMENTS.get(goal)
    if adjustment is None:
        raise ValueError(
            f"Unsupported goal: {goal}. Choose from {list(GOAL_ADJUSTMENTS.keys())}."
        )

    raw_calories = tdee + adjustment
    floor = SAFETY_FLOORS[sex]
    safety_floor_applied = raw_calories < floor
    daily_calories = max(raw_calories, floor)

    # Macro split:
    # - Protein: 1.8 g/kg for fat_loss/recomp/muscle_gain, 1.6 g/kg for maintenance
    # - Fat: 25% of daily calories (9 kcal/g)
    # - Carbs: Remaining calories (4 kcal/g)
    protein_per_kg = 1.6 if goal == "maintenance" else 1.8
    protein_g = round(weight_kg * protein_per_kg)
    protein_kcal = protein_g * 4

    fat_kcal = round(daily_calories * 0.25)
    fat_g = round(fat_kcal / 9)

    remaining_kcal = max(daily_calories - protein_kcal - (fat_g * 9), 0)
    carbs_g = round(remaining_kcal / 4)

    return {
        "bmr": bmr,
        "tdee": tdee,
        "daily_calories": daily_calories,
        "protein_g": protein_g,
        "carbs_g": carbs_g,
        "fat_g": fat_g,
        "safety_floor_applied": safety_floor_applied,
    }


def calculate_remaining_budget(
    targets: dict[str, Any],
    consumed: dict[str, int],
) -> dict[str, int]:
    """Compute remaining calories and macros for the day."""
    return {
        "calories": targets["daily_calories"] - consumed.get("calories", 0),
        "protein_g": targets["protein_g"] - consumed.get("protein_g", 0),
        "carbs_g": targets["carbs_g"] - consumed.get("carbs_g", 0),
        "fat_g": targets["fat_g"] - consumed.get("fat_g", 0),
    }


# Quick local sanity test
if __name__ == "__main__":
    sample = calculate_nutrition_targets(
        weight_kg=83.0,
        height_cm=172.7,  # 5'8"
        age=32,
        sex="male",
        activity_level="moderate",
        goal="recomp",
    )
    print("Sample nutrition targets:", sample)