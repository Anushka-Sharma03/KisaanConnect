from flask import Flask, render_template, request, session, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash
from mysql.connector import IntegrityError
from database.db import get_db_connection
from routes.listings import save_listing
from decimal import Decimal, InvalidOperation

app = Flask(__name__)
app.secret_key = "kisaanconnect-dev-secret-change-before-deployment"

@app.route("/")
def home():
    return render_template(
        "index.html",
        name=session.get("name"),
        role=session.get("role")
    )



@app.route("/login", methods=["GET", "POST"])
def login():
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

            if user is None or not check_password_hash(
                user["password_hash"], password
            ):
                return render_template(
                    "login.html",
                    message="Invalid email/phone or password."
                )

            # Save logged-in user details in session
            session["user_id"] = user["user_id"]
            session["name"] = user["name"]
            session["role"] = user["role"]

            return redirect(url_for("home"))

        finally:
            cursor.close()
            connection.close()

    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        role = request.form.get("role", "")

        # Check required fields
        if not all([name, email, phone, password, confirm_password, role]):
            return render_template(
                "register.html",
                message="Please fill in all required fields."
            )

        # Validate phone number
        if not phone.isdigit() or len(phone) != 10:
            return render_template(
                "register.html",
                message="Please enter a valid 10-digit phone number."
            )

        # Check password confirmation
        if password != confirm_password:
            return render_template(
                "register.html",
                message="Passwords do not match."
            )

        # Check user role
        if role not in {"farmer", "buyer"}:
            return render_template(
                "register.html",
                message="Please select Farmer or Buyer."
            )

        # Hash password before storing it
        password_hash = generate_password_hash(password)

        connection = get_db_connection()

        if connection is None:
            return "Could not connect to the database.", 500

        cursor = connection.cursor()

        try:
            cursor.execute(
                """
                INSERT INTO users
                    (name, email, phone, password_hash, role)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (name, email, phone, password_hash, role),
            )

            connection.commit()

            return render_template(
                "register.html",
                message="Account created successfully! You can now log in."
            )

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


@app.route("/add-listing", methods=["GET", "POST"])
def add_listing():

    # Check login
    if "user_id" not in session:
        return redirect(url_for("login"))

    # Only farmers can add listings
    if session.get("role") != "farmer":
        return "Access denied! Only farmers can add listings.", 403

    connection = get_db_connection()

    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT crop_id, crop_name FROM crops ORDER BY crop_name"
        )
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

        if not all([crop_id, quantity, unit, price, location]):
            message = "Please fill in all required fields."

        else:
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
                    description=description
                )

                message = (
                    f"Listing created successfully! Listing ID: {listing_id}"
                )

            except ValueError as error:
                message = str(error)

            except Exception as error:
                print(f"Listing creation error: {error}")
                message = "Could not create listing. Please try again."

    return render_template(
        "add_listing.html",
        crops=crops,
        message=message
    )


@app.route("/my-listings")
def my_listings():

    # Check whether the user is logged in
    if "user_id" not in session:
        return redirect(url_for("login"))

    # Only farmers can view their listings
    if session.get("role") != "farmer":
        return "Access denied! Only farmers can view their listings.", 403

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
                pl.status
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

    return render_template(
        "my_listings.html",
        listings=listings
    )


@app.route("/cancel-listing/<int:listing_id>", methods=["POST"])
def cancel_listing(listing_id):

    # Check whether the user is logged in
    if "user_id" not in session:
        return redirect(url_for("login"))

    # Only farmers can cancel listings
    if session.get("role") != "farmer":
        return "Access denied!", 403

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
            return "Listing not found or cannot be cancelled.", 404

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("my_listings"))



@app.route("/edit-listing/<int:listing_id>", methods=["GET", "POST"])
def edit_listing(listing_id):

    # Check login
    if "user_id" not in session:
        return redirect(url_for("login"))

    # Only farmers can edit listings
    if session.get("role") != "farmer":
        return "Access denied!", 403

    connection = get_db_connection()

    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        # Fetch the farmer's available listing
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
            return "Listing not found or cannot be edited.", 404

        # Fetch crop options
        cursor.execute(
            "SELECT crop_id, crop_name FROM crops ORDER BY crop_name"
        )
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

            # Validate required fields
            if not all([crop_id, quantity, unit, price, location]):
                return "Please fill in all required fields.", 400

            # Validate quantity and price
            try:
                quantity = float(quantity)
                price = float(price)
            except ValueError:
                return "Quantity and price must be valid numbers.", 400

            if quantity <= 0 or price <= 0:
                return "Quantity and price must be greater than zero.", 400

            # Validate unit
            if unit not in {"Kg", "Quintal", "Ton"}:
                return "Invalid unit.", 400

            # Validate crop
            if not crop_id.isdigit() or not any(
                str(crop["crop_id"]) == crop_id for crop in crops
            ):
                return "Please select a valid crop.", 400

            # Validate optional fields
            if len(variety) > 100:
                return "Variety must be 100 characters or fewer.", 400

            if len(location) > 150:
                return "Location must be 150 characters or fewer.", 400

            if quality_grade not in {None, "A", "B", "C"}:
                return "Invalid quality grade.", 400

            # Update the listing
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
                    description = %s
                WHERE listing_id = %s
                  AND farmer_id = %s
                  AND status = 'Available'
                """,
                (
                    int(crop_id),
                    variety or None,
                    quantity,
                    unit,
                    price,
                    harvest_date,
                    quality_grade,
                    location,
                    description,
                    listing_id,
                    session["user_id"]
                )
            )

            connection.commit()

            return redirect(url_for("my_listings"))

        return render_template(
            "edit_listing.html",
            listing=listing,
            crops=crops
        )

    finally:
        cursor.close()
        connection.close()


