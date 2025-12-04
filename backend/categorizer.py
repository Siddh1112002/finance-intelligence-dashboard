"""
Rule-based text classification to auto-categorize expenses.
This is where your "Python intelligence" lives.
"""


def auto_category(text: str) -> str:
    text = text.lower().strip()

    rules = {
        "Food": [
            "pizza", "piza", "pizaa", "burger", "restaurant",
            "meal", "food", "swiggy", "zomato", "lunch", "dinner"
        ],
        "Travel": [
            "uber", "ola", "train", "bus", "metro", "cab",
            "auto", "flight", "diesel", "petrol"
        ],
        "Shopping": [
            "tshirt", "shirt", "cloth", "clothes", "cloths",
            "pant", "jeans", "shoe", "jacket", "shopping",
            "myntra", "ajio", "amazon"
        ],
        "Bills": [
            "electricity", "internet", "recharge", "wifi",
            "bill", "dth", "mobile"
        ],
        "Entertainment": [
            "movie", "cinema", "netflix", "hotstar",
            "spotify", "game"
        ],
        "Health": [
            "doctor", "medicine", "hospital",
            "pharmacy", "tablet", "med"
        ],
        "Groceries": [
            "grocery", "market", "vegetable", "veg",
            "fruit", "milk", "rice", "atta", "dal"
        ],
    }

    for category, keywords in rules.items():
        if any(k in text for k in keywords):
            return category

    return "Other"
