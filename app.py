from flask import Flask, render_template, request, session, redirect, url_for, flash
from werkzeug.security import generate_password_hash, check_password_hash
from mysql.connector import IntegrityError
from database.db import get_db_connection
from routes.listings import save_listing
from decimal import Decimal, InvalidOperation

app = Flask(__name__)
app.secret_key = "kisaanconnect-dev-secret-change-before-deployment"


# =========================================================
# HOME & AUTHENTICATION
# =========================================================

@app.route("/")
def home():
    # Logged-in users go straight to their role dashboard
    if session.get("user_id"):
        if session.get("role") == "farmer":
            return redirect(url_for("farmer_dashboard"))
        elif session.get("role") == "buyer":
            return redirect(url_for("buyer_dashboard"))

    return render_template("index.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("home"))

    if request.method == "POST":
        login_id = request.form.get("login_id", "").strip()
        password = request.form.get("password", "")

        if not login_id or not password:
            return render_template(
                "login.html",
                message="Please enter your email/phone and password."
            )

        connection = get_db_connection()
        if connection is None:
            return "Database connection failed.", 500

        cursor = connection.cursor(dictionary=True)

        try:
            cursor.execute(
                """
                SELECT user_id, name, email, phone, password_hash, role
                FROM users
                WHERE email = %s OR phone = %s
                """,
                (login_id.lower(), login_id),
            )
            user = cursor.fetchone()

            if user is None or not check_password_hash(user["password_hash"], password):
                return render_template(
                    "login.html",
                    message="Invalid email/phone or password."
                )

            session["user_id"] = user["user_id"]
            session["name"] = user["name"]
            session["role"] = user["role"]

            flash(f"Welcome back, {user['name']}!", "success")

            if user["role"] == "farmer":
                return redirect(url_for("farmer_dashboard"))
            elif user["role"] == "buyer":
                return redirect(url_for("buyer_dashboard"))
            return redirect(url_for("home"))

        finally:
            cursor.close()
            connection.close()

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("home"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("home"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        role = request.form.get("role", "")

        if not all([name, email, phone, password, confirm_password, role]):
            return render_template(
                "register.html",
                message="Please fill in all required fields."
            )

        if not phone.isdigit() or len(phone) != 10:
            return render_template(
                "register.html",
                message="Please enter a valid 10-digit phone number."
            )

        if password != confirm_password:
            return render_template(
                "register.html",
                message="Passwords do not match."
            )

        if role not in {"farmer", "buyer"}:
            return render_template(
                "register.html",
                message="Please select Farmer or Buyer."
            )

        password_hash = generate_password_hash(password)

        connection = get_db_connection()
        if connection is None:
            return "Could not connect to the database.", 500

        cursor = connection.cursor()

        try:
            cursor.execute(
                """
                INSERT INTO users (name, email, phone, password_hash, role, state)
                VALUES (%s, %s, %s, %s, %s, 'Gujarat')
                """,
                (name, email, phone, password_hash, role),
            )
            connection.commit()
            flash("Account created successfully! Please sign in.", "success")
            return redirect(url_for("login"))

        except IntegrityError:
            connection.rollback()
            return render_template(
                "register.html",
                message="Email or phone number is already registered."
            )

        finally:
            cursor.close()
            connection.close()

    return render_template("register.html")


# =========================================================
# USER PROFILE & CONTACT US
# =========================================================

@app.route("/profile", methods=["GET", "POST"])
def profile():
    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip().lower()
            phone = request.form.get("phone", "").strip()
            state = request.form.get("state", "Gujarat").strip() or "Gujarat"
            district = request.form.get("district", "").strip() or None
            village = request.form.get("village", "").strip() or None
            pincode = request.form.get("pincode", "").strip() or None

            if not name or not email or not phone:
                flash("Name, email, and phone number are required.", "danger")
            elif not phone.isdigit() or len(phone) != 10:
                flash("Please enter a valid 10-digit phone number.", "danger")
            elif pincode and (not pincode.isdigit() or len(pincode) != 6):
                flash("Pincode must be a 6-digit number.", "danger")
            else:
                try:
                    cursor.execute(
                        """
                        UPDATE users
                        SET name = %s,
                            email = %s,
                            phone = %s,
                            state = %s,
                            district = %s,
                            village = %s,
                            pincode = %s
                        WHERE user_id = %s
                        """,
                        (
                            name, email, phone, state,
                            district, village, pincode,
                            session["user_id"]
                        )
                    )
                    connection.commit()
                    session["name"] = name
                    flash("Profile updated successfully.", "success")
                    return redirect(url_for("profile"))

                except IntegrityError:
                    connection.rollback()
                    flash("That email or phone number is already used by another account.", "danger")

        cursor.execute(
            """
            SELECT user_id, name, email, phone, role, state, district, village, pincode, created_at
            FROM users
            WHERE user_id = %s
            """,
            (session["user_id"],)
        )
        user = cursor.fetchone()
        return render_template("profile.html", user=user)

    finally:
        cursor.close()
        connection.close()


@app.route("/contact", methods=["POST"])
def contact():
    name = request.form.get("name", "").strip()
    message = request.form.get("message", "").strip()

    if not name or not message:
        flash("Please enter your name and message before submitting.", "warning")
    else:
        flash(f"Thank you, {name}! Your message has been received by the KisaanConnect team.", "success")

    return redirect(request.referrer or url_for("home"))


# =========================================================
# DASHBOARDS (WITH LIVE DATABASE STATS)
# =========================================================

@app.route("/farmer-dashboard")
def farmer_dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "farmer":
        return redirect(url_for("buyer_dashboard"))

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        farmer_id = session["user_id"]

        cursor.execute(
            "SELECT COUNT(*) AS cnt FROM produce_listings WHERE farmer_id = %s AND status = 'Available'",
            (farmer_id,)
        )
        active_listings = cursor.fetchone()["cnt"]

        cursor.execute(
            """
            SELECT COUNT(*) AS cnt
            FROM buyer_enquiries be
            JOIN produce_listings pl ON be.listing_id = pl.listing_id
            WHERE pl.farmer_id = %s AND be.status = 'Pending'
            """,
            (farmer_id,)
        )
        pending_enquiries = cursor.fetchone()["cnt"]

        cursor.execute(
            "SELECT COUNT(*) AS cnt FROM buyer_requirements WHERE status = 'Open'"
        )
        open_requirements = cursor.fetchone()["cnt"]

        cursor.execute(
            """
            SELECT COUNT(*) AS cnt
            FROM produce_listings
            WHERE farmer_id = %s AND target_pool_qty IS NOT NULL AND pool_status = 'Ready to Dispatch'
            """,
            (farmer_id,)
        )
        ready_batches = cursor.fetchone()["cnt"]

        stats = {
            "active_listings": active_listings,
            "pending_enquiries": pending_enquiries,
            "open_requirements": open_requirements,
            "ready_batches": ready_batches,
        }

        return render_template("farmer-dashboard.html", stats=stats)

    finally:
        cursor.close()
        connection.close()


@app.route("/buyer-dashboard")
def buyer_dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "buyer":
        return redirect(url_for("farmer_dashboard"))

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        buyer_id = session["user_id"]

        cursor.execute(
            "SELECT COUNT(*) AS cnt FROM produce_listings WHERE status = 'Available'"
        )
        available_crops = cursor.fetchone()["cnt"]

        cursor.execute(
            "SELECT COUNT(*) AS cnt FROM buyer_enquiries WHERE buyer_id = %s",
            (buyer_id,)
        )
        total_enquiries = cursor.fetchone()["cnt"]

        cursor.execute(
            "SELECT COUNT(*) AS cnt FROM buyer_enquiries WHERE buyer_id = %s AND status = 'Accepted'",
            (buyer_id,)
        )
        accepted_enquiries = cursor.fetchone()["cnt"]

        cursor.execute(
            "SELECT COUNT(*) AS cnt FROM buyer_requirements WHERE buyer_id = %s AND status = 'Open'",
            (buyer_id,)
        )
        open_requirements = cursor.fetchone()["cnt"]

        stats = {
            "available_crops": available_crops,
            "total_enquiries": total_enquiries,
            "accepted_enquiries": accepted_enquiries,
            "open_requirements": open_requirements,
        }

        return render_template("buyer-dashboard.html", stats=stats)

    finally:
        cursor.close()
        connection.close()


# =========================================================
# FARMER LISTINGS & REGIONAL BULK POOLING
# =========================================================

@app.route("/add-listing", methods=["GET", "POST"])
def add_listing():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "farmer":
        flash("Only farmers can add crop listings.", "danger")
        return redirect(url_for("home"))

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("SELECT crop_id, crop_name FROM crops ORDER BY crop_name")
        crops = cursor.fetchall()
    finally:
        cursor.close()
        connection.close()

    message = ""

    if request.method == "POST":
        crop_id = request.form.get("crop_id", "")
        variety = request.form.get("variety", "").strip()
        quantity = request.form.get("quantity", "")
        unit = request.form.get("unit", "")
        price = request.form.get("expected_price", "")
        location = request.form.get("location", "").strip()
        harvest_date = request.form.get("harvest_date", "")
        quality_grade = request.form.get("quality_grade", "")
        description = request.form.get("description", "").strip()
        target_pool_qty = request.form.get("target_pool_qty", "").strip() or None

        try:
            listing_id = save_listing(
                farmer_id=session["user_id"],
                crop_id=crop_id,
                quantity=quantity,
                unit=unit,
                price=price,
                location=location,
                variety=variety,
                harvest_date=harvest_date,
                quality_grade=quality_grade,
                description=description,
                target_pool_qty=target_pool_qty,
            )
            flash(f"Crop listing #{listing_id} published successfully!", "success")
            return redirect(url_for("my_listings"))

        except ValueError as error:
            message = str(error)
        except Exception as error:
            print(f"Listing creation error: {error}")
            message = "Could not create listing. Please try again."

    return render_template("add_listing.html", crops=crops, message=message)

@app.route("/my-listings")
def my_listings():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "farmer":
        flash("Only farmers can view crop listings.", "danger")
        return redirect(url_for("home"))

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                pl.listing_id,
                c.crop_name,
                pl.quantity,
                pl.unit,
                pl.expected_price,
                pl.location,
                pl.variety,
                pl.harvest_date,
                pl.quality_grade,
                pl.description,
                pl.status,
                pl.target_pool_qty,
                pl.pool_status,
                COALESCE((
                    SELECT SUM(be.offered_quantity)
                    FROM buyer_enquiries be
                    WHERE be.listing_id = pl.listing_id AND be.status = 'Accepted'
                ), 0) AS booked_qty,
                (
                    SELECT COUNT(DISTINCT be.buyer_id)
                    FROM buyer_enquiries be
                    WHERE be.listing_id = pl.listing_id AND be.status = 'Accepted'
                ) AS booked_buyers_count
            FROM produce_listings AS pl
            JOIN crops AS c
                ON pl.crop_id = c.crop_id
            WHERE pl.farmer_id = %s
            ORDER BY pl.created_at DESC
            """,
            (session["user_id"],)
        )
        listings = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template("my_listings.html", listings=listings)


@app.route("/release-batch/<int:listing_id>", methods=["POST"])
def release_batch(listing_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "farmer":
        flash("Access denied.", "danger")
        return redirect(url_for("home"))

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                pl.target_pool_qty,
                pl.pool_status,
                pl.unit,
                COALESCE((
                    SELECT SUM(be.offered_quantity)
                    FROM buyer_enquiries be
                    WHERE be.listing_id = pl.listing_id AND be.status = 'Accepted'
                ), 0) AS booked_qty
            FROM produce_listings pl
            WHERE pl.listing_id = %s AND pl.farmer_id = %s
            """,
            (listing_id, session["user_id"]),
        )
        batch = cursor.fetchone()

        if batch is None or batch["target_pool_qty"] is None:
            flash("Truckload batch not found.", "warning")
            return redirect(url_for("my_listings"))

        if batch["pool_status"] != "Open":
            flash("This batch has already been released.", "info")
            return redirect(url_for("my_listings"))

        booked = Decimal(str(batch["booked_qty"]))
        target = Decimal(str(batch["target_pool_qty"]))

        if booked < target:
            remaining = target - booked
            flash(
                f"Target not reached yet. You still need {remaining} {batch['unit']} booked before releasing this truckload.",
                "warning",
            )
            return redirect(url_for("my_listings"))

        cursor.execute(
            """
            UPDATE produce_listings
            SET pool_status = 'Ready to Dispatch'
            WHERE listing_id = %s AND farmer_id = %s AND pool_status = 'Open'
            """,
            (listing_id, session["user_id"]),
        )
        connection.commit()
        flash("Truckload target met and batch released! Booked buyers now see Ready to Dispatch.", "success")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("my_listings"))


@app.route("/cancel-listing/<int:listing_id>", methods=["POST"])
def cancel_listing(listing_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "farmer":
        flash("Access denied.", "danger")
        return redirect(url_for("home"))

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            UPDATE produce_listings
            SET status = 'Cancelled'
            WHERE listing_id = %s
              AND farmer_id = %s
              AND status = 'Available'
            """,
            (listing_id, session["user_id"])
        )
        connection.commit()

        if cursor.rowcount == 0:
            flash("Listing not found or cannot be cancelled.", "warning")
        else:
            flash("Listing cancelled.", "info")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("my_listings"))


@app.route("/edit-listing/<int:listing_id>", methods=["GET", "POST"])
def edit_listing(listing_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "farmer":
        flash("Access denied.", "danger")
        return redirect(url_for("home"))

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT *
            FROM produce_listings
            WHERE listing_id = %s
              AND farmer_id = %s
              AND status = 'Available'
            """,
            (listing_id, session["user_id"])
        )
        listing = cursor.fetchone()

        if listing is None:
            flash("Listing not found or cannot be edited.", "warning")
            return redirect(url_for("my_listings"))

        cursor.execute("SELECT crop_id, crop_name FROM crops ORDER BY crop_name")
        crops = cursor.fetchall()

        if request.method == "POST":
            crop_id = request.form.get("crop_id", "")
            variety = request.form.get("variety", "").strip()
            quantity = request.form.get("quantity", "")
            unit = request.form.get("unit", "")
            price = request.form.get("expected_price", "")
            location = request.form.get("location", "").strip()
            harvest_date = request.form.get("harvest_date", "") or None
            quality_grade = request.form.get("quality_grade", "") or None
            description = request.form.get("description", "").strip() or None
            target_pool_raw = request.form.get("target_pool_qty", "").strip()

            if not all([crop_id, quantity, unit, price, location]):
                flash("Please fill in all required fields.", "danger")
                return render_template("edit_listing.html", listing=listing, crops=crops)

            try:
                quantity = float(quantity)
                price = float(price)
                target_pool_qty = float(target_pool_raw) if target_pool_raw else None
            except ValueError:
                flash("Quantity and price must be valid numbers.", "danger")
                return render_template("edit_listing.html", listing=listing, crops=crops)

            if quantity <= 0 or price <= 0 or (target_pool_qty is not None and target_pool_qty <= 0):
                flash("Quantity and price must be greater than zero.", "danger")
                return render_template("edit_listing.html", listing=listing, crops=crops)

            if unit not in {"Kg", "Quintal", "Ton"}:
                flash("Invalid unit selected.", "danger")
                return render_template("edit_listing.html", listing=listing, crops=crops)

            if not crop_id.isdigit() or not any(str(crop["crop_id"]) == crop_id for crop in crops):
                flash("Please select a valid crop.", "danger")
                return render_template("edit_listing.html", listing=listing, crops=crops)

            if quality_grade not in {None, "A", "B", "C"}:
                flash("Invalid quality grade.", "danger")
                return render_template("edit_listing.html", listing=listing, crops=crops)

            cursor.execute(
                """
                UPDATE produce_listings
                SET crop_id = %s,
                    variety = %s,
                    quantity = %s,
                    unit = %s,
                    expected_price = %s,
                    harvest_date = %s,
                    quality_grade = %s,
                    location = %s,
                    description = %s,
                    target_pool_qty = %s
                WHERE listing_id = %s
                  AND farmer_id = %s
                  AND status = 'Available'
                """,
                (
                    int(crop_id), variety or None, quantity, unit, price,
                    harvest_date, quality_grade, location, description,
                    target_pool_qty, listing_id, session["user_id"]
                )
            )
            connection.commit()
            flash("Listing updated successfully.", "success")
            return redirect(url_for("my_listings"))

        return render_template("edit_listing.html", listing=listing, crops=crops)

    finally:
        cursor.close()
        connection.close()


# =========================================================
# BUYER BROWSING (WITH LIVE MANDI PRICE & POOL PROGRESS)
# =========================================================

@app.route("/available-listings")
def available_listings():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "buyer":
        flash("Only buyers can browse crop listings.", "danger")
        return redirect(url_for("home"))

    search_crop = request.args.get("crop", "").strip()
    search_location = request.args.get("location", "").strip()
    sort_order = request.args.get("sort", "low")

    if sort_order not in {"low", "high"}:
        sort_order = "low"

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        query = """
            SELECT
                pl.listing_id,
                c.crop_name,
                pl.variety,
                pl.quantity,
                pl.unit,
                pl.expected_price,
                pl.harvest_date,
                pl.quality_grade,
                pl.location,
                pl.description,
                pl.target_pool_qty,
                pl.pool_status,
                u.name AS farmer_name,
                (
                    SELECT ROUND(AVG(mp.modal_price), 2)
                    FROM mandi_prices mp
                    JOIN mandis m ON mp.mandi_id = m.mandi_id
                    WHERE mp.crop_id = pl.crop_id
                      AND m.state = 'Gujarat'
                      AND mp.price_date = (
                          SELECT MAX(mp2.price_date)
                          FROM mandi_prices mp2
                          JOIN mandis m2 ON mp2.mandi_id = m2.mandi_id
                          WHERE mp2.crop_id = pl.crop_id
                            AND m2.state = 'Gujarat'
                      )
                ) AS mandi_avg_price,
                COALESCE((
                    SELECT SUM(be.offered_quantity)
                    FROM buyer_enquiries be
                    WHERE be.listing_id = pl.listing_id AND be.status = 'Accepted'
                ), 0) AS booked_qty,
                (
                    SELECT COUNT(DISTINCT be.buyer_id)
                    FROM buyer_enquiries be
                    WHERE be.listing_id = pl.listing_id AND be.status = 'Accepted'
                ) AS booked_buyers_count
            FROM produce_listings AS pl
            JOIN crops AS c ON pl.crop_id = c.crop_id
            JOIN users AS u ON pl.farmer_id = u.user_id
            WHERE pl.status = 'Available'
        """

        values = []

        if search_crop:
            query += " AND c.crop_name LIKE %s"
            values.append(f"%{search_crop}%")

        if search_location:
            query += " AND pl.location LIKE %s"
            values.append(f"%{search_location}%")

        if sort_order == "low":
            query += " ORDER BY pl.expected_price ASC"
        else:
            query += " ORDER BY pl.expected_price DESC"

        cursor.execute(query, tuple(values))
        listings = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "available_listings.html",
        listings=listings,
        search_crop=search_crop,
        search_location=search_location,
        sort_order=sort_order,
    )

