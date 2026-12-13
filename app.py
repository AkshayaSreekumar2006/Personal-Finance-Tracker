
from flask import Flask, request, jsonify,send_file,render_template
from flask_sqlalchemy import SQLAlchemy
from datetime import date
from sqlalchemy import extract
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import io

app = Flask(__name__)

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///finance.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

#table 
class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    amount = db.Column(db.Float, nullable=False)
    type = db.Column(db.String(20), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    description = db.Column(db.String(200))
    date = db.Column(db.Date, default=date.today)

#post 
@app.route('/transactions', methods=['POST'])
def add_transaction():
    data = request.get_json()

    if not data:
        return jsonify({"error": "Please enter the body"}), 400

    if not all(key in data for key in ['amount', 'type', 'category']):
        return jsonify({"error": "Required fields are missing"}), 400

    try:
        amount = float(data['amount'])

        if amount <= 0:
            return jsonify({"error": "Amount must be greater than zero"}), 400

        transaction_type = data['type'].lower()

        if transaction_type not in ['income', 'expense']:
            return jsonify({"error": "Invalid transaction type"}), 400

        transaction = Transaction(
            amount=amount,
            type=transaction_type,
            category=data['category'],
            description=data.get('description'),
            date=date.fromisoformat(data['date']) if data.get('date') else date.today()
        )

        db.session.add(transaction)
        db.session.commit()

        return jsonify({
            "message": "Transaction added successfully",
            "transaction_id": transaction.id
        }), 201

    except (ValueError, TypeError):
        db.session.rollback()
        return jsonify({"error": "Invalid transaction data"}), 400

#get everything
@app.route('/transactions',methods=['GET'])
def get_transactions():
    transactions=Transaction.query.all()
    result=[]
    for transaction in transactions:
        result.append({
            "id":transaction.id,
            "amount":transaction.amount,
            "type":transaction.type,
            "category":transaction.category,
            "description":transaction.description,
            "date":transaction.date.isoformat()
        })
    return jsonify(result),200

#get one
@app.route('/transactions/<int:id>', methods=['GET'])
def get_transaction(id):

    transaction = db.session.get(Transaction, id)

    if not transaction:
        return jsonify({"error": "Transaction not found"}), 404

    result = {
        "id": transaction.id,
        "amount": transaction.amount,
        "type": transaction.type,
        "category": transaction.category,
        "description": transaction.description,
        "date": transaction.date.isoformat()
    }

    return jsonify(result), 200

#update
@app.route('/transactions/<int:id>', methods=['PUT'])
def update_transaction(id):

    transaction = db.session.get(Transaction, id)

    if not transaction:
        return jsonify({"error": "Transaction not found"}), 404

    data = request.get_json()

    if not data:
        return jsonify({"error": "Please provide the data"}), 400

    try:
        if 'amount' in data:
            amount = float(data['amount'])

            if amount <= 0:
                return jsonify({"error": "Amount must be greater than zero"}), 400

            transaction.amount = amount

        if 'type' in data:
            transaction_type = data['type'].lower()

            if transaction_type not in ['income', 'expense']:
                return jsonify({"error": "Invalid transaction type"}), 400

            transaction.type = transaction_type

        if 'category' in data:
            transaction.category = data['category']

        if 'description' in data:
            transaction.description = data['description']

        if 'date' in data:
            transaction.date = date.fromisoformat(data['date'])

        db.session.commit()

        return jsonify({
            "message": "Transaction updated successfully",
            "transaction_id": transaction.id
        }), 200

    except (ValueError, TypeError):
        db.session.rollback()
        return jsonify({"error": "Invalid transaction data"}), 400

#delete
@app.route('/transactions/<int:id>', methods=['DELETE'])
def delete_transaction(id):

    transaction = db.session.get(Transaction, id)

    if not transaction:
        return jsonify({"error": "Transaction not found"}), 404

    db.session.delete(transaction)
    db.session.commit()

    return jsonify({
        "message": "Transaction deleted successfully",
        "transaction_id": id
    }), 200

#calculate income
@app.route('/analytics/income',methods=['GET'])
def total_income():
    income=db.session.query(
        db.func.sum(Transaction.amount)
    ).filter(Transaction.type=='income').scalar()
    return jsonify({
        "total_income": income or 0
    }), 200

#calculate expense
@app.route('/analytics/expense',methods=['GET'])
def total_expense():
    expenses=db.session.query(
        db.func.sum(Transaction.amount)
    ).filter(Transaction.type=='expense').scalar()
    return jsonify({"tota;_expense":expenses or 0}),200

#get the balance
@app.route('/analytics/balance',methods=['GET'])
def remaining_balance():
    income=db.session.query(
        db.func.sum(Transaction.amount)
    ).filter(Transaction.type=='income').scalar() or 0
    expenses=db.session.query(
            db.func.sum(Transaction.amount)
        ).filter(Transaction.type=='expense').scalar() or 0
    balance=income-expenses
    return jsonify({"total_income":income,"total_expenses":expenses,"remaining_balance":balance}),200

#monthly analytics 
@app.route('/analytics/monthly/<int:year>/<int:month>',methods=['GET'])
def monthly_analytics(year,month):
    if month<1 or month>12:
        return jsonify({"error":"Invalid month"}),400
    income=db.session.query(db.func.sum(Transaction.amount)).filter(Transaction.type=='income',extract('year',Transaction.date)==year,extract('month',Transaction.date)==month).scalar()or 0
    expenses=db.session.query(db.func.sum(Transaction.amount)).filter(Transaction.type=='expense',extract('year',Transaction.date)==year,extract('month',Transaction.date)==month).scalar()or 0
    savings = income - expenses
    return jsonify({
        "year": year,
        "month": month,
        "total_income": income,
        "total_expenses": expenses,
        "savings": savings
    }), 200

#category wise analytics

@app.route('/analytics/categories', methods=['GET'])
def category_analytics():

    results = db.session.query(
        Transaction.category,
        db.func.sum(Transaction.amount)
    ).filter(
        Transaction.type == 'expense'
    ).group_by(
        Transaction.category
    ).all()

    data = []

    for category, total in results:
        data.append({
            "category": category,
            "total_expense": total
        })

    return jsonify(data), 200

#pandas
@app.route('/analytics/pandas', methods=['GET'])
def pandas_analytics():

    transactions = Transaction.query.all()

    data = []

    for transaction in transactions:
        data.append({
            "amount": transaction.amount,
            "type": transaction.type,
            "category": transaction.category,
            "date": transaction.date
        })

    df = pd.DataFrame(data)

    total_income = df[df['type'] == 'income']['amount'].sum()
    total_expenses = df[df['type'] == 'expense']['amount'].sum()

    return jsonify({
        "total_income": float(total_income),
        "total_expenses": float(total_expenses),
        "balance": float(total_income - total_expenses)
    }), 200

#monthly expense panda
@app.route('/analytics/pandas/monthly', methods=['GET'])
def pandas_monthly():

    transactions = Transaction.query.all()

    data = []

    for transaction in transactions:
        data.append({
            "amount": transaction.amount,
            "type": transaction.type,
            "category": transaction.category,
            "date": transaction.date
        })

    df = pd.DataFrame(data)

    if df.empty:
        return jsonify({"message": "No transactions found"}), 200

    df['date'] = pd.to_datetime(df['date'])

    df['month'] = df['date'].dt.strftime('%Y-%m')

    monthly_expenses = df[df['type'] == 'expense'].groupby('month')['amount'].sum()

    result = monthly_expenses.to_dict()

    return jsonify(result), 200

#income vs expense chart
@app.route('/analytics/chart/income-expenses', methods=['GET'])
def income_expense_chart():

    income = db.session.query(
        db.func.sum(Transaction.amount)
    ).filter(
        Transaction.type == 'income'
    ).scalar() or 0

    expenses = db.session.query(
        db.func.sum(Transaction.amount)
    ).filter(
        Transaction.type == 'expense'
    ).scalar() or 0

    categories = ['Income', 'Expenses']
    amounts = [float(income), float(expenses)]

    fig, ax = plt.subplots(figsize=(7, 5))

    ax.bar(categories, amounts)

    ax.set_title('Income vs Expenses')
    ax.set_xlabel('Transaction Type')
    ax.set_ylabel('Amount (₹)')

    buffer = io.BytesIO()
    fig.savefig(buffer, format='png', bbox_inches='tight')
    plt.close(fig)

    buffer.seek(0)

    return send_file(buffer, mimetype='image/png')
    
#category wise pie chart
@app.route('/analytics/chart/categories', methods=['GET'])
def category_expense_chart():

    results = db.session.query(
        Transaction.category,
        db.func.sum(Transaction.amount)
    ).filter(
        Transaction.type == 'expense'
    ).group_by(
        Transaction.category
    ).all()

    if not results:
        return jsonify({"message": "No expenses found"}), 404

    categories = []
    amounts = []

    for category, total in results:
        categories.append(category)
        amounts.append(float(total))

    fig, ax = plt.subplots(figsize=(7, 7))

    ax.pie(
        amounts,
        labels=categories,
        autopct='%1.1f%%',
        startangle=90
    )

    ax.set_title('Category-wise Expense Distribution')

    buffer = io.BytesIO()
    fig.savefig(buffer, format='png', bbox_inches='tight')
    plt.close(fig)

    buffer.seek(0)

    return send_file(buffer, mimetype='image/png')
#monthly expense
@app.route('/analytics/chart/monthly', methods=['GET'])
def monthly_expense_chart():

    transactions = Transaction.query.filter_by(
        type='expense'
    ).all()

    if not transactions:
        return jsonify({"message": "No expenses found"}), 404

    monthly_data = {}

    for transaction in transactions:
        month = transaction.date.strftime('%Y-%m')

        if month not in monthly_data:
            monthly_data[month] = 0

        monthly_data[month] += transaction.amount

    months = sorted(monthly_data.keys())
    amounts = [monthly_data[month] for month in months]

    plt.figure(figsize=(9, 5))

    plt.plot(months, amounts, marker='o')

    plt.title('Monthly Spending Trend')
    plt.xlabel('Month')
    plt.ylabel('Total Expenses')
    plt.xticks(rotation=45)

    plt.tight_layout()
    plt.savefig('monthly_expenses.png')
    plt.close()

    return send_file(
        'monthly_expenses.png',
        mimetype='image/png'
    )

#filter
@app.route('/transactions/filter', methods=['GET'])
def filter_transactions():

    transactions = Transaction.query.all()

    category = request.args.get('category')
    transaction_type = request.args.get('type')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    result = []

    for transaction in transactions:

        if category and transaction.category.lower() != category.lower():
            continue

        if transaction_type and transaction.type.lower() != transaction_type.lower():
            continue

        if start_date and transaction.date < date.fromisoformat(start_date):
            continue

        if end_date and transaction.date > date.fromisoformat(end_date):
            continue

        result.append({
            "id": transaction.id,
            "amount": transaction.amount,
            "type": transaction.type,
            "category": transaction.category,
            "description": transaction.description,
            "date": transaction.date.isoformat()
        })

    return jsonify(result), 200  
@app.route('/')
def home():
    return  render_template('index.html')


if __name__ == '__main__':
    with app.app_context():
        db.create_all()

    print(app.url_map)
    app.run(debug=True)
