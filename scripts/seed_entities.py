"""
Aegis Loop — Synthetic cardholder & merchant generator.

Generates:
  - 200 cardholders across 3 archetypes
  - 40 merchants across exactly 8 distinct MCCs

Usage:
    python scripts/seed_entities.py

Idempotent: clears existing users/merchants rows before inserting so re-runs
are safe and don't duplicate data.

Spend-magnitude assumptions
---------------------------
All figures are loosely calibrated against publicly available U.S. consumer
spending summaries (BLS Consumer Expenditure Survey, public retail-industry
averages).  They are *order-of-magnitude plausible*, NOT precise — we have
no proprietary transaction data, so don't treat the numbers as ground truth.

  Archetype                            Median txn ($)  Variance ($)
  ─────────────────────────────────────────────────────────────────
  frequent small grocery/transit        18 – 35          8 – 20
    Rationale: average U.S. grocery trip ~$30; single transit fare ~$2.75,
    but weekly passes / multi-trip top-ups cluster around $15-35.
  monthly bill-payer                    80 – 180        30 – 70
    Rationale: typical U.S. utility bill $100-150; insurance premiums and
    telecom bills land in the same band.
  occasional big-ticket shopper        150 – 500        80 – 200
    Rationale: electronics purchases average ~$200-400; department-store
    trips range widely but median sits around $150-300.

Device assumptions
------------------
Each cardholder is assigned one typical_device_id (a UUID).  A second
"roaming" device is NOT stored here — it will be expressed later through
the device_id field on individual transactions (~20 % of a user's
transactions will use a randomly generated secondary device).

PII policy
----------
All IDs are UUIDs.  No real names, addresses, card numbers, or PAN-shaped
values (no 16-digit numeric strings) appear anywhere in the output.
"""

import json
import pathlib
import random
import sqlite3
import uuid

# ---------------------------------------------------------------------------
# Reproducibility
# ---------------------------------------------------------------------------
SEED = 42
random.seed(SEED)

# ---------------------------------------------------------------------------
# MCC catalogue — exactly 8 distinct codes
# Codes are real ISO 18245 merchant category codes (public knowledge).
# ---------------------------------------------------------------------------
MCC_CATALOGUE: dict[str, list[str]] = {
    # MCC : list of synthetic merchant names
    "5411": [  # Grocery Stores, Supermarkets
        "FreshMart",
        "GreenBasket",
        "DailyHarvest Foods",
        "PantryPlus",
        "QuickGrocer",
        "ValueFresh",
    ],
    "4111": [  # Local/Suburban Commuter Transportation
        "MetroTransit",
        "CityBus Co",
        "RailPass Services",
        "UrbanRide",
    ],
    "4900": [  # Utilities — Electric, Gas, Water, Sanitary
        "BrightWatt Energy",
        "ClearWater Utilities",
        "SteadyGas Co",
        "GridLine Power",
        "AquaPure Services",
    ],
    "5812": [  # Eating Places, Restaurants
        "The Corner Bistro",
        "Sunrise Diner",
        "Noodle Junction",
        "BrewBite Cafe",
        "Flame & Fork",
        "Coastal Kitchen",
    ],
    "5311": [  # Department Stores
        "Mapleview Mall",
        "Skyline Department Store",
        "Heritage Goods",
        "Parkside Emporium",
        "CrestMart",
    ],
    "5732": [  # Electronics Stores
        "VoltEdge Electronics",
        "PixelPoint Tech",
        "CircuitNest",
        "ByteBox",
    ],
    "5541": [  # Service Stations (Gasoline)
        "SunFuel Station",
        "RoadRunner Gas",
        "PeakPetrol",
        "GreenMile Fuel",
        "EverCharge Fuel",
    ],
    "6300": [  # Insurance Sales, Underwriting, Premiums
        "ShieldSure Insurance",
        "TrustGuard Premiums",
        "SafeNet Coverage",
        "SummitLife Insurance",
        "Beacon Assurance",
    ],
}

# Sanity check: exactly 8 MCCs, at least 40 merchants total
assert len(MCC_CATALOGUE) == 8, f"Expected 8 MCCs, got {len(MCC_CATALOGUE)}"
_total_merchants = sum(len(v) for v in MCC_CATALOGUE.values())
assert _total_merchants >= 40, f"Need >=40 merchants, got {_total_merchants}"

# ---------------------------------------------------------------------------
# Archetype definitions
# ---------------------------------------------------------------------------
ARCHETYPES = {
    "frequent small grocery/transit spender": {
        "count": 80,  # 40 % of 200
        # Median grocery trip ~$30, transit fare/pass ~$15-35
        "median_spend_range": (18.0, 35.0),
        # Day-to-day variance is modest
        "spend_variance_range": (8.0, 20.0),
        # Preferred MCCs: grocery, transit, gas stations
        "preferred_mccs": ["5411", "4111", "5541"],
    },
    "monthly bill-payer": {
        "count": 70,  # 35 % of 200
        # Utility bills ~$100-150, insurance/telecom in same band
        "median_spend_range": (80.0, 180.0),
        # Bills vary somewhat month-to-month
        "spend_variance_range": (30.0, 70.0),
        # Preferred MCCs: utilities, insurance, restaurants (discretionary)
        "preferred_mccs": ["4900", "6300", "5812"],
    },
    "occasional big-ticket shopper": {
        "count": 50,  # 25 % of 200
        # Electronics avg ~$200-400, department stores ~$150-300
        "median_spend_range": (150.0, 500.0),
        # High variance — purchases are infrequent and range widely
        "spend_variance_range": (80.0, 200.0),
        # Preferred MCCs: department stores, electronics, restaurants
        "preferred_mccs": ["5311", "5732", "5812"],
    },
}

