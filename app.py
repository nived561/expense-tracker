from flask import Flask, render_template, request, redirect, session
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'secret123'


def get_db():
    return sqlite3.connect('database.db')


def init_db():
    conn = get_db()
    c = conn.cursor()

    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            amount REAL,
            category TEXT,
            date TEXT,
            user_id INTEGER
        )
    ''')

    conn.commit()
    conn.close()


init_db()


def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if 'user_id' not in session:
            return redirect('/login')
        return f(*args, **kwargs)
    return wrapper


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = generate_password_hash(request.form['password'])

        conn = get_db()
        c = conn.cursor()

        c.execute("SELECT * FROM users WHERE username=?", (username,))
        if c.fetchone():
            return "User already exists"

        c.execute(
            "INSERT INTO users (username, password) VALUES (?, ?)",
            (username, password)
        )

        conn.commit()
        conn.close()

        return redirect('/login')

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = get_db()
        c = conn.cursor()

        c.execute("SELECT * FROM users WHERE username=?", (username,))
        user = c.fetchone()

        conn.close()

        if user and check_password_hash(user[2], password):
            session['user_id'] = user[0]
            return redirect('/')
        return "Invalid credentials"

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.pop('user_id', None)
    return redirect('/login')


@app.route('/')
@login_required
def home():
    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT * FROM expenses WHERE user_id=?", (session['user_id'],))
    expenses = c.fetchall()

    c.execute("""
        SELECT category, SUM(amount)
        FROM expenses
        WHERE user_id=?
        GROUP BY category
    """, (session['user_id'],))
    data = c.fetchall()

    c.execute("""
        SELECT strftime('%Y-%m', date), SUM(amount)
        FROM expenses
        WHERE user_id=?
        GROUP BY strftime('%Y-%m', date)
        ORDER BY strftime('%Y-%m', date)
    """, (session['user_id'],))
    monthly_data = c.fetchall()

    conn.close()

    categories = [row[0] for row in data]
    amounts = [row[1] for row in data]

    months = [row[0] for row in monthly_data]
    monthly_totals = [row[1] for row in monthly_data]

    total = sum(e[2] for e in expenses) if expenses else 0

    return render_template(
        'index.html',
        expenses=expenses,
        categories=categories,
        amounts=amounts,
        months=months,
        monthly_totals=monthly_totals,
        total=total
    )


@app.route('/add', methods=['POST'])
@login_required
def add():
    title = request.form['title']
    amount = float(request.form['amount'])
    category = request.form['category']

    if amount <= 0:
        return "Invalid amount"

    date = datetime.now().strftime('%Y-%m-%d')

    conn = get_db()
    c = conn.cursor()

    c.execute("""
        INSERT INTO expenses (title, amount, category, date, user_id)
        VALUES (?, ?, ?, ?, ?)
    """, (title, amount, category, date, session['user_id']))

    conn.commit()
    conn.close()

    return redirect('/')


@app.route('/delete/<int:id>', methods=['POST'])
@login_required
def delete(id):
    conn = get_db()
    c = conn.cursor()

    c.execute(
        "DELETE FROM expenses WHERE id=? AND user_id=?",
        (id, session['user_id'])
    )

    conn.commit()
    conn.close()

    return redirect('/')


if __name__ == '__main__':
    app.run(debug=True)