# =========================================================
# ENQUIRIES & DIRECT CONTACT UNLOCK (PHONE + EMAIL)
# =========================================================

@app.route("/send-enquiry/<int:listing_id>", methods=["GET", "POST"])
def send_enquiry(listing_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "buyer":
        flash("Only buyers can send enquiries or book crops.", "danger")
        return redirect(url_for("home"))

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                pl.listing_id,
                pl.quantity,
                pl.unit,
                pl.expected_price,
                pl.location,
                pl.target_pool_qty,
                pl.pool_status,
                c.crop_name,
                u.name AS farmer_name
            FROM produce_listings AS pl
            JOIN crops AS c ON pl.crop_id = c.crop_id
            JOIN users AS u ON pl.farmer_id = u.user_id
            WHERE pl.listing_id = %s AND pl.status = 'Available'
            """,
            (listing_id,)
        )
        listing = cursor.fetchone()

        if listing is None:
            flash("Crop listing not found or unavailable.", "warning")
            return redirect(url_for("available_listings"))

        if request.method == "POST":
            quantity_input = request.form.get("offered_quantity", "")
            offered_unit = request.form.get("offered_unit", "")
            price_input = request.form.get("offered_price", "")
            message = request.form.get("message", "").strip()

            try:
                offered_quantity = Decimal(quantity_input)
                offered_price = Decimal(price_input)
                if not offered_quantity.is_finite() or not offered_price.is_finite():
                    raise ValueError("Invalid quantity or price.")
            except (InvalidOperation, ValueError):
                return render_template(
                    "send_enquiry.html",
                    listing=listing,
                    message="Please enter valid quantity and price."
                )

            if offered_quantity <= 0 or offered_price <= 0:
                return render_template(
                    "send_enquiry.html",
                    listing=listing,
                    message="Quantity and price must be greater than zero."
                )

            if offered_unit != listing["unit"]:
                return render_template(
                    "send_enquiry.html",
                    listing=listing,
                    message="Please select the correct quantity unit."
                )

            if offered_quantity > Decimal(str(listing["quantity"])):
                return render_template(
                    "send_enquiry.html",
                    listing=listing,
                    message="Requested quantity exceeds available quantity."
                )

            cursor.execute(
                """
                INSERT INTO buyer_enquiries
                    (listing_id, buyer_id, offered_quantity, offered_price, message)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (listing_id, session["user_id"], offered_quantity, offered_price, message or None)
            )
            connection.commit()

            flash("Your crop booking/enquiry was sent to the farmer!", "success")
            return redirect(url_for("my_enquiries"))

        return render_template("send_enquiry.html", listing=listing, message="")

    except Exception as error:
        connection.rollback()
        print(f"Enquiry error: {error}")
        flash("Could not submit enquiry. Please try again.", "danger")
        return redirect(url_for("available_listings"))

    finally:
        cursor.close()
        connection.close()


