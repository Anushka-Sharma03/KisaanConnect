
import os
import time
from datetime import datetime

import requests
from dotenv import load_dotenv
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from database.db import get_db_connection


# Load API key from .env
load_dotenv()

API_URL = (
    "https://api.data.gov.in/resource/"
    "9ef84268-d588-465a-a308-a864a43d0070"
)


# Map official API commodity names to our existing crop names
CROP_ALIASES = {
    "bengal gram(gram)(whole)": "Chickpea",
    "gram(whole)": "Chickpea",
    "paddy(common)": "Rice",
    "paddy": "Rice",
    "maize": "Maize",
    "wheat": "Wheat",
    "soybean": "Soybean",
    "soyabean": "Soybean",
    "tomato": "Tomato"
}


# Create an API session with limited retries
def create_api_session():

    session = requests.Session()

    retry_strategy = Retry(
        total=2,
        connect=2,
        read=2,
        status=2,
        backoff_factor=2,
        status_forcelist=[500, 502, 503, 504],
        allowed_methods=["GET"]
    )

    adapter = HTTPAdapter(max_retries=retry_strategy)

    session.mount("https://", adapter)

    return session


# Fetch mandi prices from the official API
def fetch_mandi_prices(
    state=None,
    district=None,
    market=None,
    commodity=None,
    variety=None,
    grade=None,
    offset=0,
    limit=10
):

    api_key = os.getenv("DATA_GOV_API_KEY")

    if not api_key:
        raise ValueError(
            "DATA_GOV_API_KEY is missing from the .env file."
        )

    params = {
        "api-key": api_key,
        "format": "json",
        "offset": offset,
        "limit": limit
    }

    # Add optional filters
    filters = {
        "state.keyword": state,
        "district": district,
        "market": market,
        "commodity": commodity,
        "variety": variety,
        "grade": grade
    }

    for key, value in filters.items():

        if value:
            params[f"filters[{key}]"] = value

    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/json",
        "Connection": "close"
    }

    session = create_api_session()

    try:

        response = session.get(
            API_URL,
            params=params,
            headers=headers,
            timeout=(10, 30)
        )

        response.raise_for_status()

        data = response.json()

        records = data.get("records", [])

        if not isinstance(records, list):
            raise ValueError("Invalid API records format.")

        return records

    except requests.exceptions.HTTPError as error:

        if error.response is not None:
            if error.response.status_code == 429:
                raise RuntimeError(
                    "API rate limit reached. Wait before trying again."
                ) from error

        raise RuntimeError(
            f"Could not fetch mandi prices: {error}"
        ) from error

    except requests.exceptions.RequestException as error:

        raise RuntimeError(
            f"Could not fetch mandi prices: {error}"
        ) from error

    finally:
        session.close()


