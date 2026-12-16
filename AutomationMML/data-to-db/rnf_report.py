
import pandas as pd
import psycopg2
from psycopg2.extras import execute_batch

EXCEL_FILE = r"C:\Users\user\Desktop\AutomationMML\Hr_LWPunch (2).xlsx"

DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "automation_mml",
    "user": "postgres",
    "password": "password"
}


def create_rpa_fnf_report():

    # Read Excel
    df = pd.read_excel(EXCEL_FILE, dtype=str)

    # Remove accidental leading/trailing spaces
    df.columns = df.columns.astype(str).str.strip()

    # Exact Excel column names
    required_columns = [
        "employeeno",
        "employeename",
        "dateoflastattendancepunch"
    ]

    # Validate columns
    missing = set(required_columns) - set(df.columns)

    if missing:
        raise ValueError(f"Missing Excel columns: {missing}")

    # Select only required columns in the correct order
    df = df[required_columns]

    # Convert empty values to NULL
    df = df.astype(object).where(pd.notna(df), None)

    conn = psycopg2.connect(**DB_CONFIG)

    try:
        with conn.cursor() as cursor:

            # Drop existing table
            cursor.execute("""
                DROP TABLE IF EXISTS public.rpa_fnf_report
            """)

            # Create table
            cursor.execute("""
                CREATE TABLE public.rpa_fnf_report (
                    employeeno TEXT,
                    employeename TEXT,
                    dateoflastattendancepunch TEXT
                )
            """)

            # Insert data
            insert_query = """
                INSERT INTO public.rpa_fnf_report (
                    employeeno,
                    employeename,
                    dateoflastattendancepunch
                )
                VALUES (%s, %s, %s)
            """

            records = list(df.itertuples(index=False, name=None))

            execute_batch(cursor, insert_query, records, page_size=100)

            conn.commit()

            print("Table created successfully!")
            print(f"Total records inserted: {len(records)}")

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    create_rpa_fnf_report()
