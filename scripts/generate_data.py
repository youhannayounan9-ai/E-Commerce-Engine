"""
Deterministic Synthetic E-Commerce Dataset Generator (Seed 42)
============================================================
Generates ~1.16M rows across 6 normalized relational CSV tables in `data/raw/`
with intentional data-quality traps for Stage 02 SQL verification & benchmarking.

Tables & Exact Target Row Counts:
  - customers   :  25,000 rows (15% zero-order users; 8% dirty emails & cities)
  - products    :     500 rows (8 categories; realistic list_price & unit_cost)
  - orders      : 120,000 rows (84% delivered, 9% cancelled, 7% returned; Jan 2025–Jun 2026 + Q4 spike)
  - order_items : 280,000 rows (~2.33 items/order; distinct SKU/order; basket affinities)
  - payments    : 132,000 rows (10% split payments; exact cent reconciliation to items + shipping)
  - events      : 600,000 rows (100% view -> 38% add_to_cart -> 18% checkout -> 11% purchase; 30-min sessions)
"""

from __future__ import annotations

import argparse
import random
import time
from pathlib import Path

import numpy as np
import pandas as pd
from faker import Faker

SEED = 42
ROOT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT_DIR / "data" / "raw"

# Exact row counts required by Stage 02 Capstone Blueprint
N_CUSTOMERS = 25_000
N_PRODUCTS = 500
N_ORDERS = 120_000
N_ORDER_ITEMS = 280_000
N_PAYMENTS = 132_000  # 120,000 orders + 10% (12,000) split payments
N_EVENTS = 600_000

WINDOW_START = pd.Timestamp("2025-01-01 00:00:00")
WINDOW_END = pd.Timestamp("2026-06-30 23:59:59")
WINDOW_SECONDS = int((WINDOW_END - WINDOW_START).total_seconds())


