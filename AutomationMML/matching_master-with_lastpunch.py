
import json
from pathlib import Path
from datetime import datetime, date, timedelta
import pandas as pd


resignation_json = Path(
    r"C:\Users\user\Desktop\AutomationMML\output\resignation_20261216_132724.json"
)


import os
import json
import psycopg2
from datetime import date, datetime, timedelta
from pathlib import Path
from dotenv import load_dotenv


load_dotenv()

# Latest resignation JSON folder
resignation_folder = Path("output")

# Output folder
output_folder = Path(
    r"C:\Users\user\Desktop\AutomationMML\matched_output"
)
output_folder.mkdir(parents=True, exist_ok=True)


def match_resignation_employees():

    today = date.today()
    cutoff_date = today - timedelta(days=7)

    # Get latest resignation JSON
    json_files = list(resignation_folder.glob("resignation_*.json"))

    if not json_files:
        raise FileNotFoundError("No resignation JSON file found.")

    resignation_json = max(
        json_files,
        key=lambda file: file.stat().st_mtime
    )

    with open(resignation_json, "r", encoding="utf-8") as file:
        resignation_data = json.load(file)

    print(f"Using resignation file: {resignation_json}")

    # Database connection
    conn = psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD")
    )

    try:
        with conn.cursor() as cursor:

            query = """
                SELECT
                    employeeno,
                    employeename,
                    dateoflastattendancepunch
                FROM public.rpa_fnf_report
                WHERE employeeno IS NOT NULL
            """

            cursor.execute(query)
            db_records = cursor.fetchall()

    finally:
        conn.close()

    # Create employee lookup
    employee_lookup = {}

    for employeeno, employeename, punch_date in db_records:

        employee_code = str(employeeno).strip()

        if employee_code and employee_code not in employee_lookup:
            employee_lookup[employee_code] = {
                "employeename": employeename,
                "dateoflastattendancepunch": punch_date
            }

    eligible_records = []

    for employee in resignation_data:

        employee_code = str(
            employee.get("Employee Code", "")
        ).strip()

        db_record = employee_lookup.get(employee_code)

        if not db_record:
            continue

        try:
            punch_date = datetime.fromisoformat(
                str(db_record["dateoflastattendancepunch"])
            ).date()

        except (ValueError, TypeError):
            continue

        # More than 7 days
        if punch_date < cutoff_date:

            eligible_records.append({
                **employee,
                "Employee Name": db_record["employeename"],
                "Date of Last Attendance Punch": punch_date.strftime("%d-%m-%Y")
            })

    # Save eligible employees
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    output_file = output_folder / (
        f"eligible_resignation_{timestamp}.json"
    )

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(
            eligible_records,
            file,
            indent=4,
            ensure_ascii=False
        )

    print(f"Database records fetched: {len(db_records)}")
    print(f"Eligible employees: {len(eligible_records)}")
    print(f"Output JSON: {output_file}")


if __name__ == "__main__":
    match_resignation_employees()
