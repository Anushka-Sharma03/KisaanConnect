from decimal import Decimal, InvalidOperation
from database.db import get_db_connection


def save_listing(
    farmer_id,
    crop_id,
    quantity,
    unit,
    price,
    location,
    variety="",
    harvest_date="",
    quality_grade="",
    description="",
    target_pool_qty=None,
):
    if not all([farmer_id, crop_id, quantity, unit, price, location]):
        raise ValueError("Please fill in all required fields.")

    try:
        crop_id = int(crop_id)
        qty_val = Decimal(str(quantity))
        price_val = Decimal(str(price))
    except (ValueError, InvalidOperation):
        raise ValueError("Quantity and price must be valid numbers.")

    if qty_val <= 0 or price_val <= 0:
        raise ValueError("Quantity and price must be greater than zero.")

    if unit not in {"Kg", "Quintal", "Ton"}:
        raise ValueError("Invalid unit selected.")

    if len(location) > 150:
        raise ValueError("Location must be 150 characters or fewer.")

    if variety and len(variety) > 100:
        raise ValueError("Variety must be 100 characters or fewer.")

    clean_grade = quality_grade if quality_grade in {"A", "B", "C"} else None

    pool_val = None
    if target_pool_qty is not None and str(target_pool_qty).strip() != "":
        try:
            pool_val = Decimal(str(target_pool_qty))
            if pool_val <= 0:
                raise ValueError("Target truckload quantity must be greater than zero.")
        except InvalidOperation:
            raise ValueError("Target truckload quantity must be a valid number.")

    connection = get_db_connection()
    if connection is None:
        raise RuntimeError("Database connection failed.")

    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            INSERT INTO produce_listings
                (farmer_id, crop_id, variety, quantity, unit, expected_price,
                 harvest_date, quality_grade, location, description,
                 target_pool_qty, pool_status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Open')
            """,
            (
                farmer_id,
                crop_id,
                variety or None,
                qty_val,
                unit,
                price_val,
                harvest_date or None,
                clean_grade,
                location,
                description or None,
                pool_val,
            ),
        )
        connection.commit()
        return cursor.lastrowid

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()