# Verify we'll produce exactly 200 cardholders
assert sum(a["count"] for a in ARCHETYPES.values()) == 200


# ---------------------------------------------------------------------------
# Generators
# ---------------------------------------------------------------------------
def _uuid() -> str:
    """Return a new random UUID (v4) as a string — no PAN-shaped values."""
    return str(uuid.uuid4())


def generate_users() -> list[dict]:
    """Create 200 synthetic cardholders."""
    users: list[dict] = []
    for archetype_name, params in ARCHETYPES.items():
        for _ in range(params["count"]):
            median = round(random.uniform(*params["median_spend_range"]), 2)
            variance = round(random.uniform(*params["spend_variance_range"]), 2)
            users.append(
                {
                    "id": _uuid(),
                    "archetype": archetype_name,
                    "median_spend": median,
                    "spend_variance": variance,
                    # Store top 3 MCCs as a JSON array string
                    "top_mccs": json.dumps(params["preferred_mccs"]),
                    # One typical device per cardholder (UUID, not a PAN)
                    "typical_device_id": _uuid(),
                }
            )
    random.shuffle(users)
    return users


def generate_merchants() -> list[dict]:
    """Create 40 merchants across exactly 8 MCCs."""
    merchants: list[dict] = []
    all_merchants: list[tuple[str, str]] = []  # (mcc, name)
    for mcc, names in MCC_CATALOGUE.items():
        for name in names:
            all_merchants.append((mcc, name))

    # Take exactly 40 (we have >=40 in the catalogue)
    random.shuffle(all_merchants)
    selected = all_merchants[:40]

    # Guarantee all 8 MCCs are represented: pick one per MCC first, then fill
    mcc_set = set()
    guaranteed: list[tuple[str, str]] = []
    remainder: list[tuple[str, str]] = []
    for mcc, name in all_merchants:
        if mcc not in mcc_set:
            guaranteed.append((mcc, name))
            mcc_set.add(mcc)
        else:
            remainder.append((mcc, name))

    random.shuffle(remainder)
    selected = guaranteed + remainder[: 40 - len(guaranteed)]
    random.shuffle(selected)

    for mcc, name in selected:
        merchants.append({"id": _uuid(), "mcc": mcc, "name": name})

    return merchants


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------
def seed(db_path: str | pathlib.Path) -> None:
    """Insert generated users and merchants into the database."""
    users = generate_users()
    merchants = generate_merchants()

    conn = sqlite3.connect(str(db_path))
    try:
        # Idempotent: clear existing rows so re-runs don't duplicate
        conn.execute("DELETE FROM users")
        conn.execute("DELETE FROM merchants")

        conn.executemany(
            "INSERT INTO users (id, archetype, median_spend, spend_variance, "
            "top_mccs, typical_device_id) VALUES (?, ?, ?, ?, ?, ?)",
            [
                (
                    u["id"],
                    u["archetype"],
                    u["median_spend"],
                    u["spend_variance"],
                    u["top_mccs"],
                    u["typical_device_id"],
                )
                for u in users
            ],
        )

        conn.executemany(
            "INSERT INTO merchants (id, mcc, name) VALUES (?, ?, ?)",
            [(m["id"], m["mcc"], m["name"]) for m in merchants],
        )

        conn.commit()

        # --- Verification summary ---
        user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        archetype_counts = conn.execute(
            "SELECT archetype, COUNT(*) FROM users GROUP BY archetype ORDER BY archetype"
        ).fetchall()
        merchant_count = conn.execute("SELECT COUNT(*) FROM merchants").fetchone()[0]
        mcc_count = conn.execute(
            "SELECT COUNT(DISTINCT mcc) FROM merchants"
        ).fetchone()[0]
        device_check = conn.execute(
            "SELECT COUNT(*) FROM users WHERE typical_device_id IS NULL"
        ).fetchone()[0]

        print(f"[OK] Seeded {user_count} users:")
        for arch, cnt in archetype_counts:
            print(f"     {arch}: {cnt}")
        print(f"[OK] Seeded {merchant_count} merchants across {mcc_count} MCCs")
        if device_check == 0:
            print("[OK] Every user has a typical_device_id")
        else:
            print(f"[WARN] {device_check} users missing typical_device_id")

    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    root = pathlib.Path(__file__).resolve().parent.parent
    db_path = root / "data" / "aegis.db"

    if not db_path.exists():
        print("[INFO] Database not found — running init_db first...")
        from init_db import init_db

        init_db()

    seed(db_path)
