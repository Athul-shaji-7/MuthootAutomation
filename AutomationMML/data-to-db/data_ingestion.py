
import pandas as pd
import psycopg2
from psycopg2 import sql
from psycopg2.extras import execute_batch

EXCEL_FILE = r"C:\Users\user\Desktop\AutomationMML\Master_File 7.xlsx"

DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "automation_mml",
    "user": "postgres",
    "password": "password"
}

TABLE_NAME = "master_data"


def create_and_insert_table():

    # Read Excel
    df = pd.read_excel(EXCEL_FILE, dtype=str)

    # Clean headers
    df.columns = df.columns.astype(str).str.strip()

    # Check duplicate headers
    # Automatically make duplicate column names unique
    new_columns = []
    used_columns = set()
    column_counts = {}

    for column in df.columns:
        column = str(column).strip()

        if column not in column_counts:
            column_counts[column] = 1
            new_column = column
        else:
            column_counts[column] += 1
            new_column = f"{column}_{column_counts[column]}"

            while new_column in used_columns:
                column_counts[column] += 1
                new_column = f"{column}_{column_counts[column]}"

        used_columns.add(new_column)
        new_columns.append(new_column)

    df.columns = new_columns

    print("Duplicate headers handled.")
    print(f"Total columns: {len(df.columns)}")

    print(f"Excel columns found: {len(df.columns)}")
    print(f"Excel rows found: {len(df)}")

    conn = psycopg2.connect(**DB_CONFIG)

    try:
        with conn.cursor() as cursor:

            # Drop existing table
            cursor.execute(
                sql.SQL("DROP TABLE IF EXISTS {}").format(
                    sql.Identifier(TABLE_NAME)
                )
            )

            print("Existing table dropped.")

            # Generate CREATE TABLE statement
            column_definitions = [
                sql.SQL("{} TEXT").format(sql.Identifier(column))
                for column in df.columns
            ]

            create_query = sql.SQL(
                "CREATE TABLE {} ({})"
            ).format(
                sql.Identifier(TABLE_NAME),
                sql.SQL(", ").join(column_definitions)
            )

            cursor.execute(create_query)

            print("New table created successfully.")

            # Prepare INSERT query
            insert_query = sql.SQL(
                "INSERT INTO {} ({}) VALUES ({})"
            ).format(
                sql.Identifier(TABLE_NAME),
                sql.SQL(", ").join(
                    sql.Identifier(column) for column in df.columns
                ),
                sql.SQL(", ").join(
                    sql.Placeholder() for _ in df.columns
                )
            )

            # Convert empty values to None
            df = df.astype(object).where(pd.notna(df), None)

            records = list(df.itertuples(index=False, name=None))

            execute_batch(
                cursor,
                insert_query.as_string(conn),
                records,
                page_size=100
            )

            conn.commit()

            print("Data inserted successfully.")

            cursor.execute(
                sql.SQL("SELECT COUNT(*) FROM {}").format(
                    sql.Identifier(TABLE_NAME)
                )
            )

            count = cursor.fetchone()[0]

            print(f"Total records inserted: {count}")
            print(f"Total columns created: {len(df.columns)}")

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    create_and_insert_table()
