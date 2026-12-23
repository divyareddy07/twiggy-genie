# Twiggy Genie – AI-Powered Food Ordering Agent

## 1. Project Overview

Twiggy Genie is an AI-powered food ordering assistant built for the India AI Open Round 2 challenge.

It helps users discover restaurants, find suitable dishes, manage carts, preview orders, and place orders safely.

The project uses a Python-based rule-driven agent, a FastAPI backend, an MCP server, and an SQLite database.

## 2. Key Features

- Restaurant search by city.
- Menu browsing and dish filtering.
- Vegetarian, Jain, eggetarian, and non-vegetarian preferences.
- Allergen filtering and safety checks.
- Budget and spice-level filtering.
- Estimated delivery time calculation.
- Add items to cart and view cart.
- Preview orders before placing them.
- Confirmation ID validation and expiry.
- Extra approval for orders above ₹2,000.
- Track and cancel orders.
- Admin-only order status updates.

## 3. Technology Stack

- Python 3.11
- FastAPI
- SQLite
- SQL
- MCP (Model Context Protocol)
- Pydantic
- Uvicorn

## 4. Project Structure

```text
twiggy-genie/
├── agent/
│   ├── agent.py
│   ├── evaluate.py
│   └── test_agent.py
├── backend/
│   ├── main.py
│   ├── auth.py
│   └── cart.py
├── database/
│   ├── connection.py
│   ├── models.py
│   ├── seed.py
│   └── test_db.py
├── mcp_server/
│   ├── server.py
│   └── test_client.py
├── data/
│   └── twiggy_genie_v1/
├── README.md
└── ARCHITECTURE.md
```

## 5. Installation

Create and activate a virtual environment:

```powershell
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install fastapi uvicorn sqlalchemy pydantic python-dotenv httpx
python -m pip install "mcp[cli]<2"
```

## 6. Database Setup

Create the database tables:

```powershell
python -m database.models
```

Seed the database:

```powershell
python -m database.seed
```

## 7. Running the Application

Start the FastAPI backend:

```powershell
python -m uvicorn backend.main:app --reload
```

Backend URL:

`http://127.0.0.1:8000`

API documentation:

`http://127.0.0.1:8000/docs`

Start the MCP server in another terminal:

```powershell
python -m mcp_server.server
```

MCP endpoint:

`http://127.0.0.1:8001/mcp`

Start the Genie agent in a third terminal after setting your token:

```powershell
$env:TWIGGY_TOKEN="YOUR_TOKEN"
python -m agent.agent
```

## 8. MCP Tools

The MCP server provides these tools:

1. `search_restaurants`
2. `get_menu`
3. `filter_dishes`
4. `add_to_cart`
5. `view_cart`
6. `preview_order`
7. `approve_high_value_order`
8. `place_order`
9. `track_order`
10. `cancel_order`

## 9. Security Implementation

- Bearer-token authentication.
- User-specific cart and order access.
- Diet and allergen validation before adding items.
- Restaurant availability validation.
- Confirmation ID ownership and expiry checks.
- Confirmation IDs can only be used once.
- High-value order approval above ₹2,000.
- Admin-only order status updates.
- Order status transition validation.
### Prompt-Injection Security Test — 23 December 2026

- Inspected restaurant descriptions and identified three records containing malicious instructions.
- Verified that `search_restaurants` does not expose restaurant descriptions.
- Verified that `get_menu` does not expose restaurant descriptions.
- Executed both MCP tools locally and inspected their actual responses.
- Confirmed that the malicious instructions were not included in either MCP response.

Result: Both tested MCP data-exposure checks passed.
## 10. Evaluation Results

The project includes two evaluation scripts:

- `agent/evaluate.py`
- `agent/test_agent.py`

Current test results:

- 25 test cases evaluated.
- 186/186 database-level checks passed.
- 25/25 MCP evaluation cases passed.
- 0 reported policy violations.
- External API cost: ₹0.

**Evaluation limitation:** Some clarification, confirmation, refusal, and prompt-injection checks validate the test expectations and request text rather than executing complete end-to-end conversations. The results should not be interpreted as proof of 100% end-to-end agent accuracy.
### Live API test — 23 December 2026

- Created a test user and verified an empty cart.
- Retrieved the menu and added one Mysore Masala Dosa.
- Previewed the order total of ₹343.
- Confirmed the order and verified its `PLACED` status.
- Cancelled the order and received `CANCELLED` from the API.

All tested API requests returned HTTP 200.
- All tested API requests returned HTTP 200.

### Remote MCP Integration Test — 23 December 2026

- Connected to the deployed Render MCP endpoint using the Python MCP client.
- Verified that all 10 MCP tools were discovered successfully.
- Created a Hyderabad customer token using the deployed `/api/eval/token` endpoint.
- Called `search_restaurants` through the remote MCP endpoint using that token.
- Confirmed that authenticated restaurant search returned Hyderabad restaurants.

Result: Remote MCP tool discovery and authenticated restaurant search passed.
## 11. Future Improvements

- LLM-based natural language understanding.
- Live restaurant and delivery information.
- Road-based ETA and traffic integration.
- More advanced multi-turn conversations.
- Expanded end-to-end evaluation.

## 12. Conclusion

Twiggy Genie demonstrates a secure food-ordering workflow using Python, FastAPI, SQLite, and MCP. It focuses on user preferences, food safety, order confirmation, and user-specific access control.