# Save mandi prices into MySQL
def save_mandi_prices(records):

    connection = get_db_connection()

    if connection is None:
        raise RuntimeError("Could not connect to the database.")

    cursor = None

    inserted = 0
    updated = 0
    skipped = 0

    try:

        cursor = connection.cursor()

        for record in records:

            # Extract API information
            state = record.get("state")
            district = record.get("district")
            market = record.get("market")
            commodity = record.get("commodity")
            variety = record.get("variety")
            min_price = record.get("min_price")
            max_price = record.get("max_price")
            modal_price = record.get("modal_price")
            arrival_date = record.get("arrival_date")

            # Check for incomplete records
            if not all([
                state,
                district,
                market,
                commodity,
                arrival_date,
                min_price is not None,
                max_price is not None,
                modal_price is not None
            ]):
                skipped += 1
                continue

            # Convert commodity name using aliases
            commodity = commodity.strip()

            crop_name = CROP_ALIASES.get(
                commodity.lower(),
                commodity
                )
            msp_category = {
            "wheat": "Wheat",
            "chickpea": "Gram",
            "maize": "Maize",
            "bajra(pearl millet/cumbu)": "Bajra",
            "black gram(urd beans)(whole)": "Urad"
        }.get(crop_name.strip().lower())
            # Find existing crop
            cursor.execute(
                """
                SELECT crop_id
                FROM crops
                WHERE LOWER(crop_name) = LOWER(%s)
                """,
                (crop_name,)
            )

            crop = cursor.fetchone()

            # Create crop if it does not exist
            if crop:

                crop_id = crop[0]

            else:

                cursor.execute(
                    """
                    INSERT INTO crops
                    (crop_name, crop_season)
                    VALUES (%s, %s)
                    """,
                    (crop_name, "Multiple")
                )

                crop_id = cursor.lastrowid

            # Find existing mandi
            cursor.execute(
                """
                SELECT mandi_id
                FROM mandis
                WHERE LOWER(mandi_name) = LOWER(%s)
                  AND LOWER(state) = LOWER(%s)
                  AND LOWER(district) = LOWER(%s)
                """,
                (
                    market.strip(),
                    state.strip(),
                    district.strip()
                )
            )

            mandi = cursor.fetchone()

            # Create mandi if it does not exist
            if mandi:

                mandi_id = mandi[0]

            else:

                cursor.execute(
                    """
                    INSERT INTO mandis
                    (mandi_name, state, district)
                    VALUES (%s, %s, %s)
                    """,
                    (
                        market.strip(),
                        state.strip(),
                        district.strip()
                    )
                )

                mandi_id = cursor.lastrowid

            # Convert date from DD/MM/YYYY to MySQL date
            price_date = datetime.strptime(
                arrival_date, "%d/%m/%Y"
            ).date()

            # Normalize empty variety values
            variety = variety.strip() if variety else None

            # Check whether price record already exists
            cursor.execute(
                """
                SELECT price_id
                FROM mandi_prices
                WHERE crop_id = %s
                  AND mandi_id = %s
                  AND price_date = %s
                  AND variety <=> %s
                """,
                (
                    crop_id,
                    mandi_id,
                    price_date,
                    variety
                )
            )

            existing_price = cursor.fetchone()

            if existing_price:

                # Update existing price
                cursor.execute(
                """
                UPDATE mandi_prices
                SET min_price = %s,
                    max_price = %s,
                    modal_price = %s,
                    source = %s,
                    fetched_at = CURRENT_TIMESTAMP,
                    msp_category = COALESCE(msp_category, %s)
                WHERE price_id = %s
                """,
                (
                    min_price,
                    max_price,
                    modal_price,
                    "data.gov.in - AGMARKNET",
                    msp_category,
                    existing_price[0]
                )
            )

                updated += 1

            else:

                # Insert new price
                cursor.execute(
                """
                INSERT INTO mandi_prices (
                    crop_id, mandi_id, variety,
                    min_price, max_price, modal_price,
                    price_date, source, msp_category
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    crop_id,
                    mandi_id,
                    variety,
                    min_price,
                    max_price,
                    modal_price,
                    price_date,
                    "data.gov.in - AGMARKNET",
                    msp_category
                )
            )

                inserted += 1

        connection.commit()

        return {
            "inserted": inserted,
            "updated": updated,
            "skipped": skipped
        }

    except Exception:

        connection.rollback()
        raise

    finally:

        if cursor:
            cursor.close()

        connection.close()


# Import Gujarat mandi prices page by page
def import_all_mandi_prices(max_pages=None):

    offset = 0
    batch_size = 10

    total_inserted = 0
    total_updated = 0
    total_skipped = 0
    pages_processed = 0

    while True:

        if max_pages is not None and pages_processed >= max_pages:
            break

        print(f"Fetching Gujarat prices. Offset: {offset}")

        records = fetch_mandi_prices(
            state="Gujarat",
            offset=offset,
            limit=batch_size
        )

        if not records:
            break

        result = save_mandi_prices(records)

        total_inserted += result["inserted"]
        total_updated += result["updated"]
        total_skipped += result["skipped"]

        pages_processed += 1

        print(
            f"Page {pages_processed}: "
            f"Inserted {result['inserted']}, "
            f"Updated {result['updated']}, "
            f"Skipped {result['skipped']}"
        )

        offset += len(records)

        # Pause between requests to reduce API load
        time.sleep(2)

    return {
        "pages_processed": pages_processed,
        "total_inserted": total_inserted,
        "total_updated": total_updated,
        "total_skipped": total_skipped
    }