@app.route("/available-listings")
def available_listings():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "buyer":
        return "Access denied! Only buyers can view available listings.", 403

    # Get search and sorting values
    search_crop = request.args.get("crop", "").strip()
    search_location = request.args.get("location", "").strip()
    sort_order = request.args.get("sort", "low")

    # Validate sorting option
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
        u.name AS farmer_name
    FROM produce_listings AS pl
    JOIN crops AS c
        ON pl.crop_id = c.crop_id
    JOIN users AS u
        ON pl.farmer_id = u.user_id
    WHERE pl.status = 'Available'
"""

        values = []

        # Filter by crop name
        if search_crop:
            query += " AND c.crop_name LIKE %s"
            values.append(f"%{search_crop}%")

        # Filter by location
        if search_location:
            query += " AND pl.location LIKE %s"
            values.append(f"%{search_location}%")

        # Sort by expected price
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
        sort_order=sort_order
    )


@app.route("/send-enquiry/<int:listing_id>", methods=["GET", "POST"])
def send_enquiry(listing_id):

    # Only logged-in buyers can send enquiries
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "buyer":
        return "Access denied! Only buyers can send enquiries.", 403

    connection = get_db_connection()

    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        # Get the selected crop listing
        cursor.execute(
            """
            SELECT
                pl.listing_id,
                pl.quantity,
                pl.unit,
                pl.expected_price,
                c.crop_name,
                u.name AS farmer_name
            FROM produce_listings AS pl
            JOIN crops AS c
                ON pl.crop_id = c.crop_id
            JOIN users AS u
                ON pl.farmer_id = u.user_id
            WHERE pl.listing_id = %s
              AND pl.status = 'Available'
            """,
            (listing_id,)
        )

        listing = cursor.fetchone()

        if listing is None:
            return "Crop listing not found or unavailable.", 404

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
                    (
                        listing_id,
                        buyer_id,
                        offered_quantity,
                        offered_price,
                        message
                    )
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    listing_id,
                    session["user_id"],
                    offered_quantity,
                    offered_price,
                    message or None
                )
            )

            connection.commit()

            return render_template(
                "send_enquiry.html",
                listing=listing,
                message="Enquiry submitted successfully!"
            )

        return render_template(
            "send_enquiry.html",
            listing=listing,
            message=""
        )

    except Exception as error:
        connection.rollback()
        print(f"Enquiry error: {error}")
        return "Could not submit enquiry. Please try again.", 500

    finally:
        cursor.close()
        connection.close()


@app.route("/received-enquiries")
def received_enquiries():

    # Only logged-in farmers can view enquiries
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "farmer":
        return "Access denied! Only farmers can view received enquiries.", 403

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
                be.offered_quantity,
                pl.unit,
                be.offered_price,
                be.message,
                be.status,
                be.created_at
            FROM buyer_enquiries AS be
            JOIN produce_listings AS pl
                ON be.listing_id = pl.listing_id
            JOIN crops AS c
                ON pl.crop_id = c.crop_id
            JOIN users AS buyer
                ON be.buyer_id = buyer.user_id
            WHERE pl.farmer_id = %s
            ORDER BY be.created_at DESC
            """,
            (session["user_id"],)
        )

        enquiries = cursor.fetchall()

        return render_template(
            "received_enquiries.html",
            enquiries=enquiries
        )

    finally:
        cursor.close()
        connection.close()


