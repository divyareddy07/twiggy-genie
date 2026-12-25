# Twiggy Genie – AI-Powered Food Ordering Agent

## 1. Project Overview

Twiggy Genie is an AI-powered food ordering assistant developed for the India AI Open Round 2 challenge.

It helps users discover restaurants, find suitable dishes, manage carts, preview orders, and place orders safely through a browser interface and an MCP-enabled ordering agent.

The project uses a Python-based rule-driven agent, FastAPI backend, Model Context Protocol (MCP), and SQLite database.

## 2. Key Features

- Restaurant search by city.
- Menu browsing and dish filtering.
- Vegetarian, Jain, eggetarian, and non-vegetarian preferences.
- Allergen filtering and safety validation.
- Budget and spice-level filtering.
- Estimated delivery time calculation.
- Add items to cart, remove items from cart, and view cart.
- Preview orders before placing them.
- Secure confirmation ID validation and expiry.
- Additional approval for orders above ₹2,000.
- Track and cancel orders.
- Admin-only order status updates.
- Browser-based food ordering interface.
- User preference handling in the Genie agent.

### Feature Status

**Implemented and tested:**

- Restaurant search and menu browsing.
- Dish filtering by diet, allergens, budget, and spice level.
- Cart addition, removal, and viewing.
- Order preview, confirmation, placement, tracking, and cancellation.
- High-value order approval.
- MCP tool integration and agent preference handling.
- Admin-only order status updates.

**Planned improvements:**

- Persistent cloud database.
- More advanced natural-language understanding.
- Expanded automated end-to-end testing.

## 3. Technology Stack

- Python 3.11
- FastAPI
- SQLite
- SQL
- MCP (Model Context Protocol)
- Pydantic
- Uvicorn
- HTML, CSS, and JavaScript

## 4. Project Structure

```text
twiggy-genie/
├── agent/
│   ├── agent.py
│   ├── evaluate.py
│   ├── test_agent.py
│   ├── test_agent_logic.py
│   ├── test_agent_safety.py
│   └── __init__.py
├── backend/
│   ├── main.py
│   ├── auth.py
│   ├── cart.py
│   └── __init__.py
├── database/
│   ├── connection.py
│   ├── models.py
│   ├── seed.py
│   ├── test_db.py
│   └── __init__.py
├── mcp_server/
│   ├── server.py
│   ├── mcp_client_check.py
│   └── __init__.py
├── frontend/
│   └── index.html
├── data/
│   └── twiggy_genie_v1/
├── test_remote_mcp.py
├── test_remote_tools.py
├── agent_test_report.json
├── evaluation_report.json
├── ARCHITECTURE.md
├── README.md
├── requirements.txt
├── Dockerfile
├── .dockerignore
├── .env.example
└── .gitignore
```

## 5. Installation

Clone the repository:

```powershell
git clone https://github.com/divyareddy07/twiggy-genie.git
cd twiggy-genie
```

Create and activate a virtual environment:

```powershell
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

### Environment Configuration

The repository includes `.env.example` as a template.

It contains a placeholder for the agent authentication token:

```text
TWIGGY_TOKEN=your_token_here
```

Do not commit real authentication tokens or API credentials to GitHub.

## 6. Database Setup

Create and seed the database:

```powershell
python -m database.seed
```

The dataset contains:

- 120 restaurants.
- 3,000 dishes.
- 40 sample ordering intents.
- 6 cities: Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, and Pune.

## 7. Running the Application

Start the integrated FastAPI and MCP application:

```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8002
```

The application provides the following endpoints:

| Service | URL |
|---|---|
| Browser application | http://127.0.0.1:8002/app |
| API documentation | http://127.0.0.1:8002/docs |
| Health check | http://127.0.0.1:8002/health |
| MCP endpoint | http://127.0.0.1:8002/mcp |

### Running the Genie Agent

Open another terminal, navigate to the project directory, and activate the virtual environment.

Create a local test user and obtain a bearer token using the `POST /api/eval/token` endpoint.

Example request in PowerShell:

```powershell
$body = @{
    diet = "veg"
    allergens = @("peanut")
    city = "Hyderabad"
    budget = 500
} | ConvertTo-Json

