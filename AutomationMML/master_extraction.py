
import os
import json
import psycopg2
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv


load_dotenv()


def extract_resignation_employees(output_dir="output"):

    # Database configuration from .env
    db_config = {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": os.getenv("DB_PORT", "5432"),
        "database": os.getenv("DB_NAME"),
        "user": os.getenv("DB_USER"),
        "password": os.getenv("DB_PASSWORD")
    }

    conn = psycopg2.connect(**db_config)

    try:
        with conn.cursor() as cursor:

            query = """
                SELECT
                    "Employee Code"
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

        # Convert database rows to JSON records
        result = [
            {"Employee Code": row[0]}
            for row in rows
        ]

        # Create output directory
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        # Timestamped filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = output_path / f"resignation_{timestamp}.json"

        # Save JSON
        with open(output_file, "w", encoding="utf-8") as file:
            json.dump(result, file, indent=4, ensure_ascii=False)

        print(f"Matching resignation employees: {len(result)}")
        print(f"Output: {output_file}")

        return result

    finally:
        conn.close()


if __name__ == "__main__":

    resignation_data = extract_resignation_employees()