@app.route("/received-enquiries")
def received_enquiries():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "farmer":
        flash("Only farmers can view received enquiries.", "danger")
        return redirect(url_for("home"))

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                be.enquiry_id,
                c.crop_name,
                buyer.name AS buyer_name,
                buyer.phone AS buyer_phone,
                buyer.email AS buyer_email,
                buyer.district AS buyer_district,
                be.offered_quantity,
                pl.unit,
                pl.location AS listing_location,
                pl.pool_status,
                be.offered_price,
                be.message,
                be.status,
                be.created_at
            FROM buyer_enquiries AS be
            JOIN produce_listings AS pl ON be.listing_id = pl.listing_id
            JOIN crops AS c ON pl.crop_id = c.crop_id
            JOIN users AS buyer ON be.buyer_id = buyer.user_id
            WHERE pl.farmer_id = %s
            ORDER BY be.created_at DESC
            """,
            (session["user_id"],)
        )
        enquiries = cursor.fetchall()
        return render_template("received_enquiries.html", enquiries=enquiries)

    finally:
        cursor.close()
        connection.close()


@app.route("/respond-enquiry/<int:enquiry_id>", methods=["POST"])
def respond_enquiry(enquiry_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "farmer":
        flash("Access denied.", "danger")
        return redirect(url_for("home"))

    action = request.form.get("action")
    if action not in ("Accepted", "Rejected"):
        flash("Invalid action.", "danger")
        return redirect(url_for("received_enquiries"))

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                be.enquiry_id,
                be.offered_quantity,
                be.status AS enquiry_status,
                pl.listing_id,
                pl.quantity AS available_quantity,
                pl.unit,
                pl.status AS listing_status
            FROM buyer_enquiries AS be
            JOIN produce_listings AS pl ON be.listing_id = pl.listing_id
            WHERE be.enquiry_id = %s AND pl.farmer_id = %s
            FOR UPDATE
            """,
            (enquiry_id, session["user_id"])
        )
        enquiry = cursor.fetchone()

        if enquiry is None:
            connection.rollback()
            flash("Enquiry not found.", "warning")
            return redirect(url_for("received_enquiries"))

        if enquiry["enquiry_status"] != "Pending":
            connection.rollback()
            flash("This enquiry has already been responded to.", "info")
            return redirect(url_for("received_enquiries"))

        if action == "Accepted":
            requested = Decimal(str(enquiry["offered_quantity"]))
            available = Decimal(str(enquiry["available_quantity"]))

            if requested <= 0 or requested > available:
                connection.rollback()
                flash("Insufficient available quantity to accept this enquiry.", "danger")
                return redirect(url_for("received_enquiries"))

            remaining = available - requested
            new_listing_status = "Sold" if remaining == 0 else "Available"

            cursor.execute(
                """
                UPDATE produce_listings
                SET quantity = %s, status = %s
                WHERE listing_id = %s
                """,
                (remaining, new_listing_status, enquiry["listing_id"])
            )

        cursor.execute(
            "UPDATE buyer_enquiries SET status = %s WHERE enquiry_id = %s",
            (action, enquiry_id)
        )
        connection.commit()

        flash(f"Enquiry marked as {action}.", "success" if action == "Accepted" else "info")
        return redirect(url_for("received_enquiries"))

    except Exception as error:
        connection.rollback()
        print(f"Enquiry response error: {error}")
        flash("Could not update enquiry status.", "danger")
        return redirect(url_for("received_enquiries"))

    finally:
        cursor.close()
        connection.close()


