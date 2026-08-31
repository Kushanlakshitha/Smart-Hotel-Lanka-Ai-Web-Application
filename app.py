# ======================================================
# IMPORTS
# ======================================================
# ======================================================
# IMPORTS
# ======================================================
from flask import Flask, render_template, request, redirect, url_for, jsonify
from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    login_required,
    logout_user,
    current_user
)
from werkzeug.security import generate_password_hash, check_password_hash

import mysql.connector
import joblib
import re

intent_model = joblib.load("intent_model.pkl")

# ======================================================
# APP INITIALIZATION
# ======================================================
app = Flask(__name__)
app.secret_key = "supersecretkey"


# ======================================================
# DATABASE CONNECTION
# ======================================================
db = mysql.connector.connect(
    host="localhost",
    user="root",
    password="Kushan@2003",
    database="smarthotel"
)

cursor = db.cursor(dictionary=True)


# ======================================================
# FLASK LOGIN SETUP
# ======================================================
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"


# ======================================================
# USER CLASS
# ======================================================
class User(UserMixin):
    def __init__(self, id, username):
        self.id = str(id)
        self.username = username


@login_manager.user_loader
def load_user(user_id):
    cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
    user = cursor.fetchone()
    if user:
        return User(user["id"], user["username"])
    return None


# ======================================================
# HOME ROUTE
# ======================================================
@app.route("/")
def home():
    return render_template("index.html")


# ======================================================
# REGISTER ROUTE (SECURE)
# ======================================================
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        hashed_password = generate_password_hash(password)

        try:
            cursor.execute(
                "INSERT INTO users (username, password) VALUES (%s, %s)",
                (username, hashed_password)
            )
            db.commit()
            return redirect(url_for("login"))

        except mysql.connector.Error:
            return "Username already exists"

    return render_template("register.html")


# ======================================================
# LOGIN ROUTE (SECURE)
# ======================================================
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        cursor.execute(
            "SELECT * FROM users WHERE username = %s",
            (username,)
        )
        user = cursor.fetchone()

        if user and check_password_hash(user["password"], password):
            login_user(User(user["id"], user["username"]))
            return redirect(url_for("home"))

        return "Invalid username or password"

    return render_template("login.html")


# ======================================================
# LOGOUT ROUTE
# ======================================================
@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("home"))


# ======================================================
# BOOKING ROUTE
# ======================================================
# ======================================================
# HOTEL BOOKING
# ======================================================

@app.route("/book", methods=["GET", "POST"])
@login_required
def book():

    # --------------------------------------------------
    # GET HOTEL ID FROM URL
    # --------------------------------------------------

    selected_hotel_id = request.args.get("hotel_id")

    # --------------------------------------------------
    # POST - CREATE BOOKING
    # --------------------------------------------------

    if request.method == "POST":

        hotel_id = request.form["hotel_id"]
        checkin_date = request.form["checkin_date"]
        checkout_date = request.form["checkout_date"]

        cursor.execute(
            """
            INSERT INTO bookings
            (user_id, hotel_id, checkin_date, checkout_date)
            VALUES (%s, %s, %s, %s)
            """,
            (
                current_user.id,
                hotel_id,
                checkin_date,
                checkout_date
            )
        )

        db.commit()

        return redirect(url_for("my_bookings"))

    # --------------------------------------------------
    # GET - LOAD HOTELS
    # --------------------------------------------------

    cursor.execute(
        "SELECT id, name, location, price, rating FROM hotels"
    )

    hotels = cursor.fetchall()

    # --------------------------------------------------
    # GET SELECTED HOTEL
    # --------------------------------------------------

    selected_hotel = None

    if selected_hotel_id:

        cursor.execute(
            "SELECT * FROM hotels WHERE id = %s",
            (selected_hotel_id,)
        )

        selected_hotel = cursor.fetchone()

    # --------------------------------------------------
    # DISPLAY BOOKING PAGE
    # --------------------------------------------------

    return render_template(
        "book.html",
        hotels=hotels,
        selected_hotel=selected_hotel
    )

