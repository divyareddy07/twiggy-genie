# Twiggy Genie – AI-Powered Food Ordering Agent

## 1. Project Overview

Twiggy Genie is an AI-powered food ordering assistant built for the India AI Open Round 2 challenge.

It helps users discover restaurants, search for dishes, apply dietary and allergen restrictions, manage shopping carts, preview orders, and place orders with explicit confirmation.

The project uses a Python-based conversational agent, FastAPI backend, SQLite database, and Model Context Protocol (MCP).

## 2. Key Features

- Restaurant search by city.
- Menu discovery and dish filtering.
- Vegetarian, Jain, and eggetarian restrictions.
- Allergen detection and filtering.
- Budget and spice-level filtering.
- Estimated delivery time calculation.
- Add items to cart and view cart.
- Order preview and confirmation.
- Additional confirmation for orders above ₹2,000.
- Order tracking and cancellation.
- Admin-only order status updates.
- Protection against unauthorized order access.
- Prompt-injection-resistant handling of restaurant data.

## 3. Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python |
| Backend | FastAPI |
| Database | SQLite |
| Agent | Python rule-based conversational agent |
| Tool integration | MCP |
| MCP transport | Streamable HTTP |
| API testing | FastAPI TestClient |
| Documentation | FastAPI Swagger UI |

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
├── evaluation_report.json
├── agent_test_report.json
└── README.md
```

## 5. Installation

Install Python 3.11 or later.

Create and activate a virtual environment:

```powershell
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install fastapi uvicorn sqlalchemy pydantic python-dotenv httpx
python -m pip install "mcp[cli]<2"
python -m pip install openai
```

## 6. Database Setup

Create database tables:

```powershell
python -m database.models
```

Load the dataset:

```powershell
python -m database.seed
```

Verify the database:

```powershell
python -m database.test_db
```

The supplied dataset contains 120 restaurants and 3,000 dishes across six Indian cities.

## 7. Running the Application

Start the FastAPI backend:

```powershell
python -m uvicorn backend.main:app --reload
```

Start the MCP server in a second terminal:

```powershell
python -m mcp_server.server
```

Start the Genie agent in a third terminal:

```powershell
$env:TWIGGY_TOKEN="YOUR_USER_TOKEN"
python -m agent.agent
```

Generate a user token using the `/api/eval/token` endpoint.

API documentation:

http://127.0.0.1:8000/docs

MCP endpoint:

http://127.0.0.1:8001/mcp

## 8. Available MCP Tools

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
- Dietary restriction validation.
- Allergen validation during cart addition and order placement.
- Restaurant availability validation.
- Secure, expiring confirmation IDs.
- Confirmation ownership validation.
- Prevention of confirmation ID reuse.
- Additional approval for orders above ₹2,000.
- Admin-only order status updates.
- Valid order status transition enforcement.
- Restaurant descriptions treated as untrusted data.

## 10. Evaluation

Run the database-level evaluation:

```powershell
python -m agent.evaluate
```

Run the MCP evaluation:

```powershell
python -m agent.test_agent
```

Current recorded evaluation results:

- Database-level evaluation: 25 test cases.
- Database-level checks passed: 186/186.
- MCP evaluation: 25 test cases.
- Reported MCP task success: 100%.
- Reported policy violations: 0.
- External API cost: ₹0.

**Evaluation limitation:** These reports currently include database-level policy checks and MCP tool tests. Some clarification, confirmation, refusal, and prompt-injection checks validate test expectations rather than executing complete conversational scenarios. They should not be interpreted as a full end-to-end agent evaluation.

## 11. Future Improvements

- Integrate a production-ready LLM.
- Improve natural-language understanding.
- Integrate real road-distance and traffic-based delivery estimates.
- Add live order tracking.
- Expand end-to-end conversational evaluation.
- Improve automated security and performance testing.

## 12. Conclusion

Twiggy Genie demonstrates a food ordering assistant that combines conversational interaction, MCP tool integration, database-backed business logic, and security-focused order management.