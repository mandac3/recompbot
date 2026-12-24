import requests
import streamlit as st

API_BASE_URL = "http://127.0.0.1:8000"

from urllib.parse import quote_plus


def render_workout_plan(plan: dict):
    plan_data = plan.get("plan_json", plan)
    st.success(f"Active Plan: **{plan.get('title', 'Workout Plan')}**")

    days = plan_data.get("days", [])
    if not days:
        st.json(plan_data)
        return

    for idx, day in enumerate(days, start=1):
        focus = day.get("focus", f"Day {idx}")
        with st.expander(f"Day {idx}: {focus}", expanded=(idx == 1)):
            exercises = day.get("exercises", [])
            if exercises:
                rows = []
                for ex in exercises:
                    name = ex.get("name", "")
                    yt_url = ex.get("video_url") or (
                        f"https://www.youtube.com/results?search_query={quote_plus(name + ' proper form short')}"
                    )
                    rows.append(
                        {
                            "Exercise": name,
                            "Sets": ex.get("sets", ""),
                            "Reps": ex.get("reps", ""),
                            "Rest (s)": ex.get("rest_seconds", ""),
                            "Notes": ex.get("notes", ""),
                            "How to do it": yt_url,
                        }
                    )

                st.dataframe(
                    rows,
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        "How to do it": st.column_config.LinkColumn(
                            "How to do it",
                            display_text="▶️ Watch",
                        )
                    },
                )
            else:
                st.write("No exercises listed for this day.")

st.set_page_config(page_title="RecompBot", page_icon="💪", layout="centered")
st.markdown(
    """
    <style>
        .block-container {
            padding-top: 2.5rem;
            padding-bottom: 2rem;
            max-width: 820px;
        }
        h1 {
            padding-top: 0.25rem !important;
            margin-bottom: 0.2rem !important;
        }
    </style>
    """,
    unsafe_allow_html=True,
)
st.title("💪 RecompBot")
st.caption("AI-driven meal tracking, deterministic macro budgets & workout splits.")

# ---------------------------------------------------------------------------
# Sidebar: Active User
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Account")
    phone_number = st.text_input("Phone Number", value="+919663244922")
    st.divider()
    try:
        health = requests.get(f"{API_BASE_URL}/health", timeout=2)
        if health.status_code == 200:
            st.success("Backend connected (localhost:8000)")
        else:
            st.warning(f"Backend status: {health.status_code}")
    except requests.RequestException:
        st.error("Backend offline. Start uvicorn on port 8000.")

tab_budget, tab_meal, tab_workout, tab_onboard = st.tabs(
    ["Today's Budget", "Log a Meal", "Workout Plan", "Profile / Onboard"]
)

# ---------------------------------------------------------------------------
# Tab 1: Today's Budget
# ---------------------------------------------------------------------------
with tab_budget:
    if st.button("Refresh Budget", use_container_width=True):
        st.rerun()

    try:
        resp = requests.get(
            f"{API_BASE_URL}/budget/today",
            params={"phone_number": phone_number},
            timeout=10,
        )
        if resp.status_code == 200:
            data = resp.json()
            targets = data.get("targets", {})
            consumed = data.get("consumed", {})
            remaining = data.get("remaining", {})
            meals = data.get("meals", [])

            st.subheader(f"Summary for {data.get('date', 'Today')}")

            col1, col2, col3, col4 = st.columns(4)
            col1.metric("Calories Left", f"{remaining.get('calories', 0):.0f} kcal", f"of {targets.get('calories', 0):.0f}")
            col2.metric("Protein Left", f"{remaining.get('protein_g', 0):.0f}g", f"of {targets.get('protein_g', 0):.0f}g")
            col3.metric("Carbs Left", f"{remaining.get('carbs_g', 0):.0f}g", f"of {targets.get('carbs_g', 0):.0f}g")
            col4.metric("Fat Left", f"{remaining.get('fat_g', 0):.0f}g", f"of {targets.get('fat_g', 0):.0f}g")

            cal_target = max(targets.get("calories", 1), 1)
            cal_pct = min(consumed.get("calories", 0) / cal_target, 1.0)
            st.progress(cal_pct, text=f"Calories consumed: {consumed.get('calories', 0):.0f} / {cal_target:.0f} kcal")

            st.subheader("Logged Meals")
            if not meals:
                st.info("No meals logged yet today. Head to the **Log a Meal** tab!")
            else:
                for meal in meals:
                    with st.container(border=True):
                        c1, c2 = st.columns([3, 2])
                        c1.markdown(f"**{meal.get('description', 'Meal')}**")
                        c1.caption(f"Type: {meal.get('meal_type', 'meal')} | Source: {meal.get('source', '')}")
                        c2.markdown(
                            f"**{meal.get('calories', 0):.0f} kcal**  \n"
                            f"P: {meal.get('protein_g', 0):.0f}g · C: {meal.get('carbs_g', 0):.0f}g · F: {meal.get('fat_g', 0):.0f}g"
                        )
        elif resp.status_code == 404:
            st.warning("User or targets not found. Complete the **Profile / Onboard** tab first.")
        else:
            st.error(f"Error {resp.status_code}: {resp.text}")
    except requests.RequestException as e:
        st.error(f"Could not connect to backend: {e}")