@app.route("/cancel-booking/<int:booking_id>", methods=["GET", "POST"])
@login_required
def cancel_booking(booking_id):

    if request.method == "POST":
        cursor.execute(
            "DELETE FROM bookings WHERE id = %s AND user_id = %s",
            (booking_id, current_user.id)
        )
        db.commit()

        return redirect("/my_bookings")

    # If GET request → show confirmation page
    cursor.execute("""
        SELECT hotels.name, bookings.checkin_date, bookings.checkout_date
        FROM bookings
        JOIN hotels ON bookings.hotel_id = hotels.id
        WHERE bookings.id = %s AND bookings.user_id = %s
    """, (booking_id, current_user.id))

    booking = cursor.fetchone()

    if not booking:
        return "Booking not found or unauthorized."

    return render_template("cancel_booking.html", booking=booking, booking_id=booking_id)

# ======================================================
# HOTELS ROUTE
# ======================================================

# ======================================================
# HOTEL LIST / HOTEL DETAILS
# ======================================================

# ======================================================
# HOTEL LIST / HOTEL SEARCH
# ======================================================

@app.route("/hotels")
def hotel_list():

    location = request.args.get("location", "").strip()
    max_price = request.args.get("max_price", "").strip()

    query = "SELECT * FROM hotels WHERE 1=1"
    values = []

    # Filter by location
    if location:
        query += " AND location LIKE %s"
        values.append("%" + location + "%")

    # Filter by maximum price
    if max_price:
        try:
            max_price_value = float(max_price)

            query += " AND price <= %s"
            values.append(max_price_value)

        except ValueError:
            pass

    query += " ORDER BY rating DESC"

    cursor.execute(query, tuple(values))

    hotels = cursor.fetchall()

    return render_template(
        "hotel_list.html",
        hotels=hotels
    )


# ======================================================
# HOTEL DETAILS
# ======================================================

@app.route("/hotel/<int:hotel_id>")
def hotel_details(hotel_id):

    cursor.execute(
        "SELECT * FROM hotels WHERE id = %s",
        (hotel_id,)
    )

    hotel = cursor.fetchone()

    if not hotel:
        return "Hotel not found.", 404

    return render_template(
        "hotels.html",
        hotel=hotel
    )


# ======================================================
# MY BOOKINGS
# ======================================================

@app.route("/my_bookings")
@login_required
def my_bookings():

    cursor.execute("""
        SELECT
            bookings.id AS booking_id,
            hotels.name AS hotel_name,
            hotels.location AS hotel_location,
            bookings.checkin_date,
            bookings.checkout_date
        FROM bookings
        INNER JOIN hotels
            ON bookings.hotel_id = hotels.id
        WHERE bookings.user_id = %s
        ORDER BY bookings.checkin_date DESC
    """, (current_user.id,))

    bookings = cursor.fetchall()

    return render_template(
        "my_bookings.html",
        bookings=bookings
    )
    # ======================================================
# RUN SERVER
# ======================================================
# ======================================================
# AI CHATBOT
# ======================================================

# ======================================================
# AI CHATBOT
# ======================================================