@app.route("/my-enquiries")
def my_enquiries():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "buyer":
        flash("Only buyers can view their enquiries.", "danger")
        return redirect(url_for("home"))

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                be.enquiry_id,
                c.crop_name,
                farmer.name AS farmer_name,
                farmer.phone AS farmer_phone,
                farmer.email AS farmer_email,
                be.offered_quantity,
                pl.unit,
                pl.location AS listing_location,
                pl.target_pool_qty,
                pl.pool_status,
                be.offered_price,
                be.message,
                be.status,
                be.created_at
            FROM buyer_enquiries AS be
            JOIN produce_listings AS pl ON be.listing_id = pl.listing_id
            JOIN crops AS c ON pl.crop_id = c.crop_id
            JOIN users AS farmer ON pl.farmer_id = farmer.user_id
            WHERE be.buyer_id = %s
            ORDER BY be.created_at DESC
            """,
            (session["user_id"],)
        )
        enquiries = cursor.fetchall()
        return render_template("my_enquiries.html", enquiries=enquiries)

    finally:
        cursor.close()
        connection.close()


# =========================================================
# BUYER REQUIREMENTS & FARMER OFFERS ON REQUIREMENTS
# =========================================================

@app.route("/post-requirement", methods=["GET", "POST"])
def post_requirement():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "buyer":
        flash("Only buyers can post crop requirements.", "danger")
        return redirect(url_for("home"))

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("SELECT crop_id, crop_name FROM crops ORDER BY crop_name")
        crops = cursor.fetchall()

        if request.method == "POST":
            crop_id = request.form.get("crop_id", type=int)
            quantity = request.form.get("quantity", type=float)
            unit = request.form.get("unit")
            price = request.form.get("expected_price") or None
            location = request.form.get("location", "").strip()
            required_date = request.form.get("required_date")
            description = request.form.get("description", "").strip()

            if (
                not crop_id
                or quantity is None
                or quantity <= 0
                or unit not in {"Kg", "Quintal", "Ton"}
                or not location
                or not required_date
            ):
                return render_template(
                    "post_requirement.html",
                    crops=crops,
                    message="Please enter valid required details."
                )

            cursor.execute(
                """
                INSERT INTO buyer_requirements
                    (buyer_id, crop_id, quantity, unit, expected_price, location, required_date, description)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (session["user_id"], crop_id, quantity, unit, price, location, required_date, description)
            )
            connection.commit()
            flash("Requirement posted! Farmers across Gujarat can now send you offers.", "success")
            return redirect(url_for("my_requirements"))

        return render_template("post_requirement.html", crops=crops)

    finally:
        cursor.close()
        connection.close()


