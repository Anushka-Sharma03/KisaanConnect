
from decimal import Decimal, InvalidOperation

from database.db import get_db_connection


def save_listing(
    farmer_id,
    crop_id,
    quantity,
    unit,
    price,
    location,
    variety=None,
    harvest_date=None,
    quality_grade=None,
    description=None
):

    # Validate farmer and crop IDs
    if not str(farmer_id).isdigit() or int(farmer_id) <= 0:
        raise ValueError("Invalid farmer ID.")

    if not str(crop_id).isdigit() or int(crop_id) <= 0:
        raise ValueError("Please select a valid crop.")

    # Validate quantity and price
    try:
        quantity = Decimal(str(quantity))
        price = Decimal(str(price))
    except (InvalidOperation, ValueError):
        raise ValueError("Quantity and price must be valid numbers.")

    if not quantity.is_finite() or quantity <= 0:
        raise ValueError("Quantity must be greater than zero.")

    if not price.is_finite() or price <= 0:
        raise ValueError("Price must be greater than zero.")

    # Validate unit
    if unit not in {"Kg", "Quintal", "Ton"}:
        raise ValueError("Please select a valid unit.")

    # Validate location
    location = location.strip()

    if not location:
        raise ValueError("Location is required.")

    if len(location) > 150:
        raise ValueError("Location must be 150 characters or fewer.")

    # Validate optional fields
    variety = variety.strip() if variety else None
    description = description.strip() if description else None
    harvest_date = harvest_date or None

    if quality_grade == "":
        quality_grade = None

    if quality_grade not in {None, "A", "B", "C"}:
        raise ValueError("Please select a valid quality grade.")

    connection = get_db_connection()

    if connection is None:
        raise RuntimeError("Database connection failed.")

    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            INSERT INTO produce_listings
                (
                    farmer_id,
                    crop_id,
                    variety,
                    quantity,
                    unit,
                    expected_price,
                    harvest_date,
                    quality_grade,
                    location,
                    description
                )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                int(farmer_id),
                int(crop_id),
                variety,
                quantity,
                unit,
                price,
                harvest_date,
                quality_grade,
                location,
                description
            )
        )

        connection.commit()

        return cursor.lastrowid

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()