# ---------------------------------------------------------------------------
# Tab 2: Log a Meal
# ---------------------------------------------------------------------------
with tab_meal:
    st.subheader("Log a Meal with Gemini")
    with st.form("log_meal_form", clear_on_submit=True):
        text_desc = st.text_area(
            "What did you eat?",
            placeholder="e.g., 2 oil-free whole wheat rotis, 1 bowl dal, 100g chicken curry",
        )
        photo = st.file_uploader("Or upload a meal photo (optional)", type=["jpg", "jpeg", "png", "webp"])
        submitted = st.form_submit_button("Analyze & Log Meal", use_container_width=True)

    if submitted:
        if not text_desc.strip() and photo is None:
            st.warning("Enter a meal description or upload a photo.")
        else:
            with st.spinner("Analyzing with Gemini and updating Supabase..."):
                form_data = {"phone_number": phone_number}
                if text_desc.strip():
                    form_data["text_description"] = text_desc.strip()

                files = None
                if photo is not None:
                    files = {"photo": (photo.name, photo.getvalue(), photo.type)}

                try:
                    resp = requests.post(
                        f"{API_BASE_URL}/meals/log",
                        data=form_data,
                        files=files,
                        timeout=45,
                    )
                    if resp.status_code == 200:
                        res = resp.json()
                        meal = res.get("logged_meal", {})
                        rem = res.get("today_remaining") or {}
                        st.success(f"Logged: **{meal.get('description')}** ({meal.get('calories')} kcal)")
                        st.write(
                            f"**Macros:** P: {meal.get('protein_g')}g | "
                            f"C: {meal.get('carbs_g')}g | F: {meal.get('fat_g')}g"
                        )
                        if rem:
                            st.info(
                                f"Remaining today: **{rem.get('calories', 0):.0f} kcal** | "
                                f"P: {rem.get('protein_g', 0):.0f}g | "
                                f"C: {rem.get('carbs_g', 0):.0f}g | F: {rem.get('fat_g', 0):.0f}g"
                            )
                    else:
                        st.error(f"Error {resp.status_code}: {resp.text}")
                except requests.RequestException as e:
                    st.error(f"Request failed: {e}")

# ---------------------------------------------------------------------------
# Tab 3: Workout Plan
# ---------------------------------------------------------------------------
with tab_workout:
    st.subheader("Your Current Workout Plan")
    try:
        latest_resp = requests.get(
            f"{API_BASE_URL}/workouts/latest",
            params={"phone_number": phone_number},
            timeout=10,
        )
        if latest_resp.status_code == 200:
            render_workout_plan(latest_resp.json().get("workout_plan", {}))
        elif latest_resp.status_code == 404:
            st.info("No saved workout plan yet. Generate one below!")
        else:
            st.error(f"Error {latest_resp.status_code}: {latest_resp.text}")
    except requests.RequestException as e:
        st.error(f"Could not fetch latest plan: {e}")

    st.divider()
    st.subheader("Generate a New Workout Split")
    with st.form("workout_form"):
        days_per_week = st.slider("Days per week", 1, 7, 5)
        equipment = st.text_input("Available equipment", value="dumbbells and gym machines")
        session_minutes = st.slider("Session length (minutes)", 20, 120, 55, step=5)
        gen_btn = st.form_submit_button("Generate Workout Plan", use_container_width=True)

    if gen_btn:
        with st.spinner("Generating workout split with Gemini..."):
            try:
                resp = requests.post(
                    f"{API_BASE_URL}/workouts/generate",
                    json={
                        "phone_number": phone_number,
                        "days_per_week": days_per_week,
                        "equipment": equipment,
                        "session_minutes": session_minutes,
                    },
                    timeout=60,
                )
                if resp.status_code == 200:
                    st.rerun()
                else:
                    st.error(f"Error {resp.status_code}: {resp.text}")
            except requests.RequestException as e:
                st.error(f"Request failed: {e}")

# ---------------------------------------------------------------------------
# Tab 4: Profile / Onboard
# ---------------------------------------------------------------------------
with tab_onboard:
    st.subheader("Onboard / Update Profile")
    with st.form("onboard_form"):
        name = st.text_input("Name", value="Chiranjit")
        c1, c2 = st.columns(2)
        weight_kg = c1.number_input("Weight (kg)", min_value=25.0, max_value=300.0, value=83.0, step=0.5)
        height_cm = c2.number_input("Height (cm)", min_value=100.0, max_value=250.0, value=172.7, step=0.5)
        c3, c4 = st.columns(2)
        age = c3.number_input("Age", min_value=13, max_value=100, value=32)
        sex = c4.selectbox("Sex", ["male", "female"])
        c5, c6 = st.columns(2)
        activity_level = c5.selectbox("Activity Level", ["sedentary", "light", "moderate", "active", "very_active"], index=2)
        goal = c6.selectbox("Goal", ["fat_loss", "recomp", "maintenance", "muscle_gain"], index=0)
        onboard_btn = st.form_submit_button("Save Profile & Compute Targets", use_container_width=True)

    if onboard_btn:
        with st.spinner("Saving profile and calculating deterministic targets..."):
            try:
                resp = requests.post(
                    f"{API_BASE_URL}/users/onboard",
                    json={
                        "phone_number": phone_number,
                        "name": name,
                        "weight_kg": weight_kg,
                        "height_cm": height_cm,
                        "age": int(age),
                        "sex": sex,
                        "activity_level": activity_level,
                        "goal": goal,
                    },
                    timeout=15,
                )
                if resp.status_code == 200:
                    targets = resp.json().get("nutrition_targets", {})
                    st.success("Profile updated!")
                    st.json(targets)
                else:
                    st.error(f"Error {resp.status_code}: {resp.text}")
            except requests.RequestException as e:
                st.error(f"Request failed: {e}")