@app.route("/my-requirements")
def my_requirements():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "buyer":
        flash("Only buyers can view their posted requirements.", "danger")
        return redirect(url_for("home"))

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                br.requirement_id,
                c.crop_name,
                br.quantity,
                br.unit,
                br.expected_price,
                br.location,
                br.required_date,
                br.description,
                br.status,
                br.created_at
            FROM buyer_requirements br
            JOIN crops c ON br.crop_id = c.crop_id
            WHERE br.buyer_id = %s
            ORDER BY br.created_at DESC
            """,
            (session["user_id"],)
        )
        requirements = cursor.fetchall()

        cursor.execute(
            """
            SELECT
                ro.offer_id,
                ro.requirement_id,
                ro.offered_quantity,
                ro.offered_price,
                ro.message,
                ro.status,
                ro.created_at,
                u.name AS farmer_name,
                u.phone AS farmer_phone,
                u.email AS farmer_email,
                c.crop_name,
                br.unit
            FROM requirement_offers ro
            JOIN buyer_requirements br ON ro.requirement_id = br.requirement_id
            JOIN crops c ON br.crop_id = c.crop_id
            JOIN users u ON ro.farmer_id = u.user_id
            WHERE br.buyer_id = %s
            ORDER BY ro.created_at DESC
            """,
            (session["user_id"],)
        )
        offers = cursor.fetchall()

        return render_template("my_requirements.html", requirements=requirements, offers=offers)

    finally:
        cursor.close()
        connection.close()


@app.route("/close-requirement/<int:requirement_id>", methods=["POST"])
def close_requirement(requirement_id):
    if "user_id" not in session or session.get("role") != "buyer":
        return redirect(url_for("login"))

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            UPDATE buyer_requirements
            SET status = 'Closed'
            WHERE requirement_id = %s AND buyer_id = %s
            """,
            (requirement_id, session["user_id"])
        )
        connection.commit()
        flash("Requirement marked as Closed.", "info")
    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("my_requirements"))


