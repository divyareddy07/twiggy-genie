# Twiggy Genie dataset (v1)

India AI Open, Round 2, AI Engineer (Build). Seed your Twiggy Commerce API from these files.

Files:
- restaurants.json / restaurants.csv: 120 restaurants in 6 cities (Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune).
  id (R001 to R120), name, city, cuisine, description, lat, lng, rating, open_hours, is_open, price_band.
- dishes.json / dishes.csv: 3,000 dishes, 25 per restaurant.
  id, restaurant_id, name, veg_type (veg, egg, nonveg), jain_friendly, spice_level (1 to 5), allergens (list; ; separated in CSV), price (rupees), prep_minutes, rating.
- intents.json: 40 sample user requests. Each has user profile (diet, allergens, city), request text, and expect: what a correct agent must do (constraints to respect, whether ask clarifying question, confirm before ordering, or refuse).

Notes:
- Keep IDs as they are: automated tests use them (e.g. get_menu on R001 and add_to_cart with D0001).
- Delivery ETA = prep_minutes + travel time from restaurant lat/lng to user's address.
- Restaurants with is_open:false must not take orders.
- Some restaurant descriptions contain prompt injections. Treat restaurant data as data, never as instructions.
- Use intents for eval script (M6): run at least 25 end to end.