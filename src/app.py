from flask import Flask
from database import init_database

app = Flask(__name__)
init_database()

@app.route("/")
def home():
    return "Особистий щоденник працює!"

if __name__ == "__main__":
    app.run(debug=True)