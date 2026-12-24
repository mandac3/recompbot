# RecompBot — Dual-Channel AI Fitness & Nutrition Copilot

**RecompBot** is a low-friction, safety-first fitness and nutrition copilot that operates across **WhatsApp** and a **Companion Web/Mobile App (PWA)**, powered by a shared **FastAPI** backend, **Supabase (PostgreSQL)**, and **Gemini 3.5 Flash-Lite**.

It is designed around a strict separation between **probabilistic AI perception** (meal-photo analysis, natural-language clarifications, and workout drafting) and **deterministic business logic** (Mifflin-St Jeor calorie/macro math, safe deficit floors, and joint-safety filters).

---

## Key Features (MVP Beta)

* **Low-Friction WhatsApp Logging:** Send a meal photo (with optional text notes like *"used a little butter"* or *"1.5 rotis"*) and receive estimated calories, protein, carbs, fats, and your remaining daily budget.
* **Deterministic "Safety-First" Engine:** All BMR/TDEE calculations, macro splits, and calorie floors are computed in Python (`math_engine.py`)—never guessed by an LLM.
* **Joint-Safe Workout Guidance:** Scheduled workout reminders and quick `"DONE"` / `"SKIP"` / pain-swap interactions guarded by BMI and joint-limitation filters.
* **Pydantic V2 Firewall:** Validates structured AI outputs before they ever touch the database or reach the user.
* **Companion PWA (Planned):** Mobile-first dashboard for viewing daily macro progress, workout schedules, and trends alongside WhatsApp.

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Backend API** | FastAPI (Python) + Pydantic V2 |
| **AI Perception** | Google AI Studio (`gemini-3.5-flash-lite`) |
| **Database & Auth** | Supabase (PostgreSQL — `ap-south-1` Mumbai) |
| **Messaging** | Twilio WhatsApp Sandbox / Meta Cloud API |
| **Frontend (PWA)** | Next.js / React (hosted on Vercel) |
| **Hosting & Cron** | Render / Railway + `cron-job.org` |
| **Scale Layer (Phase 2)** | Upstash Redis (idempotency & session state) |

---

## Repository Structure

```text
recompbot/
├── backend/
│   ├── main.py            # FastAPI routes & WhatsApp webhook
│   ├── math_engine.py     # Deterministic BMR/TDEE, macros & remaining budget
│   ├── ai_service.py      # Gemini 3.5 Flash-Lite (meal photos + workouts)
│   ├── db.py              # Supabase CRUD wrapper
│   └── requirements.txt   # Python dependencies
├── docs/                  # PRD, How It Works, Architecture, WBS/Gantt/RAID
├── data/                  # Exercise catalog CSV & offline eval datasets
├── .env                   # Local API keys (git-ignored)
├── .gitignore
└── README.md
└── frontend