@app.route("/respond-enquiry/<int:enquiry_id>", methods=["POST"])
def respond_enquiry(enquiry_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "farmer":
        return "Access denied! Only farmers can respond to enquiries.", 403

    action = request.form.get("action")

    if action not in ("Accepted", "Rejected"):
        return "Invalid action.", 400

    connection = get_db_connection()

    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        # Get and lock the enquiry and its produce listing
        cursor.execute("""
            SELECT
                be.enquiry_id,
                be.offered_quantity,
                be.status AS enquiry_status,
                pl.listing_id,
                pl.quantity AS available_quantity,
                pl.unit,
                pl.status AS listing_status
            FROM buyer_enquiries AS be
            JOIN produce_listings AS pl
                ON be.listing_id = pl.listing_id
            WHERE be.enquiry_id = %s
              AND pl.farmer_id = %s
            FOR UPDATE
        """, (enquiry_id, session["user_id"]))

        enquiry = cursor.fetchone()

        if enquiry is None:
            connection.rollback()
            return "Enquiry not found.", 404

        if enquiry["enquiry_status"] != "Pending":
            connection.rollback()
            return "This enquiry has already been responded to.", 400

        if action == "Accepted":
            requested = Decimal(str(enquiry["offered_quantity"]))
            available = Decimal(str(enquiry["available_quantity"]))

            if requested <= 0 or requested > available:
                connection.rollback()
                return "Insufficient available quantity.", 400

            remaining = available - requested

            new_listing_status = (
                "Unavailable" if remaining == 0 else "Available"
            )

            cursor.execute("""
                UPDATE produce_listings
                SET quantity = %s,
                    status = %s
                WHERE listing_id = %s
            """, (
                remaining,
                new_listing_status,
                enquiry["listing_id"]
            ))

        # Update enquiry status
        cursor.execute("""
            UPDATE buyer_enquiries
            SET status = %s
            WHERE enquiry_id = %s
        """, (action, enquiry_id))

        connection.commit()

        return redirect(url_for("received_enquiries"))

    except Exception as error:
        connection.rollback()
        print(f"Enquiry response error: {error}")
        return "Could not update enquiry status.", 500

    finally:
        cursor.close()
        connection.close()

@app.route("/my-enquiries")
def my_enquiries():

    # Only logged-in buyers can view their enquiries
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "buyer":
        return "Access denied! Only buyers can view their enquiries.", 403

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
                be.offered_quantity,
                pl.unit,
                be.offered_price,
                be.message,
                be.status,
                be.created_at
            FROM buyer_enquiries AS be
            JOIN produce_listings AS pl
                ON be.listing_id = pl.listing_id
            JOIN crops AS c
                ON pl.crop_id = c.crop_id
            JOIN users AS farmer
                ON pl.farmer_id = farmer.user_id
            WHERE be.buyer_id = %s
            ORDER BY be.created_at DESC
            """,
            (session["user_id"],)
        )

        enquiries = cursor.fetchall()

        return render_template(
            "my_enquiries.html",
            enquiries=enquiries
        )

    finally:
        cursor.close()
        connection.close()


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
            SELECT
                c.crop_name,
                mr.season,
                mr.marketing_year,
                mr.msp_price
            FROM msp_rates AS mr
            JOIN crops AS c
                ON mr.crop_id = c.crop_id
            ORDER BY c.crop_name ASC
        """)

        msp_records = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "msp_prices.html",
        msp_records=msp_records
    )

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

        selected_year = request.args.get("year") or (
            years[0] if years else ""
        )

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

@app.route("/farmer-dashboard")
def farmer_dashboard():
    return render_template("farmer-dashboard.html")


@app.route("/buyer-dashboard")
def buyer_dashboard():
    return render_template("buyer-dashboard.html")
@app.route("/post-requirement", methods=["GET", "POST"])
def post_requirement():
    connection = get_db_connection()

    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT crop_id, crop_name
            FROM crops
            ORDER BY crop_name
        """)
        crops = cursor.fetchall()

        if request.method == "POST":
            buyer_id = session.get("user_id")

            if buyer_id is None:
                return redirect(url_for("login"))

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

            cursor.execute("""
                INSERT INTO buyer_requirements (
                    buyer_id, crop_id, quantity, unit,
                    expected_price, location,
                    required_date, description
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                buyer_id, crop_id, quantity, unit,
                price, location, required_date, description
            ))

            connection.commit()
            return redirect(url_for("buyer_dashboard"))

        return render_template(
            "post_requirement.html",
            crops=crops
        )

    finally:
        cursor.close()
        connection.close()

@app.route("/buyer-requirements")
def buyer_requirements():
    connection = get_db_connection()

    if connection is None:
        return "Database connection failed.", 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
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
        """)

        requirements = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "buyer_requirements.html",
        requirements=requirements
    )

if __name__ == "__main__":
    app.run(debug=True)