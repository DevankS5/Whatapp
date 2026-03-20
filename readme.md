┌─────────────────────────────────────────────────────────────────┐
│                      WORKSHOP FUNNEL FLOW                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  1. ADMIN creates workshop via POST /admin/workshops            │
│                                                                 │
│  2. USER pays on funnel → webhook fires POST /api/purchase/     │
│     webhook → verified against MongoDB workshops collection     │
│                                                                 │
│  3. SCHEDULER (every 1 min) picks up verified purchases:        │
│                                                                 │
│     ┌──────────────────────────────────────────────────────┐    │
│     │  +10 min after purchase  → Confirmation WhatsApp     │    │
│     │                            (with group link)         │    │
│     ├──────────────────────────────────────────────────────┤    │
│     │  -2 days before workshop → Reminder WhatsApp         │    │
│     │  -1 day before workshop  → Reminder WhatsApp         │    │
│     │  -3 hours before         → Reminder WhatsApp         │    │
│     │  -15 min before          → Reminder WhatsApp         │    │
│     │  -5 min before           → Reminder CALL             │    │
│     │  +10 min after start     → "We're LIVE" WhatsApp     │    │
│     ├──────────────────────────────────────────────────────┤    │
│     │  +1 day after workshop   → Application form +        │    │
│     │                            Pre-call page WhatsApp    │    │
│     └──────────────────────────────────────────────────────┘    │
│                                                                 │
│  4. All notifications logged in notification_logs collection    │
│                                                                 │
│  5. Admin dashboard at /static/admin/dashboard.html             │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘




# 1. Install dependencies
pip install -e .

# 2. Copy and fill in environment variables
cp .env.example .env
# Edit .env with your credentials

# 3. Seed a test workshop
python scripts/seed_workshop.py

# 4. Start the server
python main.py

# 5. Register a test purchase (simulate webhook)
curl -X POST http://localhost:8000/api/purchase/webhook \
  -H "Content-Type: application/json" \
  -d '{
    "user_name": "John Doe",
    "user_phone": "+919876543210",
    "workshop_id": "workshop_001",
    "payment_id": "pay_test_001",
    "payment_status": "captured",
    "amount": 999
  }'

# 6. Check status
curl http://localhost:8000/api/purchase/status/+919876543210

# 7. Admin dashboard
open http://localhost:8000/static/admin/dashboard.html