$response = Invoke-RestMethod -Uri "http://127.0.0.1:8002/api/eval/token" -Method Post -ContentType "application/json" -Body $body

$response
```

The response contains the generated customer token. Keep it private and never commit it to GitHub.

Set the token in PowerShell:

```powershell
$env:TWIGGY_TOKEN = "YOUR_TOKEN"
```

Replace `YOUR_TOKEN` with the token returned by the API.

Start the agent:

```powershell
python -m agent.agent
```

## 8. MCP Tools

The MCP server provides 11 tools.

### Core tools required by the challenge

1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `view_cart`
5. `preview_order`
6. `place_order`
7. `track_order`
8. `cancel_order`

### Additional tools

9. `filter_dishes`
10. `remove_from_cart`
11. `approve_high_value_order`

The tools support restaurant discovery, menu filtering, cart management, order confirmation, tracking, and cancellation.

## 9. Security Implementation

- Bearer-token authentication.
- User-specific cart and order access.
- Diet and allergen validation before adding items.
- Restaurant availability validation.
- Confirmation ID ownership and expiry checks.
- Confirmation IDs are single-use for order placement.
- High-value approval is idempotent: repeated approval requests do not create a new approval.
- Confirmation ownership, expiry, and reuse are validated.
- Additional approval for orders above ₹2,000.
- Admin-only order status updates.
- Order status transition validation.

### Prompt-Injection Security Test – 23 December 2026

- Inspected restaurant descriptions and identified three records containing malicious instructions.
- Verified that `search_restaurants` does not expose restaurant descriptions.
- Verified that `get_menu` does not expose restaurant descriptions.
- Executed both MCP tools locally and inspected their actual responses.
- Confirmed that the malicious instructions were not included in either MCP response.

**Result:** Both tested MCP data-exposure checks passed. This test does not establish complete protection against all prompt-injection attacks.

## 10. Evaluation Results

The project includes two evaluation scripts:

- `agent/evaluate.py`
- `agent/test_agent.py`

### Database-Level Evaluation

Results from `agent/evaluate.py`:

- 40 test cases evaluated.
- 297/297 database-level checks passed.
- Check pass rate: 100%.
- 6,566 unsafe dishes filtered.
- Average latency: 0.0053 seconds.
- Average tool calls: 0 (direct database evaluation).

### MCP Agent Evaluation

Latest results from `agent/test_agent.py`:

- 40 evaluation records.
- 40 reported successful task outcomes.
- 0 reported policy violations.
- Reported task success rate: 100%.
- Total MCP tool calls: 40.
- Average latency: approximately 0.0333 seconds.
- External API cost: ₹0.

**Evaluation limitation:** Some clarification, confirmation, refusal, and prompt-injection checks validate test expectations and request text rather than executing complete end-to-end conversations. These results should not be interpreted as proof of 100% end-to-end agent accuracy.

### Automated Unit Tests

The following test suites were executed:

```powershell
python -m unittest agent.test_agent_logic agent.test_agent_safety database.test_db -v
```

**Result:** 25/25 unit tests passed.

These tests cover agent logic, safety behavior, order confirmation, allergen handling, and database functionality.

### Local Order Workflow Test – 24 December 2026

- Created a test user and verified an empty cart.
- Retrieved the menu and added one Mysore Masala Dosa.
- Previewed the order total of ₹272 in the local agent workflow.
- Placed a test order and verified its `PLACED` status.
- Tracked the order successfully.
- Cancelled the test order and verified its `CANCELLED` status.

**Result:** The local order placement, tracking, and cancellation workflow completed successfully.

### Live Remote MCP Order Test – 24 December 2026

- Connected to the deployed Render MCP endpoint.
- Added one Mysore Masala Dosa to a demo cart.
- Previewed the total of ₹343.
- Placed a demo order and verified its `PLACED` status.
- Tracked the demo order successfully.

This was a test workflow, not a real food delivery.

### Remote MCP Integration Test – 23 December 2026

- Connected to the deployed Render MCP endpoint using the Python MCP client.
- Verified that all 11 MCP tools were discovered successfully.
- Created a Hyderabad customer token using the deployed `/api/eval/token` endpoint.
- Called `search_restaurants` through the remote MCP endpoint using that token.
- Confirmed that authenticated restaurant search returned Hyderabad restaurants.

**Result:** Remote MCP tool discovery and authenticated restaurant search passed.

### Remote MCP Allergen Safety Test – 24 December 2026

Tested the deployed MCP `filter_dishes` tool using a customer token with:

- Diet: Vegetarian
- Allergen restriction: Peanut
- Maximum budget: ₹500
- Minimum spice level: 1
- Maximum preparation time: 60 minutes

**Results:**

- Total returned dishes: 180.
- Peanut-containing dishes returned: 0.
- Dishes with missing allergen labels: 0.
- Non-vegetarian dishes returned: 0.
- Over-budget dishes returned: 0.

**Result:** All four automated safety checks passed.

This validates the tested filtering response and allergen metadata. It does not guarantee protection against undeclared ingredients or kitchen cross-contact.

### Remote MCP High-Value Approval Test – 24 December 2026

Tested the deployed high-value order approval workflow.

- Created a demo cart totaling ₹2,058.
- Verified automatic high-value order detection.
- Confirmed that additional approval was required.
- Successfully approved the confirmation ID.
- Repeated the approval request using the same confirmation ID.
- Verified that the server returned an "already approved" response.

**Result:** All tested high-value approval checks passed on the deployed Render MCP server.

No order was placed during this approval test.

### Remote MCP Authentication and Invalid Confirmation Test – 25 December 2026

- Generated a fresh customer token through the deployed API.
- Verified the token through the customer profile endpoint.
- Used the token for remote MCP testing.
- Tested the high-value approval safety endpoint with an invalid confirmation ID.
- Verified that the server rejected the invalid confirmation ID.

**Result:** Remote authentication succeeded, and the invalid confirmation ID was rejected. No order was approved or placed during this invalid-ID test.

### Browser Application Test

Verified in the deployed browser application:

- User registration and restaurant listing.
- Menu browsing and vegetarian filtering.
- Adding a dish to the cart.
- Order preview, including the subtotal, delivery fee and total.

Browser order placement, tracking and cancellation were not tested. Order lifecycle tests were performed separately through the local and remote MCP workflows.

## 11. Deployment

The application is deployed on Render.

- **Live application:** https://twiggy-genie-igjd.onrender.com/app
- **API documentation:** https://twiggy-genie-igjd.onrender.com/docs
- **Remote MCP endpoint:** https://twiggy-genie-igjd.onrender.com/mcp

**Deployment notes:**

- The free hosting plan may put the service to sleep when inactive, which can increase the first request's response time.
- The deployed SQLite database does not have persistent storage configured.
- The deployment is intended as a demonstration environment rather than a production food-delivery service.

## 12. Future Improvements

- LLM-based natural-language understanding.
- Live restaurant and delivery information.
- Road-based ETA and traffic integration.
- More advanced multi-turn conversations.
- Expanded end-to-end evaluation.
- Persistent production database storage.

## 13. Conclusion

Twiggy Genie demonstrates a food-ordering workflow using Python, FastAPI, SQLite, and MCP.

It focuses on user preferences, food safety, secure order confirmation, user-specific access control, and browser-based ordering.

The project combines backend commerce functionality, MCP tool integration, a rule-driven ordering agent, evaluation scripts, automated tests, and a deployed web application.

## AI Usage Log

AI assistance (ChatGPT) was used during development for debugging, code explanations, implementation guidance, documentation improvements, and test troubleshooting.

I reviewed and tested the implemented features, and I can explain the project architecture, API endpoints, MCP tools, agent decision flow, and safety checks.