def generate_customers(rng: np.random.Generator, fake: Faker) -> pd.DataFrame:
    """Generate 25,000 customers with 8% dirty emails/cities and a tiny experimental channel."""
    customer_ids = np.arange(1, N_CUSTOMERS + 1, dtype=np.int32)

    # Pre-generate name pools with Faker for fast vectorized email assembly
    first_names = np.array([fake.first_name().lower().replace(" ", "") for _ in range(400)])
    last_names = np.array([fake.last_name().lower().replace(" ", "") for _ in range(400)])
    domains = np.array(
        ["gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "icloud.com", "proton.me", "shopmail.io"]
    )
    domain_probs = np.array([0.42, 0.16, 0.15, 0.09, 0.08, 0.05, 0.05])

    fn = rng.choice(first_names, size=N_CUSTOMERS)
    ln = rng.choice(last_names, size=N_CUSTOMERS)
    dom = rng.choice(domains, size=N_CUSTOMERS, p=domain_probs)

    emails = [f"{f}.{l}{cid}@{d}" for f, l, cid, d in zip(fn, ln, customer_ids, dom)]

    # Inject 20 QA/test records so Module 2.1 LIKE '%test%' audit finds genuine anomalies
    test_indices = rng.choice(N_CUSTOMERS, size=20, replace=False)
    for k, idx in enumerate(test_indices, start=1):
        emails[idx] = f"qa_test_account{k:02d}@example.com"

    # Inject 8% dirty emails (leading/trailing whitespace & mixed/upper casing)
    n_dirty_email = int(round(0.08 * N_CUSTOMERS))  # 2,000
    dirty_email_idx = rng.choice(N_CUSTOMERS, size=n_dirty_email, replace=False)
    for idx in dirty_email_idx:
        variant = int(rng.integers(0, 4))
        e = emails[idx]
        if variant == 0:
            emails[idx] = f"  {e.upper()} "
        elif variant == 1:
            emails[idx] = f" {e.upper()}  "
        elif variant == 2:
            emails[idx] = f"  {e.title()}"
        else:
            emails[idx] = f"{e.upper()}   "

    # Cities & states (includes Cairo, Alexandria & multi-word cities for internal-space traps)
    city_state_pairs = [
        ("Cairo", "Cairo"),
        ("Alexandria", "Alexandria"),
        ("Giza", "Giza"),
        ("New Cairo", "Cairo"),
        ("Port Said", "Port Said"),
        ("Mansoura", "Dakahlia"),
        ("Tanta", "Gharbia"),
        ("Sharm El Sheikh", "South Sinai"),
        ("Luxor", "Luxor"),
        ("Hurghada", "Red Sea"),
    ]
    city_probs = np.array([0.24, 0.16, 0.13, 0.11, 0.07, 0.07, 0.06, 0.06, 0.05, 0.05])
    chosen_city_idx = rng.choice(len(city_state_pairs), size=N_CUSTOMERS, p=city_probs)
    cities = [city_state_pairs[i][0] for i in chosen_city_idx]
    states = [city_state_pairs[i][1] for i in chosen_city_idx]

    # Inject 8% dirty cities (leading/trailing spaces, mixed casing, extra internal spaces)
    n_dirty_city = int(round(0.08 * N_CUSTOMERS))  # 2,000
    dirty_city_idx = rng.choice(N_CUSTOMERS, size=n_dirty_city, replace=False)
    for idx in dirty_city_idx:
        c = cities[idx]
        variant = int(rng.integers(0, 4))
        if " " in c and variant in (0, 1):
            spaced = c.replace(" ", "   " if variant == 0 else "  ")
            cities[idx] = f"  {spaced.upper()} " if variant == 0 else f" {spaced.lower()}  "
        elif variant == 0:
            cities[idx] = f"  {c.upper()} "
        elif variant == 1:
            cities[idx] = f" {c.lower()}  "
        elif variant == 2:
            cities[idx] = f"{c.upper()}   "
        else:
            cities[idx] = f"   {c.swapcase()} "

    # Acquisition channels (include 1 tiny experimental channel <100 orders for HAVING demo)
    channels = np.array(
        ["Organic Search", "Paid Social", "Paid Search", "Email", "Referral", "Direct", "Offline Event"]
    )
    channel_probs = np.array([0.28, 0.22, 0.18, 0.14, 0.10, 0.0792, 0.0008])
    acq_channels = rng.choice(channels, size=N_CUSTOMERS, p=channel_probs)

    # Initial signup dates (2024-06-01 to 2026-05-31); adjusted later to precede each user's first order
    signup_start = pd.Timestamp("2024-06-01")
    signup_days = rng.integers(0, 730, size=N_CUSTOMERS)
    signup_dates = signup_start + pd.to_timedelta(signup_days, unit="D")

    return pd.DataFrame(
        {
            "customer_id": customer_ids,
            "signup_date": signup_dates.strftime("%Y-%m-%d"),
            "email_raw": emails,
            "city_raw": cities,
            "state": states,
            "acquisition_channel": acq_channels,
        }
    )


def generate_products(rng: np.random.Generator) -> pd.DataFrame:
    """Generate 500 SKUs across 8 categories with realistic prices and unit costs."""
    category_specs = [
        ("Electronics", 65, 45.0, 620.0, ["Pro", "Ultra", "Wireless", "Smart", "Compact", "Studio"], ["Headphones", "Speaker", "Monitor", "Keyboard", "Mouse", "Powerbank", "Webcam", "Earbuds", "Tablet Stand", "USB-C Hub"]),
        ("Apparel", 65, 18.0, 155.0, ["Classic", "Essential", "Active", "Linen", "Merino", "Urban"], ["Jacket", "Hoodie", "Sneakers", "T-Shirt", "Chinos", "Polo", "Running Shorts", "Sweater", "Cap", "Backpack"]),
        ("Home & Kitchen", 65, 22.0, 275.0, ["Artisan", "Chef", "Nordic", "Ceramic", "Stainless", "Aero"], ["Blender", "Coffee Maker", "Cast Iron Pan", "Knife Set", "Air Fryer", "Kettle", "Lamp", "Storage Bin", "Glass Pitcher", "Cutting Board"]),
        ("Beauty & Personal Care", 65, 11.0, 92.0, ["Botanical", "Hydra", "Pure", "Glow", "Velvet", "Clinical"], ["Serum", "Moisturizer", "Cleanser", "Sunscreen", "Hair Oil", "Face Mask", "Toner", "Lip Balm", "Body Lotion", "Exfoliator"]),
        ("Sports & Outdoors", 60, 24.0, 310.0, ["Trail", "Apex", "Enduro", "Flex", "Summit", "Hydro"], ["Yoga Mat", "Dumbbell Set", "Insulated Flask", "Tent", "Resistance Bands", "Cycling Helmet", "Foam Roller", "Hiking Pack", "Jump Rope", "Running Belt"]),
        ("Books & Media", 60, 10.0, 54.0, ["Complete", "Modern", "Essential", "Illustrated", "Practical", "Field"], ["SQL Handbook", "Design Guide", "History Anthology", "Cookbook", "Biography", "Sci-Fi Novel", "Strategy Manual", "Notebook Set", "Atlas", "Art Monograph"]),
        ("Toys & Games", 60, 13.0, 118.0, ["Deluxe", "Family", "Magnetic", "Wooden", "Strategy", "Creative"], ["Board Game", "Building Blocks", "Puzzle 1000pc", "Card Game", "RC Car", "STEM Kit", "Chess Set", "Plush Toy", "Art Easel", "Dice Tower"]),
        ("Accessories", 60, 14.0, 135.0, ["Minimalist", "Leather", "Titanium", "Travel", "Everyday", "Classic"], ["Watch Strap", "Sunglasses", "Wallet", "Phone Case", "Laptop Sleeve", "Belt", "Card Holder", "Key Organizer", "Scarf", "Tote Bag"]),
    ]

    rows = []
    pid = 1
    for cat, count, low, high, adjs, nouns in category_specs:
        for i in range(count):
            adj = adjs[i % len(adjs)]
            noun = nouns[(i // len(adjs)) % len(nouns)]
            edition = f"V{(i // (len(adjs) * len(nouns))) + 1}" if i >= len(adjs) * len(nouns) else f"#{i + 1:02d}"
            name = f"{adj} {noun} {edition}"
            # Snap prices to clean .99 / .50 / .00 price points
            raw_price = float(rng.uniform(low, high))
            list_price = round(np.floor(raw_price) + float(rng.choice([0.00, 0.49, 0.99])), 2)
            margin_cost_ratio = float(rng.uniform(0.42, 0.72))
            unit_cost = round(list_price * margin_cost_ratio, 2)
            rows.append((pid, name, cat, list_price, unit_cost))
            pid += 1

    assert len(rows) == N_PRODUCTS
    return pd.DataFrame(rows, columns=["product_id", "product_name", "category", "list_price", "unit_cost"])


def generate_orders(rng: np.random.Generator, customers: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Generate 120,000 orders over Jan 2025 – Jun 2026 with:
      - Exact 15% (3,750) zero-order customers
      - Exact 84% delivered / 9% cancelled / 7% returned
      - Q4 2025 holiday spike & weekend lift
      - Complete daily density (all 546 days populated)
      - Customers' signup_date reconciled to <= their first order date
    """
    # Exact 15% zero-order customers
    n_zero = int(round(0.15 * N_CUSTOMERS))  # 3,750
    all_cids = customers["customer_id"].to_numpy()
    zero_order_cids = set(rng.choice(all_cids, size=n_zero, replace=False).tolist())

    # Keep Offline Event channel small (<100 orders) so HAVING COUNT(*) >= 100 filters it
    offline_mask = customers["acquisition_channel"].to_numpy() == "Offline Event"
    offline_active_cids = np.array([c for c in all_cids[offline_mask] if c not in zero_order_cids], dtype=np.int32)
    main_active_cids = np.array([c for c in all_cids[~offline_mask] if c not in zero_order_cids], dtype=np.int32)
    active_cids = np.concatenate([main_active_cids, offline_active_cids])
    assert len(active_cids) == N_CUSTOMERS - n_zero  # 21,250

    # Guarantee every active customer gets >= 1 order; allocate remaining 98,750 orders
    remaining_orders = N_ORDERS - len(active_cids)

    # Give Offline Event users at most 1–2 orders total so channel order count stays < 100
    offline_extra = min(25, len(offline_active_cids))
    offline_extra_cids = (
        rng.choice(offline_active_cids, size=offline_extra, replace=True)
        if len(offline_active_cids) > 0
        else np.array([], dtype=np.int32)
    )

    # Build daily probability curve across 546 days (2025-01-01 .. 2026-06-30) with Q4 spike
    dates = pd.date_range("2025-01-01", "2026-06-30", freq="D")
    n_days = len(dates)  # 546

    month_multiplier = {
        (2025, 1): 0.88, (2025, 2): 0.90, (2025, 3): 0.95, (2025, 4): 0.97,
        (2025, 5): 1.00, (2025, 6): 1.02, (2025, 7): 0.98, (2025, 8): 1.01,
        (2025, 9): 1.05, (2025, 10): 1.22, (2025, 11): 1.58, (2025, 12): 1.68,
        (2026, 1): 0.96, (2026, 2): 0.99, (2026, 3): 1.08, (2026, 4): 1.10,
        (2026, 5): 1.14, (2026, 6): 1.18,
    }
    day_weights = np.array(
        [
            month_multiplier[(d.year, d.month)] * (1.14 if d.day_of_week in (5, 6) else 1.0)
            for d in dates
        ],
        dtype=np.float64,
    )
    day_weights /= day_weights.sum()

    # Assign realistic acquisition cohort start days across the 18-month window:
    # 7% existing buyers entering in Jan 2025, remaining 93% newly acquired across Jan 2025 – Jun 2026.
    # Every customer's repeat orders occur AFTER their cohort start day with truncated exponential decay + Q4 lift.
    n_active = len(active_cids)
    cid_to_idx = {int(c): i for i, c in enumerate(active_cids)}
    is_early = rng.random(n_active) < 0.07
    cohort_start_day = np.where(
        is_early,
        rng.integers(0, 31, size=n_active),
        rng.choice(n_days, size=n_active, p=day_weights),
    )

    # Re-weight repeat order allocation by customer engagement * remaining window exposure
    exposure = np.maximum(n_days - cohort_start_day, 20).astype(np.float64)
    main_mask = np.isin(active_cids, main_active_cids)
    main_weights = rng.gamma(shape=1.6, scale=1.0, size=int(main_mask.sum())) * exposure[main_mask]
    main_weights /= main_weights.sum()
    main_extra_cids = rng.choice(
        active_cids[main_mask],
        size=remaining_orders - len(offline_extra_cids),
        replace=True,
        p=main_weights,
    )
    order_cids = np.concatenate([active_cids, offline_extra_cids, main_extra_cids])
    assert len(order_cids) == N_ORDERS

    # Assign first order directly on cohort_start_day, and repeat orders strictly after cohort_start_day
    # using truncated exponential decay (prevents end-of-window pile-up) + Q4 seasonal calendar draws
    chosen_day_idx = np.empty(N_ORDERS, dtype=np.int32)
    chosen_day_idx[:n_active] = cohort_start_day

    extra_cids = order_cids[n_active:]
    extra_user_pos = np.array([cid_to_idx[int(c)] for c in extra_cids], dtype=np.int32)
    extra_starts = cohort_start_day[extra_user_pos]
    max_span = np.maximum(n_days - 1 - extra_starts, 0).astype(np.float64)

    # 40% near-term decaying repeat (truncated exponential on [0, max_span]), 60% Q4-weighted calendar draw
    near_term = rng.random(len(extra_cids)) < 0.40
    scale = 95.0
    u_trunc = rng.random(len(extra_cids))
    trunc_exp = np.where(
        max_span > 0,
        -scale * np.log(1.0 - u_trunc * (1.0 - np.exp(-max_span / scale))),
        0.0,
    )
    exp_offsets = np.minimum(np.floor(trunc_exp).astype(np.int32), max_span.astype(np.int32))

    # Seasonal calendar draw strictly within [extra_starts, n_days - 1] using day_weights CDF
    cum_w = np.cumsum(day_weights)
    low_cdf = np.where(extra_starts > 0, cum_w[np.maximum(extra_starts - 1, 0)], 0.0)
    u_seas = low_cdf + rng.random(len(extra_cids)) * np.maximum(1.0 - low_cdf, 1e-12)
    seasonal_mapped = np.clip(np.searchsorted(cum_w, u_seas), extra_starts, n_days - 1)

    extra_days = np.where(near_term, extra_starts + exp_offsets, seasonal_mapped)
    chosen_day_idx[n_active:] = extra_days

    # Guarantee every single calendar day has at least 1 order
    missing_days = set(range(n_days)) - set(chosen_day_idx.tolist())
    for k, md in enumerate(sorted(missing_days)):
        chosen_day_idx[n_active + k] = md

    # Random second-of-day (peaked slightly during daytime UTC hours 08:00–22:00)
    hour_probs = np.array(
        [0.015, 0.012, 0.010, 0.010, 0.012, 0.018, 0.028, 0.042,
         0.055, 0.062, 0.066, 0.068, 0.066, 0.064, 0.062, 0.060,
         0.062, 0.064, 0.062, 0.054, 0.044, 0.032, 0.020, 0.012]
    )
    hour_probs /= hour_probs.sum()
    hours = rng.choice(24, size=N_ORDERS, p=hour_probs)
    mins_secs = rng.integers(0, 3600, size=N_ORDERS)

    order_ts = dates[chosen_day_idx] + pd.to_timedelta(hours * 3600 + mins_secs, unit="s")

    # Sort orders chronologically so order_id increases cleanly with time
    sort_idx = np.argsort(order_ts.to_numpy())
    order_ts = order_ts[sort_idx]
    order_cids = order_cids[sort_idx]

    # Exact global status counts: 84% delivered (100,800), 9% cancelled (10,800), 7% returned (8,400)
    # Uniform across all months so every month reflects true ~9% cancel / ~7% return rates
    n_delivered = int(round(0.84 * N_ORDERS))  # 100,800
    n_cancelled = int(round(0.09 * N_ORDERS))  # 10,800
    n_returned = N_ORDERS - n_delivered - n_cancelled  # 8,400

    statuses = np.array(
        ["delivered"] * n_delivered + ["cancelled"] * n_cancelled + ["returned"] * n_returned,
        dtype=object,
    )
    rng.shuffle(statuses)

    # Shipping fees
    shipping_options = np.array([0.00, 4.99, 7.99, 9.99, 14.99])
    shipping_probs = np.array([0.26, 0.28, 0.24, 0.15, 0.07])
    shipping_fees = rng.choice(shipping_options, size=N_ORDERS, p=shipping_probs)

    orders = pd.DataFrame(
        {
            "order_id": np.arange(1, N_ORDERS + 1, dtype=np.int32),
            "customer_id": order_cids.astype(np.int32),
            "order_ts": order_ts.strftime("%Y-%m-%d %H:%M:%S"),
            "status": statuses,
            "shipping_fee": np.round(shipping_fees, 2),
        }
    )

    # Reconcile customers.signup_date so every active customer signed up <= their first order date
    first_order_dates = (
        pd.DataFrame({"customer_id": order_cids, "order_date": order_ts.normalize()})
        .groupby("customer_id")["order_date"]
        .min()
    )
    customers = customers.copy()
    signup_series = pd.to_datetime(customers["signup_date"])
    first_mapped = customers["customer_id"].map(first_order_dates)
    needs_earlier = first_mapped.notna() & (signup_series > first_mapped)
    lead_days = rng.integers(1, 90, size=int(needs_earlier.sum()))
    adjusted = (first_mapped[needs_earlier] - pd.to_timedelta(lead_days, unit="D")).clip(
        lower=pd.Timestamp("2024-06-01")
    )
    signup_series.loc[needs_earlier] = adjusted
    customers["signup_date"] = signup_series.dt.strftime("%Y-%m-%d")

    return orders, customers


def generate_order_items(
    rng: np.random.Generator, orders: pd.DataFrame, products: pd.DataFrame
) -> tuple[pd.DataFrame, np.ndarray]:
    """
    Generate exact 280,000 order_items across 120,000 orders (~2.33 items/order)
    with distinct SKUs per order, basket category affinities, and exact net totals per order.
    """
    # Items per order: 1..6, adjusted cleanly to sum to exact 280,000
    counts_choices = np.array([1, 2, 3, 4, 5, 6])
    counts_probs = np.array([0.27, 0.34, 0.23, 0.11, 0.04, 0.01])  # mean = 2.34
    items_per_order = rng.choice(counts_choices, size=N_ORDERS, p=counts_probs)

    diff = int(items_per_order.sum() - N_ORDER_ITEMS)
    while diff != 0:
        if diff > 0:
            eligible = np.flatnonzero(items_per_order > 1)
            k = min(diff, len(eligible))
            chosen = rng.choice(eligible, size=k, replace=False)
            items_per_order[chosen] -= 1
            diff -= k
        else:
            eligible = np.flatnonzero(items_per_order < 6)
            k = min(-diff, len(eligible))
            chosen = rng.choice(eligible, size=k, replace=False)
            items_per_order[chosen] += 1
            diff += k
    assert int(items_per_order.sum()) == N_ORDER_ITEMS

    order_ids_expanded = np.repeat(orders["order_id"].to_numpy(), items_per_order)

    # Pre-group product IDs by category for realistic market-basket affinities
    cat_to_pids = {
        cat: grp["product_id"].to_numpy(dtype=np.int32)
        for cat, grp in products.groupby("category")
    }
    categories = list(cat_to_pids.keys())
    price_lookup = products.set_index("product_id")["list_price"].to_numpy()  # 0-indexed by pid-1

    # Affinity pairs: when an order starts with anchor category, companion items lean toward partner category
    affinity_map = {
        "Electronics": "Accessories",
        "Apparel": "Accessories",
        "Home & Kitchen": "Books & Media",
        "Sports & Outdoors": "Apparel",
        "Beauty & Personal Care": "Accessories",
        "Books & Media": "Home & Kitchen",
        "Toys & Games": "Books & Media",
        "Accessories": "Electronics",
    }

    # Skew product popularity slightly within each category (Pareto) so Top-3 rankings have clear winners
    cat_weights = {}
    for cat, pids in cat_to_pids.items():
        w = rng.pareto(a=1.8, size=len(pids)) + 0.35
        cat_weights[cat] = w / w.sum()

    all_pids = np.arange(1, N_PRODUCTS + 1, dtype=np.int32)
    global_weights = rng.pareto(a=1.8, size=N_PRODUCTS) + 0.35
    global_weights /= global_weights.sum()

    # Vectorized sampling of anchor products + companion products, deduplicating rare intra-order collisions
    cat_indices = rng.integers(0, len(categories), size=N_ORDERS)
    product_ids = np.empty(N_ORDER_ITEMS, dtype=np.int32)

    # Fast batch generation: draw anchor for each order, then companions using affinity with 45% prob
    is_anchor = np.zeros(N_ORDER_ITEMS, dtype=bool)
    order_starts = np.cumsum(np.concatenate(([0], items_per_order[:-1])))
    is_anchor[order_starts] = True

    # Draw anchor SKUs
    anchor_cats = np.array(categories)[cat_indices]
    order_cat_expanded = np.repeat(anchor_cats, items_per_order)

    # Fill all items by category group cleanly in vectorized numpy
    use_affinity = (~is_anchor) & (rng.random(N_ORDER_ITEMS) < 0.45)
    use_global = (~is_anchor) & (~use_affinity)

    target_cat = order_cat_expanded.copy()
    for src_cat, dst_cat in affinity_map.items():
        mask = use_affinity & (order_cat_expanded == src_cat)
        target_cat[mask] = dst_cat

    for cat in categories:
        mask = (~use_global) & (target_cat == cat)
        cnt = int(mask.sum())
        if cnt > 0:
            product_ids[mask] = rng.choice(cat_to_pids[cat], size=cnt, p=cat_weights[cat])

    cnt_global = int(use_global.sum())
    if cnt_global > 0:
        product_ids[use_global] = rng.choice(all_pids, size=cnt_global, p=global_weights)

    # Deduplicate any duplicate (order_id, product_id) inside the same order cleanly
    # Using pandas duplicated check (very fast on 280k rows, ~30ms)
    tmp_df = pd.DataFrame({"oid": order_ids_expanded, "pid": product_ids})
    dup_mask = tmp_df.duplicated(subset=["oid", "pid"]).to_numpy()
    while dup_mask.any():
        dup_indices = np.flatnonzero(dup_mask)
        product_ids[dup_indices] = (product_ids[dup_indices] % N_PRODUCTS) + 1
        tmp_df["pid"] = product_ids
        dup_mask = tmp_df.duplicated(subset=["oid", "pid"]).to_numpy()

    unit_prices = price_lookup[product_ids - 1]
    quantities = rng.choice(np.array([1, 2, 3, 4, 5], dtype=np.int32), size=N_ORDER_ITEMS, p=[0.68, 0.21, 0.07, 0.03, 0.01])

    # Include ~0.5% clearance discounts > 0.50 (0.55, 0.60) so Module 2.1 flags them while staying in [0, 1]
    disc_vals = np.array([0.00, 0.05, 0.10, 0.15, 0.20, 0.25, 0.55, 0.60])
    disc_probs = np.array([0.55, 0.12, 0.14, 0.09, 0.06, 0.035, 0.003, 0.002])
    discount_pcts = rng.choice(disc_vals, size=N_ORDER_ITEMS, p=disc_probs)

    order_items = pd.DataFrame(
        {
            "item_id": np.arange(1, N_ORDER_ITEMS + 1, dtype=np.int32),
            "order_id": order_ids_expanded.astype(np.int32),
            "product_id": product_ids,
            "quantity": quantities,
            "unit_price": np.round(unit_prices, 2),
            "discount_pct": np.round(discount_pcts, 2),
        }
    )

    # Compute exact unrounded net item sum per order for payment reconciliation
    line_net = quantities * unit_prices * (1.0 - discount_pcts)
    items_net_per_order = np.bincount(order_ids_expanded - 1, weights=line_net, minlength=N_ORDERS)

    return order_items, items_net_per_order


def generate_payments(
    rng: np.random.Generator, orders: pd.DataFrame, items_net_per_order: np.ndarray
) -> pd.DataFrame:
    """
    Generate exact 132,000 payment rows:
      - 10% (12,000) of orders have 2 split payments (voucher/gift_card + card/wallet)
      - 90% (108,000) have 1 payment
      - SUM(paid_amount) strictly reconciles to items_net + shipping_fee within <= $0.005
    """
    shipping = orders["shipping_fee"].to_numpy(dtype=np.float64)
    order_totals = np.round(items_net_per_order + shipping, 2)
    order_ids = orders["order_id"].to_numpy(dtype=np.int32)

    n_split = int(round(0.10 * N_ORDERS))  # 12,000
    split_mask = np.zeros(N_ORDERS, dtype=bool)
    split_mask[rng.choice(N_ORDERS, size=n_split, replace=False)] = True

    single_methods = np.array(["credit_card", "debit_card", "digital_wallet", "cod", "bank_transfer"])
    single_probs = np.array([0.44, 0.22, 0.18, 0.11, 0.05])

    # Single-payment orders (108,000 rows)
    single_oids = order_ids[~split_mask]
    single_amounts = order_totals[~split_mask]
    single_pm = rng.choice(single_methods, size=len(single_oids), p=single_probs)
    single_inst = np.ones(len(single_oids), dtype=np.int32)
    cc_single = single_pm == "credit_card"
    single_inst[cc_single] = rng.choice(np.array([1, 3, 6, 12], dtype=np.int32), size=int(cc_single.sum()), p=[0.62, 0.20, 0.12, 0.06])

    # Split-payment orders (12,000 orders -> 24,000 rows)
    split_oids = order_ids[split_mask]
    split_totals = order_totals[split_mask]
    ratios = rng.uniform(0.18, 0.42, size=n_split)
    pay1_amounts = np.round(split_totals * ratios, 2)
    # Guard edge cases so both splits are strictly > 0
    pay1_amounts = np.clip(pay1_amounts, 0.01, np.maximum(split_totals - 0.01, 0.01))
    pay2_amounts = np.round(split_totals - pay1_amounts, 2)

    pay1_pm = rng.choice(np.array(["voucher", "gift_card"]), size=n_split, p=[0.65, 0.35])
    pay1_inst = np.ones(n_split, dtype=np.int32)

    pay2_pm = rng.choice(np.array(["credit_card", "debit_card", "digital_wallet"]), size=n_split, p=[0.58, 0.25, 0.17])
    pay2_inst = np.ones(n_split, dtype=np.int32)
    cc_split = pay2_pm == "credit_card"
    pay2_inst[cc_split] = rng.choice(np.array([1, 3, 6, 12], dtype=np.int32), size=int(cc_split.sum()), p=[0.55, 0.25, 0.14, 0.06])

    # Combine & sort by order_id
    all_oids = np.concatenate([single_oids, split_oids, split_oids])
    all_pm = np.concatenate([single_pm, pay1_pm, pay2_pm])
    all_inst = np.concatenate([single_inst, pay1_inst, pay2_inst])
    all_amt = np.concatenate([single_amounts, pay1_amounts, pay2_amounts])

    order_sort = np.argsort(all_oids, kind="mergesort")
    payments = pd.DataFrame(
        {
            "payment_id": np.arange(1, N_PAYMENTS + 1, dtype=np.int32),
            "order_id": all_oids[order_sort],
            "payment_method": all_pm[order_sort],
            "installments": all_inst[order_sort],
            "paid_amount": np.round(all_amt[order_sort], 2),
        }
    )
    assert len(payments) == N_PAYMENTS

    # Hard self-verification of exact reconciliation for all 120,000 orders
    paid_sum = np.bincount(payments["order_id"].to_numpy() - 1, weights=payments["paid_amount"].to_numpy(), minlength=N_ORDERS)
    max_diff = float(np.max(np.abs((items_net_per_order + shipping) - paid_sum)))
    assert max_diff <= 0.01, f"Payment reconciliation error: max_diff={max_diff:.4f}"

    return payments


def generate_events(rng: np.random.Generator, customers: pd.DataFrame) -> pd.DataFrame:
    """
    Generate exact 600,000 clickstream events over Jan 2025 – Jun 2026 with:
      - Exact user-level funnel: view (100%) -> add_to_cart (38%) -> checkout (18%) -> purchase (11%)
      - Realistic 30-min idle-gap sessions (intra-session steps 1–10 min; inter-session gaps >= 90 min)
      - Q4 holiday spike and strong March 2026 coverage for Module 2.9 benchmarks
      - Nullable product_id (~15% NULL on homepage views & cart-level checkout/purchase)
    """
    cids = rng.permutation(customers["customer_id"].to_numpy(dtype=np.int32))

    # User funnel conversion tiers matching blueprint exactly: 100% / 38% / 18% / 11%
    n_purchasers = int(round(0.11 * N_CUSTOMERS))  # 2,750
    n_checkout_only = int(round(0.07 * N_CUSTOMERS))  # 1,750  (cumulative 18% = 4,500)
    n_cart_only = int(round(0.20 * N_CUSTOMERS))  # 5,000      (cumulative 38% = 9,500)
    n_view_only = N_CUSTOMERS - n_purchasers - n_checkout_only - n_cart_only  # 15,500

    # Max stage per user: 0=view, 1=add_to_cart, 2=checkout, 3=purchase
    user_max_stage = np.empty(N_CUSTOMERS, dtype=np.int8)
    user_max_stage[:n_view_only] = 0
    user_max_stage[n_view_only : n_view_only + n_cart_only] = 1
    user_max_stage[n_view_only + n_cart_only : n_view_only + n_cart_only + n_checkout_only] = 2
    user_max_stage[n_view_only + n_cart_only + n_checkout_only :] = 3

    # Sessions per user: calibrated so total events land just above 600,000 before exact trim/pad
    # Average events per session by max_stage:
    #   stage 0 (view-only): ~1.75 events/session
    #   stage 1 (cart):      ~2.75 events/session (1-2 views + cart)
    #   stage 2 (checkout):  ~3.75 events/session (1-2 views + cart + checkout)
    #   stage 3 (purchase):  ~4.65 events/session (1-2 views + cart + checkout + purchase)
    # Weighted mean across users ≈ 2.41 events/session -> ~249,000 sessions ≈ 600,000 events!
    sessions_per_user = rng.integers(6, 15, size=N_CUSTOMERS)  # mean 10.0 sessions/user -> ~250k sessions
    total_sessions = int(sessions_per_user.sum())

    sess_cids = np.repeat(cids, sessions_per_user)
    sess_max_stage = np.repeat(user_max_stage, sessions_per_user)

    # First session of each user ALWAYS reaches their user_max_stage (guarantees exact 100/38/18/11% user funnel)
    # Subsequent sessions drop naturally across stages <= user_max_stage
    first_sess_mask = np.zeros(total_sessions, dtype=bool)
    first_sess_mask[np.cumsum(np.concatenate(([0], sessions_per_user[:-1])))] = True

    sess_stage = np.zeros(total_sessions, dtype=np.int8)
    sess_stage[first_sess_mask] = sess_max_stage[first_sess_mask]

    rem_mask = ~first_sess_mask
    u = rng.random(total_sessions)
    # Stage-1 users: 85% reach cart in non-first sessions
    m1 = rem_mask & (sess_max_stage == 1)
    sess_stage[m1] = np.where(u[m1] < 0.85, 1, 0)
    # Stage-2 users: 75% reach checkout, 15% stop at cart, 10% view-only
    m2 = rem_mask & (sess_max_stage == 2)
    sess_stage[m2] = np.where(u[m2] < 0.75, 2, np.where(u[m2] < 0.90, 1, 0))
    # Stage-3 users: 72% reach purchase, 13% checkout, 10% cart, 5% view-only
    m3 = rem_mask & (sess_max_stage == 3)
    sess_stage[m3] = np.where(u[m3] < 0.72, 3, np.where(u[m3] < 0.85, 2, np.where(u[m3] < 0.95, 1, 0)))

    # Number of view events per session (1 or 2)
    extra_views = rng.choice(np.array([0, 1, 2], dtype=np.int8), size=total_sessions, p=[0.42, 0.44, 0.14])
    events_per_sess = 1 + extra_views + sess_stage  # view(s) + (cart? + checkout? + purchase?)

    # Calibrate extra_views so total events == EXACT N_EVENTS (600,000) without touching funnel steps!
    diff = int(events_per_sess.sum() - N_EVENTS)
    while diff != 0:
        if diff > 0:
            elig = np.flatnonzero(extra_views > 0)
            k = min(diff, len(elig))
            chosen = rng.choice(elig, size=k, replace=False)
            extra_views[chosen] -= 1
            events_per_sess[chosen] -= 1
            diff -= k
        else:
            elig = np.flatnonzero(extra_views < 4)
            k = min(-diff, len(elig))
            chosen = rng.choice(elig, size=k, replace=False)
            extra_views[chosen] += 1
            events_per_sess[chosen] += 1
            diff += k
    assert int(events_per_sess.sum()) == N_EVENTS

    # Generate session start timestamps over 18 months with Q4 holiday spike,
    # keeping intra-user sessions cleanly spaced (>= 90 min apart) for unambiguous 30-min sessionization!
    # Allocate each user's sessions across non-overlapping 6-hour slots in the 18-month window (2,184 slots total).
    n_slots = 546 * 4  # 2,184 six-hour slots across Jan 2025 – Jun 2026
    slot_dates = pd.date_range("2025-01-01", periods=n_slots, freq="6h")
    slot_month_mult = {
        (2025, 1): 0.88, (2025, 2): 0.90, (2025, 3): 0.95, (2025, 4): 0.97,
        (2025, 5): 1.00, (2025, 6): 1.02, (2025, 7): 0.98, (2025, 8): 1.01,
        (2025, 9): 1.05, (2025, 10): 1.22, (2025, 11): 1.56, (2025, 12): 1.66,
        (2026, 1): 0.96, (2026, 2): 0.99, (2026, 3): 1.08, (2026, 4): 1.10,
        (2026, 5): 1.14, (2026, 6): 1.18,
    }
    slot_weights = np.array([slot_month_mult[(d.year, d.month)] for d in slot_dates], dtype=np.float64)
    slot_weights /= slot_weights.sum()

    # Draw slots per session; deduplicate any rare same-user adjacent/equal slots (within 1 slot)
    sess_slots = rng.choice(n_slots - 1, size=total_sessions, p=slot_weights[:-1] / slot_weights[:-1].sum())
    # Enforce >= 2 slots (12h) gap between sessions of the same customer (guarantees >30m idle gap!)
    sess_df = pd.DataFrame({"cid": sess_cids, "slot": sess_slots}).sort_values(["cid", "slot"])
    # Shift any colliding/adjacent slots for the same customer forward, then backward if capped
    c_arr = sess_df["cid"].to_numpy()
    s_arr = sess_df["slot"].to_numpy().copy()
    for i in range(1, total_sessions):
        if c_arr[i] == c_arr[i - 1] and s_arr[i] <= s_arr[i - 1] + 1:
            s_arr[i] = min(s_arr[i - 1] + 2, n_slots - 2)
    for i in range(total_sessions - 2, -1, -1):
        if c_arr[i] == c_arr[i + 1] and s_arr[i] >= s_arr[i + 1] - 1:
            s_arr[i] = max(s_arr[i + 1] - 2, 0)
    sess_df["slot"] = s_arr
    # Map back to original session ordering
    sess_slots = sess_df.sort_index()["slot"].to_numpy()

    # Start timestamp inside the first 4 hours of the 6-hour slot (so max ~40 min session stays inside slot & window)
    offset_sec = rng.integers(0, 4 * 3600, size=total_sessions)
    sess_start_sec = (slot_dates[sess_slots] - WINDOW_START).total_seconds().astype(np.int64) + offset_sec

    # Expand sessions into individual event rows in vectorized fashion
    ev_cids = np.repeat(sess_cids, events_per_sess)
    ev_sess_start = np.repeat(sess_start_sec, events_per_sess)
    ev_sess_idx = np.repeat(np.arange(total_sessions, dtype=np.int32), events_per_sess)

    # Compute 0-based position within each session
    sess_offsets = np.repeat(np.cumsum(np.concatenate(([0], events_per_sess[:-1]))), events_per_sess)
    pos_in_sess = np.arange(N_EVENTS, dtype=np.int32) - sess_offsets

    ev_views_count = np.repeat(1 + extra_views, events_per_sess)
    # Determine event_type from pos_in_sess vs ev_views_count
    # pos < ev_views_count -> 'view'
    # pos == ev_views_count -> 'add_to_cart'
    # pos == ev_views_count + 1 -> 'checkout'
    # pos == ev_views_count + 2 -> 'purchase'
    step_delta = pos_in_sess - ev_views_count
    ev_types = np.where(
        step_delta < 0,
        "view",
        np.where(step_delta == 0, "add_to_cart", np.where(step_delta == 1, "checkout", "purchase")),
    )

    # Intra-session step durations: 45–480 seconds (0.75–8 minutes) per step -> always strictly < 30 min!
    step_gaps = rng.integers(45, 480, size=N_EVENTS)
    step_gaps[pos_in_sess == 0] = 0
    # Cumulative time within each session via fast group cumsum trick
    global_cum = np.cumsum(step_gaps)
    sess_base = np.repeat(np.concatenate(([0], global_cum[np.cumsum(events_per_sess)[:-1] - 1])), events_per_sess)
    # Subtract previous session's end cumsum properly
    ends = np.cumsum(events_per_sess)
    prev_end_cum = np.zeros(total_sessions, dtype=np.int64)
    prev_end_cum[1:] = global_cum[ends[:-1] - 1]
    ev_rel_sec = global_cum - np.repeat(prev_end_cum, events_per_sess)

    ev_sec = np.clip(ev_sess_start + ev_rel_sec, 0, WINDOW_SECONDS)
    ev_ts = WINDOW_START + pd.to_timedelta(ev_sec, unit="s")

    # Assign product_id (consistent primary SKU per session; nullable on ~15% of views & 50% of checkout/purchase)
    sess_primary_pid = rng.integers(1, N_PRODUCTS + 1, size=total_sessions, dtype=np.int32)
    ev_pids = np.repeat(sess_primary_pid, events_per_sess).astype(np.float64)
    # Secondary views in same session may browse a different SKU
    sec_view = (ev_types == "view") & (pos_in_sess > 0)
    ev_pids[sec_view] = rng.integers(1, N_PRODUCTS + 1, size=int(sec_view.sum()))

    # Inject realistic NULL product_id on homepage views (14%) and cart-level checkout/purchase (45%)
    null_view = (ev_types == "view") & (rng.random(N_EVENTS) < 0.14)
    null_cart_level = np.isin(ev_types, ["checkout", "purchase"]) & (rng.random(N_EVENTS) < 0.45)
    ev_pids[null_view | null_cart_level] = np.nan

    # Sort events chronologically so Parquet row groups align with event_ts for Module 2.9 zonemap pruning
    sort_idx = np.argsort(ev_ts.to_numpy(), kind="mergesort")
    ev_cids = ev_cids[sort_idx]
    ev_ts = ev_ts[sort_idx]
    ev_types = ev_types[sort_idx]
    ev_pids = ev_pids[sort_idx]

    events = pd.DataFrame(
        {
            "event_id": np.arange(1, N_EVENTS + 1, dtype=np.int64),
            "customer_id": ev_cids,
            "event_ts": ev_ts.strftime("%Y-%m-%d %H:%M:%S"),
            "event_type": ev_types,
            "product_id": pd.Series(ev_pids, dtype="Int64"),
        }
    )
    assert len(events) == N_EVENTS
    return events


def configure_scale(sample: float) -> None:
    """Scale table row counts proportionally for fast CI runs while keeping 1.0 identical to Stage 02."""
    global N_CUSTOMERS, N_ORDERS, N_ORDER_ITEMS, N_PAYMENTS, N_EVENTS
    if not (0.01 <= sample <= 1.0):
        raise ValueError(f"--sample must be between 0.01 and 1.0 (got {sample})")
    if sample == 1.0:
        N_CUSTOMERS = 25_000
        N_ORDERS = 120_000
        N_ORDER_ITEMS = 280_000
        N_PAYMENTS = 132_000
        N_EVENTS = 600_000
        return

    N_CUSTOMERS = max(500, int(round(25_000 * sample)))
    N_ORDERS = max(1_000, int(round(120_000 * sample)))
    N_ORDER_ITEMS = max(2_000, int(round(280_000 * sample)))
    N_PAYMENTS = N_ORDERS + int(round(0.10 * N_ORDERS))
    N_EVENTS = max(5_000, int(round(600_000 * sample)))


def export_parquet_lake() -> None:
    """Bootstrap DuckDB and export Snappy Parquet tables + Hive-partitioned events."""
    import os
    import duckdb

    parquet_dir = ROOT_DIR / "data" / "parquet"
    parquet_dir.mkdir(parents=True, exist_ok=True)
    sql_path = ROOT_DIR / "sql" / "00_load_and_parquet.sql"
    db_path = ROOT_DIR / "ecommerce.duckdb"
    prev_cwd = Path.cwd()
    os.chdir(ROOT_DIR)
    con = duckdb.connect(str(db_path))
    try:
        con.execute(sql_path.read_text(encoding="utf-8"))
    finally:
        con.close()
        os.chdir(prev_cwd)
    print("  [OK] Exported DuckDB tables & Snappy Parquet lake to data/parquet/")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate deterministic synthetic e-commerce dataset (seed=42)."
    )
    parser.add_argument(
        "--sample",
        type=float,
        default=1.0,
        help="Row-count scale factor in [0.01, 1.0] (default: 1.0 = full 1,157,500 rows).",
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Fast CI mode equivalent to --sample 0.05 (~58k rows in ~1s).",
    )
    parser.add_argument(
        "--export-parquet",
        action="store_true",
        help="Also load CSVs into ecommerce.duckdb and export data/parquet/*.parquet.",
    )
    args = parser.parse_args()

    scale = 0.05 if args.quick else args.sample
    configure_scale(scale)

    t0 = time.perf_counter()
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    random.seed(SEED)
    Faker.seed(SEED)
    fake = Faker()
    rng = np.random.default_rng(SEED)

    mode_label = f"sample={scale:.2f}" if scale < 1.0 else "full 1.16M scale"
    print(f"Generating deterministic synthetic e-commerce dataset (seed={SEED}, {mode_label})...")

    customers = generate_customers(rng, fake)
    products = generate_products(rng)
    orders, customers = generate_orders(rng, customers)
    order_items, items_net_per_order = generate_order_items(rng, orders, products)
    payments = generate_payments(rng, orders, items_net_per_order)
    events = generate_events(rng, customers)

    tables = {
        "customers": customers,
        "products": products,
        "orders": orders,
        "order_items": order_items,
        "payments": payments,
        "events": events,
    }

    total_bytes = 0
    for name, df in tables.items():
        out_path = RAW_DIR / f"{name}.csv"
        df.to_csv(out_path, index=False)
        size_mb = out_path.stat().st_size / (1024 * 1024)
        total_bytes += out_path.stat().st_size
        print(f"  [OK] {out_path.name:<18} {len(df):>9,} rows  ({size_mb:5.2f} MB)")

    if args.export_parquet:
        export_parquet_lake()

    elapsed = time.perf_counter() - t0
    print(f"Done in {elapsed:.2f}s | Total: {sum(len(d) for d in tables.values()):,} rows ({total_bytes / (1024*1024):.2f} MB CSV)")


if __name__ == "__main__":
    main()