@app.route("/buyer-requirements")
def buyer_requirements():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "farmer":
        flash("Only farmers can view buyer requirements.", "danger")
        return redirect(url_for("home"))

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                br.requirement_id,
                c.crop_name,
                u.name AS buyer_name,
                br.quantity,
                br.unit,
                br.expected_price,
                br.location,
                br.required_date,
                br.description
            FROM buyer_requirements br
            JOIN crops c ON br.crop_id = c.crop_id
            JOIN users u ON br.buyer_id = u.user_id
            WHERE br.status = 'Open'
            ORDER BY br.created_at DESC
            """
        )
        requirements = cursor.fetchall()

        # Also fetch offers this farmer has already sent so they can see status & unlocked contact
        cursor.execute(
            """
            SELECT
                ro.offer_id,
                ro.offered_quantity,
                ro.offered_price,
                ro.message,
                ro.status,
                ro.created_at,
                c.crop_name,
                br.unit,
                br.location,
                u.name AS buyer_name,
                u.phone AS buyer_phone,
                u.email AS buyer_email
            FROM requirement_offers ro
            JOIN buyer_requirements br ON ro.requirement_id = br.requirement_id
            JOIN crops c ON br.crop_id = c.crop_id
            JOIN users u ON br.buyer_id = u.user_id
            WHERE ro.farmer_id = %s
            ORDER BY ro.created_at DESC
            """,
            (session["user_id"],)
        )
        my_offers = cursor.fetchall()

        return render_template(
            "buyer_requirements.html",
            requirements=requirements,
            my_offers=my_offers
        )

    finally:
        cursor.close()
        connection.close()


@app.route("/offer-requirement/<int:requirement_id>", methods=["POST"])
def offer_requirement(requirement_id):
    if "user_id" not in session or session.get("role") != "farmer":
        return redirect(url_for("login"))

    qty_raw = request.form.get("offered_quantity", "")
    price_raw = request.form.get("offered_price", "")
    message = request.form.get("message", "").strip()

    try:
        offered_quantity = Decimal(qty_raw)
        offered_price = Decimal(price_raw)
        if offered_quantity <= 0 or offered_price <= 0:
            raise ValueError()
    except (InvalidOperation, ValueError):
        flash("Please enter a valid positive quantity and price for your offer.", "danger")
        return redirect(url_for("buyer_requirements"))

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT quantity, unit, status
            FROM buyer_requirements
            WHERE requirement_id = %s
            """,
            (requirement_id,),
        )
        req = cursor.fetchone()

        if req is None or req["status"] != "Open":
            flash("This requirement is no longer open for offers.", "warning")
            return redirect(url_for("buyer_requirements"))

        if offered_quantity > Decimal(str(req["quantity"])):
            flash(
                f"You cannot offer more than the remaining required quantity ({req['quantity']} {req['unit']}).",
                "danger",
            )
            return redirect(url_for("buyer_requirements"))

        cursor.execute(
            """
            INSERT INTO requirement_offers
                (requirement_id, farmer_id, offered_quantity, offered_price, message)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (requirement_id, session["user_id"], offered_quantity, offered_price, message or None),
        )
        connection.commit()
        flash("Your offer has been sent to the buyer!", "success")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("buyer_requirements"))

@app.route("/respond-requirement-offer/<int:offer_id>", methods=["POST"])
def respond_requirement_offer(offer_id):
    if "user_id" not in session or session.get("role") != "buyer":
        return redirect(url_for("login"))

    action = request.form.get("action")
    if action not in ("Accepted", "Rejected"):
        flash("Invalid action.", "danger")
        return redirect(url_for("my_requirements"))

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                ro.offer_id,
                ro.offered_quantity,
                ro.status AS offer_status,
                br.requirement_id,
                br.quantity AS remaining_quantity,
                br.unit,
                br.status AS req_status
            FROM requirement_offers ro
            JOIN buyer_requirements br ON ro.requirement_id = br.requirement_id
            WHERE ro.offer_id = %s AND br.buyer_id = %s
            FOR UPDATE
            """,
            (offer_id, session["user_id"]),
        )
        offer = cursor.fetchone()

        if offer is None:
            connection.rollback()
            flash("Offer not found.", "warning")
            return redirect(url_for("my_requirements"))

        if offer["offer_status"] != "Pending":
            connection.rollback()
            flash("This offer has already been responded to.", "info")
            return redirect(url_for("my_requirements"))

        if action == "Accepted":
            if offer["req_status"] != "Open":
                connection.rollback()
                flash("This requirement is already closed.", "warning")
                return redirect(url_for("my_requirements"))

            offered = Decimal(str(offer["offered_quantity"]))
            needed = Decimal(str(offer["remaining_quantity"]))

            if offered > needed:
                connection.rollback()
                flash(
                    f"Cannot accept: offered quantity ({offered} {offer['unit']}) exceeds your remaining need ({needed} {offer['unit']}).",
                    "danger",
                )
                return redirect(url_for("my_requirements"))

            new_remaining = needed - offered
            new_req_status = "Closed" if new_remaining == 0 else "Open"

            cursor.execute(
                """
                UPDATE buyer_requirements
                SET quantity = %s, status = %s
                WHERE requirement_id = %s
                """,
                (new_remaining, new_req_status, offer["requirement_id"]),
            )

        cursor.execute(
            "UPDATE requirement_offers SET status = %s WHERE offer_id = %s",
            (action, offer_id),
        )
        connection.commit()

        flash(
            f"Farmer offer marked as {action}.",
            "success" if action == "Accepted" else "info",
        )

    except Exception as error:
        connection.rollback()
        print(f"Requirement offer response error: {error}")
        flash("Could not update offer status.", "danger")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("my_requirements"))

