import csv, io, os
from datetime import date, datetime
import requests
from google import genai

CSV_DATA = """Medicine Name,Quantity In Stock,Minimum Quantity,Expiry Date
Paracetamol 500mg,120,50,2027-03-31
Cetirizine 10mg,30,40,2027-01-15
Amoxicillin 250mg,45,30,2026-12-31
ORS Sachet,80,60,2027-06-30
Pantoprazole 40mg,25,30,2027-02-28
Ibuprofen 400mg,90,40,2027-05-20
Azithromycin 500mg,12,25,2026-12-28
Metformin 500mg,150,80,2027-08-15
Atorvastatin 10mg,35,40,2027-04-10
Omeprazole 20mg,60,30,2026-12-20
Cough Syrup 100ml,18,20,2027-01-05
Vitamin C 500mg,200,60,2027-09-30
Dolo 650mg,15,50,2027-02-10
Amlodipine 5mg,70,35,2027-07-25
Bandage Roll,40,25,2028-01-01
Betadine Ointment,22,15,2026-12-10
Digene Tablet,55,30,2027-03-05
Calcium 500mg,10,30,2027-06-12
Loperamide 2mg,28,20,2026-12-30
Antacid Gel 170ml,33,25,2027-04-22
"""

NEWLINE = chr(10)

def check_stock(csv_text, today, expiry_window_days=30):
    low = []
    expiring = []
    expired = []
    for row in csv.DictReader(io.StringIO(csv_text)):
        name = row["Medicine Name"].strip()
        qty = int(row["Quantity In Stock"])
        minimum = int(row["Minimum Quantity"])
        expiry = datetime.strptime(row["Expiry Date"].strip(), "%Y-%m-%d").date()
        if qty < minimum:
            low.append((name, qty, minimum))
        days_left = (expiry - today).days
        if days_left < 0:
            expired.append((name, expiry))
        elif days_left <= expiry_window_days:
            expiring.append((name, expiry, days_left))
    return low, expiring, expired

def build_message(low, expiring, expired):
    lines = []
    if low:
        lines.append("Low stock:")
        for n, q, m in low:
            lines.append("- " + n + ": " + str(q) + " left (minimum " + str(m) + ")")
    if expiring:
        lines.append("Expiring soon:")
        for n, e, d in expiring:
            lines.append("- " + n + ": expires " + str(e) + " (" + str(d) + " days)")
    if expired:
        lines.append("Already expired:")
        for n, e in expired:
            lines.append("- " + n + ": expired " + str(e))
    if not lines:
        return "All stock looks fine today."
    return NEWLINE.join(lines)

def write_reminder(stock_report):
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    prompt = (
        "You are a helpful assistant for a small medical store in India. "
        "Below is today's stock report. Write a short, friendly morning reminder "
        "for the shop owner. Put the most urgent items first: expired medicines, "
        "then those expiring soon, then low stock. Keep it under 120 words, "
        "plain text, no markdown." + NEWLINE + NEWLINE + stock_report
    )
    response = client.models.generate_content(model="gemini-3.6-flash", contents=prompt)
    return response.text

def send_telegram(text):
    token = os.environ["TELEGRAM_BOT_TOKEN"].strip()
    chat_id = os.environ["TELEGRAM_CHAT_ID"].strip()
    url = "https://api.telegram.org/bot" + token + "/sendMessage"
    return requests.post(url, data={"chat_id": chat_id, "text": text}).json()

def main():
    low, expiring, expired = check_stock(CSV_DATA, date.today())
    report = build_message(low, expiring, expired)
    if os.environ.get("DRY_RUN") == "1":
        print(report)
        return
    reminder = write_reminder(report)
    result = send_telegram(reminder)
    print("Sent:", result.get("ok"))

if _name_ == "_main_":
    main()
