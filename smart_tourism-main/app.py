from flask import Flask, render_template, request, redirect, url_for, session
from database import get_db_connection
from werkzeug.security import generate_password_hash, check_password_hash
import mysql.connector
import requests

app = Flask(__name__)

app.secret_key = "smart_tourism_secret_2026"


# HOME PAGE
@app.route('/')
def home():
    return render_template('index.html')


# LOGIN
@app.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':

        email = request.form.get('email')
        password = request.form.get('password')

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            cursor.execute(
                "SELECT * FROM users WHERE email = %s",
                (email,)
            )

            user = cursor.fetchone()

            if user and check_password_hash(user['password'], password):

                session['user_id'] = user['id']
                session['user_name'] = user['name']

                return redirect(url_for('dashboard'))

            return "Invalid email or password."

        except Exception as e:
            return f"Login Error: {e}"

        finally:
            if cursor:
                cursor.close()

            if connection:
                connection.close()

    return render_template('login.html')


# TOURIST DASHBOARD
@app.route('/dashboard')
def dashboard():

    if 'user_id' not in session:
        return redirect(url_for('login'))

    return render_template('dashboard.html')


# LOGOUT
@app.route('/logout')
def logout():

    session.clear()

    return redirect(url_for('login'))


# REGISTRATION
@app.route('/register', methods=['GET', 'POST'])
def register():

    if request.method == 'POST':

        name = request.form.get('name')
        email = request.form.get('email')
        phone = request.form.get('phone')
        password = request.form.get('password')

        if not name or not email or not phone or not password:
            return "Please fill in all fields."

        hashed_password = generate_password_hash(password)

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor()

            sql = """
            INSERT INTO users (name, email, phone, password)
            VALUES (%s, %s, %s, %s)
            """

            values = (name, email, phone, hashed_password)

            cursor.execute(sql, values)
            connection.commit()

            return redirect(url_for('login'))

        except mysql.connector.IntegrityError:
            if connection:
                connection.rollback()

            return "This email is already registered. Please log in."

        except Exception as e:
            if connection:
                connection.rollback()

            return f"Registration Error: {e}"

        finally:
            if cursor:
                cursor.close()

            if connection:
                connection.close()

    return render_template('register.html')


# DESTINATION SEARCH
@app.route('/search')
def search():

    destination = request.args.get('destination', '').strip()

    if not destination:
        return render_template(
            'search.html',
            destination='',
            places=[]
        )

    headers = {
        "User-Agent": "SmartLocalTourismProject/1.0"
    }

    try:

        # FIND DESTINATION IN INDIA
        geo_url = "https://nominatim.openstreetmap.org/search"

        geo_params = {
            "q": destination,
            "format": "json",
            "countrycodes": "in",
            "limit": 1
        }

        geo_response = requests.get(
            geo_url,
            params=geo_params,
            headers=headers,
            timeout=20
        )

        geo_response.raise_for_status()
        locations = geo_response.json()

        if not locations:
            return render_template(
                'search.html',
                destination=destination,
                places=[]
            )

        lat = float(locations[0]["lat"])
        lon = float(locations[0]["lon"])

        # FIND TOURIST ATTRACTIONS
        overpass_url = "https://overpass-api.de/api/interpreter"

        query = f"""
        [out:json][timeout:25];
        (
          node["tourism"~"attraction|museum|viewpoint|artwork"](around:20000,{lat},{lon});
          way["tourism"~"attraction|museum|viewpoint|artwork"](around:20000,{lat},{lon});
          relation["tourism"~"attraction|museum|viewpoint|artwork"](around:20000,{lat},{lon});
          node["historic"](around:20000,{lat},{lon});
          way["historic"](around:20000,{lat},{lon});
        );
        out center tags;
        """

        response = requests.post(
            overpass_url,
            data={"data": query},
            headers=headers,
            timeout=60
        )

        response.raise_for_status()
        results = response.json()["elements"]

        places = []

        for item in results:

            tags = item.get("tags", {})
            name = tags.get("name")

            if not name:
                continue

            place_lat = item.get("lat")
            place_lon = item.get("lon")

            if "center" in item:
                place_lat = item["center"]["lat"]
                place_lon = item["center"]["lon"]

            if place_lat is None or place_lon is None:
                continue

            places.append({
                "name": name,
                "category": tags.get(
                    "tourism",
                    tags.get("historic", "Tourist Place")
                ),
                "address": tags.get("addr:full", destination),
                "map_url": (
                    f"https://www.openstreetmap.org/"
                    f"?mlat={place_lat}&mlon={place_lon}"
                )
            })

        return render_template(
            'search.html',
            destination=destination,
            places=places
        )

    except requests.RequestException as error:

        print("Destination search error:", error)

        return render_template(
            'search.html',
            destination=destination,
            places=[],
            error="Unable to load places. Please try again."
        )


# HOMESTAYS
@app.route('/homestays')
def homestays():

    destination = request.args.get('destination', '').strip()

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        if destination:

            cursor.execute(
                "SELECT * FROM homestays WHERE destination LIKE %s",
                ('%' + destination + '%',)
            )

        else:
            cursor.execute("SELECT * FROM homestays")

        homestay_list = cursor.fetchall()

        return render_template(
            'homestays.html',
            homestays=homestay_list,
            destination=destination
        )

    except Exception as e:
        return f"Homestays Error: {e}"

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()
# RESTAURANTS
@app.route('/restaurants')
def restaurants():

    destination = request.args.get('destination', '').strip()

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        if destination:
            cursor.execute(
                "SELECT * FROM restaurants WHERE destination LIKE %s",
                ('%' + destination + '%',)
            )
        else:
            cursor.execute("SELECT * FROM restaurants")

        restaurant_list = cursor.fetchall()

        return render_template(
            'restaurants.html',
            restaurants=restaurant_list,
            destination=destination
        )

    except Exception as e:
        return f"Restaurants Error: {e}"

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()            


# LOCAL GUIDES
@app.route('/local-guides')
def local_guides():

    destination = request.args.get('destination', '').strip()

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        if destination:

            cursor.execute(
                "SELECT * FROM local_guides WHERE destination LIKE %s",
                ('%' + destination + '%',)
            )

        else:
            cursor.execute("SELECT * FROM local_guides")

        guide_list = cursor.fetchall()

        return render_template(
            'local_guides.html',
            guides=guide_list,
            destination=destination
        )

    except Exception as e:
        return f"Local Guides Error: {e}"

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


# RUN APPLICATION
if __name__ == '__main__':
    app.run(debug=True)