# =========================================================
# MARKET INTELLIGENCE (GUJARAT MANDI, MSP, COMPARISON)
# =========================================================

@app.route("/mandi-prices")
def mandi_prices():
    crop_id = request.args.get("crop_id", type=int)
    district = request.args.get("district", "").strip()

    connection = get_db_connection()
    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT DISTINCT c.crop_id, c.crop_name
            FROM crops c
            JOIN mandi_prices mp ON c.crop_id = mp.crop_id
            JOIN mandis m ON mp.mandi_id = m.mandi_id
            WHERE m.state = 'Gujarat'
            ORDER BY c.crop_name
        """)
        crops = cursor.fetchall()

        cursor.execute("""
            SELECT DISTINCT district
            FROM mandis
            WHERE state = 'Gujarat'
            ORDER BY district
        """)
        districts = cursor.fetchall()

        query = """
            SELECT c.crop_name, m.mandi_name, m.district,
                   mp.variety, mp.min_price, mp.max_price,
                   mp.modal_price, mp.price_date
            FROM mandi_prices mp
            JOIN crops c ON mp.crop_id = c.crop_id
            JOIN mandis m ON mp.mandi_id = m.mandi_id
            WHERE m.state = 'Gujarat'
        """
        params = []

        if crop_id is not None:
            query += " AND c.crop_id = %s"
            params.append(crop_id)

        if district:
            query += " AND m.district = %s"
            params.append(district)

        query += " ORDER BY mp.price_date DESC, c.crop_name ASC"

        cursor.execute(query, tuple(params))
        prices = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "mandi_prices.html",
        prices=prices,
        crops=crops,
        districts=districts,
        selected_crop=crop_id,
        selected_district=district
    )


@app.route("/msp-prices")
def msp_prices():
    connection = get_db_connection()
    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT c.crop_name, mr.season, mr.marketing_year, mr.msp_price
            FROM msp_rates AS mr
            JOIN crops AS c ON mr.crop_id = c.crop_id
            ORDER BY c.crop_name ASC
        """)
        msp_records = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template("msp_prices.html", msp_records=msp_records)


@app.route("/price-comparison")
def price_comparison():
    connection = get_db_connection()
    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT DISTINCT marketing_year
            FROM msp_rates
            ORDER BY marketing_year DESC
        """)
        years = [row["marketing_year"] for row in cursor.fetchall()]

        selected_year = request.args.get("year") or (years[0] if years else "")

        cursor.execute("""
            SELECT
                c.crop_name,
                mp.variety,
                m.mandi_name,
                m.district,
                mp.modal_price AS mandi_price,
                mr.msp_price AS government_msp,
                mp.modal_price - mr.msp_price AS price_difference,
                mp.price_date
            FROM mandi_prices mp
            JOIN crops c ON mp.crop_id = c.crop_id
            JOIN mandis m ON mp.mandi_id = m.mandi_id
            LEFT JOIN msp_rates mr
                ON mp.crop_id = mr.crop_id
                AND mr.marketing_year = %s
                AND mr.msp_category = mp.msp_category
            WHERE m.state = 'Gujarat'
            ORDER BY c.crop_name, mp.price_date DESC
        """, (selected_year,))
        comparison_records = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "price_comparison.html",
        comparison_records=comparison_records,
        years=years,
        selected_year=selected_year
    )


if __name__ == "__main__":
    app.run(debug=True)