@app.route("/chat", methods=["POST"])
@login_required
def chat():

    try:

        # ==================================================
        # 1. GET USER MESSAGE
        # ==================================================

        data = request.get_json(silent=True)

        if not data:
            return jsonify({
                "response": "Please send a message."
            })

        user_message = data.get("message", "")

        if not isinstance(user_message, str):
            return jsonify({
                "response": "Please enter a valid message."
            })

        user_message = user_message.strip().lower()

        if not user_message:
            return jsonify({
                "response": "Please type something."
            })


        # ==================================================
        # 2. CHECK AI MODEL
        # ==================================================

        if intent_model is None:
            return jsonify({
                "response":
                "Sorry, the AI model is currently unavailable."
            })


        # ==================================================
        # 3. PREDICT USER INTENT
        # ==================================================

        try:

            intent = intent_model.predict(
                [user_message]
            )[0]

            probabilities = intent_model.predict_proba(
                [user_message]
            )[0]

            confidence = float(
                max(probabilities)
            )

        except Exception as e:

            print("ML prediction error:", e)

            return jsonify({
                "response":
                "I could not understand your request. "
                "Please try again."
            })


        # ==================================================
        # 4. DISPLAY AI INFORMATION IN TERMINAL
        # ==================================================

        print("======================================")
        print("USER MESSAGE:", user_message)
        print("PREDICTED INTENT:", intent)
        print("CONFIDENCE:", round(confidence, 3))
        print("======================================")


        # ==================================================
        # 5. LOW CONFIDENCE
        # ==================================================

        if confidence < 0.40:

            return jsonify({
                "response":
                "I'm not completely sure what you mean.\n\n"
                "You can ask me about:\n"
                "• Hotel search\n"
                "• Hotel booking\n"
                "• View my bookings\n"
                "• Cancel a booking"
            })


        # ==================================================
        # 6. SEARCH HOTELS
        # ==================================================

        if intent == "search":

            print("SEARCH INTENT DETECTED")


            # --------------------------------------------------
            # Extract budget
            # --------------------------------------------------

            budget_match = re.search(
                r"\d+(?:\.\d+)?",
                user_message
            )

            budget = None

            if budget_match:

                try:

                    budget = float(
                        budget_match.group()
                    )

                except ValueError:

                    budget = None


            # --------------------------------------------------
            # Get locations from database
            # --------------------------------------------------

            cursor.execute("""
                SELECT DISTINCT location
                FROM hotels
                WHERE location IS NOT NULL
            """)

            location_rows = cursor.fetchall()


            locations = []

            for row in location_rows:

                location = row.get("location")

                if location:

                    locations.append(
                        str(location)
                        .strip()
                        .lower()
                    )


            # --------------------------------------------------
            # Detect location
            # --------------------------------------------------

            detected_location = None

            for location in locations:

                if location in user_message:

                    detected_location = location

                    break


            # --------------------------------------------------
            # Location not found
            # --------------------------------------------------

            if detected_location is None:

                return jsonify({
                    "response":
                    "Please mention a valid city.\n\n"
                    "For example:\n"
                    "• Find hotels in Colombo\n"
                    "• Hotels in Galle\n"
                    "• Hotels in Kandy\n"
                    "• Hotels in Ella\n"
                    "• Hotels in Negombo"
                })


            print(
                "DETECTED LOCATION:",
                detected_location
            )


            # --------------------------------------------------
            # Search hotels with budget
            # --------------------------------------------------

            if budget is not None:

                cursor.execute("""
                    SELECT
                        id,
                        name,
                        location,
                        price,
                        rating,
                        sentiment
                    FROM hotels
                    WHERE LOWER(location) = %s
                    AND price <= %s
                """, (
                    detected_location,
                    budget
                ))


            # --------------------------------------------------
            # Search hotels without budget
            # --------------------------------------------------

            else:

                cursor.execute("""
                    SELECT
                        id,
                        name,
                        location,
                        price,
                        rating,
                        sentiment
                    FROM hotels
                    WHERE LOWER(location) = %s
                """, (
                    detected_location,
                ))


            hotels_found = cursor.fetchall()


            print(
                "HOTELS FOUND:",
                len(hotels_found)
            )


            # --------------------------------------------------
            # No hotels found
            # --------------------------------------------------

            if not hotels_found:

                if budget is not None:

                    response_text = (
                        "Sorry, I couldn't find any hotels "
                        "in "
                        + detected_location.title()
                        + " under $"
                        + str(int(budget))
                        + " per night."
                    )

                else:

                    response_text = (
                        "Sorry, I couldn't find any hotels "
                        "in "
                        + detected_location.title()
                        + "."
                    )

                return jsonify({
                    "response": response_text
                })


            # ==================================================
            # AI HOTEL RANKING
            # ==================================================

            for hotel in hotels_found:

                try:

                    rating = float(
                        hotel.get("rating") or 0
                    )

                except (ValueError, TypeError):

                    rating = 0


                try:

                    sentiment = float(
                        hotel.get("sentiment") or 0
                    )

                except (ValueError, TypeError):

                    sentiment = 0


                try:

                    price = float(
                        hotel.get("price") or 0
                    )

                except (ValueError, TypeError):

                    price = 0


                # ----------------------------------------------
                # Recommendation formula
                # ----------------------------------------------

                hotel["score"] = (
                    (rating * 2)
                    +
                    (sentiment * 3)
                    -
                    (price / 100)
                )


            # --------------------------------------------------
            # Sort by AI score
            # --------------------------------------------------

            hotels_found.sort(
                key=lambda hotel:
                hotel["score"],
                reverse=True
            )


            # --------------------------------------------------
            # Select top 3
            # --------------------------------------------------

            top_hotels = hotels_found[:3]


            # ==================================================
            # CREATE RESPONSE
            # ==================================================

            response_text = (
    "🏨 Top recommended hotels in "
    + detected_location.title()
    + ":\n\n"
)


            for index, hotel in enumerate(
                top_hotels,
                start=1
            ):

                response_text += (
                    str(index)
                    + ". "
                    + str(hotel["name"])
                    + "\n"
                    + "📍 Location: "
                    + str(hotel["location"])
                    + "\n"
                    + "💰 Price: $"
                    + str(hotel["price"])
                    + " per night\n"
                    + "⭐ Rating: "
                    + str(hotel["rating"])
                    + "\n"
                    + "🤖 AI Score: "
                    + str(
                        round(
                            hotel["score"],
                            2
                        )
                    )
                    + "\n"
                    + "-----------------------------\n"
                )


            return jsonify({
                "response": response_text
            })


        # ==================================================
        # 7. BOOKING INTENT
        # ==================================================

        elif intent == "booking":

            return jsonify({
                "response":
                "🏨 To book a hotel, please open "
                "the 'Book a Hotel' page.\n\n"
                "Select your hotel, check-in date, "
                "and check-out date."
            })


        # ==================================================
        # 8. VIEW MY BOOKINGS
        # ==================================================

        elif intent == "view_booking":

            print(
                "VIEW BOOKINGS FOR USER:",
                current_user.id
            )


            cursor.execute("""
                SELECT
                    bookings.id,
                    hotels.name,
                    hotels.location,
                    bookings.checkin_date,
                    bookings.checkout_date
                FROM bookings
                INNER JOIN hotels
                    ON bookings.hotel_id = hotels.id
                WHERE bookings.user_id = %s
                ORDER BY bookings.checkin_date DESC
            """, (
                current_user.id,
            ))


            bookings = cursor.fetchall()


            # --------------------------------------------------
            # No bookings
            # --------------------------------------------------

            if not bookings:

                return jsonify({
                    "response":
                    "You don't have any hotel "
                    "bookings yet."
                })


            # --------------------------------------------------
            # Build response
            # --------------------------------------------------

            response_text = (
                "📋 Your hotel bookings:\n\n"
            )


            for booking in bookings:

                response_text += (
                    "Booking ID: "
                    + str(booking["id"])
                    + "\n"
                    + "🏨 Hotel: "
                    + str(booking["name"])
                    + "\n"
                    + "📍 Location: "
                    + str(booking["location"])
                    + "\n"
                    + "📅 Check-in: "
                    + str(booking["checkin_date"])
                    + "\n"
                    + "📅 Check-out: "
                    + str(booking["checkout_date"])
                    + "\n"
                    + "-----------------------------\n"
                )


            return jsonify({
                "response": response_text
            })


        # ==================================================
        # 9. CANCEL BOOKING
        # ==================================================

        elif intent == "cancel":

            return jsonify({
                "response":
                "To cancel a booking, please open "
                "'My Bookings' and click the "
                "'Cancel' button for the booking "
                "you want to cancel."
            })


        # ==================================================
        # 10. UNKNOWN INTENT
        # ==================================================

        else:

            return jsonify({
                "response":
                "I can help you with:\n\n"
                "🏨 Hotel search\n"
                "📅 Hotel booking\n"
                "📋 View your bookings\n"
                "❌ Cancel a booking"
            })


    # ======================================================
    # 11. ERROR HANDLING
    # ======================================================

    except Exception as e:

        print("======================================")
        print("CHATBOT ERROR:")
        print(str(e))
        print("======================================")


        return jsonify({
            "response":
            "Sorry, something went wrong while "
            "processing your request."
        }), 500


# ======================================================
# RUN SERVER
# ======================================================

if __name__ == "__main__":

    app.run(
        debug=True
    )

if __name__ == "__main__":
    app.run(debug=True)
