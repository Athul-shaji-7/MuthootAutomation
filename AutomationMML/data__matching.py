import os
import sys
import json
import logging
import psycopg2

from datetime import date, datetime, timedelta
from pathlib import Path
from dotenv import load_dotenv


load_dotenv()

LOG_DIR = Path("./logs")


def setup_logger():
    """Log to the terminal and to a new file in the logs folder."""

    logger = logging.getLogger(__name__)

    if logger.handlers:
        return logger

    LOG_DIR.mkdir(exist_ok=True)

    log_file = LOG_DIR / f"peoplestrong_resigination_bot{datetime.now():%Y%m%d_%H%M%S}.log"

    logger.setLevel(logging.INFO)

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    for handler in (
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(log_file, encoding="utf-8")
    ):
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    logger.info("Log file: %s", log_file)

    return logger


logger = setup_logger()


def get_db_connection():

    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD")
    )


# FUNCTION 1: Extract resigned employees from master_data
def extract_resignation_employees():

    conn = get_db_connection()

    try:
        with conn.cursor() as cursor:

            query = """
                SELECT "Employee Code"
                FROM public.master_data
                WHERE LOWER(TRIM("Employment Status")) = 'resigned'
                AND LOWER(TRIM("Current Stage")) NOT IN (
                    'completed',
                    'n/a',
                    'resignation release fnf'
                )
                AND "Employee Code" IS NOT NULL
                AND TRIM("Employee Code") <> ''
            """

            cursor.execute(query)
            rows = cursor.fetchall()

        result = [
            {"Employee Code": row[0]}
            for row in rows
        ]

    finally:
        conn.close()

   

    logger.info("--- Resignation Extraction ---")
    logger.info("Matching resignation employees: %s", len(result))


    # Return records directly to function 2
    return result


# FUNCTION 2: Match employees with last attendance punch
def match_resignation_employees(resignation_data):

    today = date.today()
    cutoff_date = today - timedelta(days=7)

    conn = get_db_connection()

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

    # Compare resignation employees with database records
    for employee in resignation_data:

        employee_code = str(
            employee.get("Employee Code", "")
        ).strip()

        db_record = employee_lookup.get(employee_code)

        if not db_record:
            continue

        try:
            raw_date = db_record["dateoflastattendancepunch"]

            if isinstance(raw_date, datetime):
                punch_date = raw_date.date()

            elif isinstance(raw_date, date):
                punch_date = raw_date

            else:
                punch_date = datetime.fromisoformat(
                    str(raw_date).strip()
                ).date()

        except (ValueError, TypeError):
            logger.warning(
                "Skipped %s: missing or invalid punch date %r",
                employee_code,
                db_record["dateoflastattendancepunch"]
            )
            continue

        # More than 7 days
        if punch_date < cutoff_date:

            eligible_records.append({
                **employee,
                "Employee Name": db_record["employeename"],
                "Date of Last Attendance Punch": punch_date.strftime(
                    "%d-%m-%Y"
                )
            })

    
    

    logger.info("--- Employee Matching ---")
    logger.info("Resignation employees received: %s", len(resignation_data))
    logger.info("Database records fetched: %s", len(db_records))
    logger.info("Eligible employees: %s", len(eligible_records))


    return eligible_records


# MAIN EXECUTION
if __name__ == "__main__":

    try:

        # Function 1
        resignation_data = extract_resignation_employees()

        # Function 2 receives function 1's result directly
        eligible_employees = match_resignation_employees(
            resignation_data
        )

        employee_codes = [
        employee["Employee Code"]
        for employee in eligible_employees
        ]

        logger.info("resignation_data %s", employee_codes[0:5])

    except Exception:
        logger.exception("Resignation extraction failed.")
        raise