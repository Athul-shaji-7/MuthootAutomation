import uuid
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


def create_automation_run(metadata):

    run_id = str(uuid.uuid4())

    conn = get_db_connection()

    try:
        with conn:
            with conn.cursor() as cursor:
                cursor.execute("""
                    INSERT INTO automation_history (
                        run_id,
                        record_type,
                        status,
                        remark,
                        metadata
                    )
                    VALUES (
                        %s,
                        'RUN',
                        'READY_FOR_PROCESSING',
                        'Employee extraction and filtering completed',
                        %s
                    )
                """, (run_id, json.dumps(metadata)))

        logger.info("Automation Run Created | Run ID: %s", run_id)

        return run_id

    finally:
        conn.close()


def save_employee_history(run_id, results):

    if not results:
        logger.warning("No employee results to save.")
        return

    conn = get_db_connection()

    try:
        with conn:
            with conn.cursor() as cursor:

                query = """
                    INSERT INTO automation_history (
                        run_id,
                        record_type,
                        employee_code,
                        status,
                        remark
                    )
                    VALUES (%s, 'EMPLOYEE', %s, %s, %s)
                """

                records = [
                    (
                        run_id,
                        result["employee_code"],
                        result["status"],
                        (
                            "Comment entered successfully; "
                            "Close resignation not submitted or Already closed"
                            if not result.get("submitted")
                            else "Close resignation submitted successfully"
                        )
                    )
                    for result in results
                ]

                cursor.executemany(query, records)

        logger.info(
            "Employee history saved | Run ID: %s | Total: %s",
            run_id,
            len(results)
        )

    except Exception:
        logger.exception("Failed to save employee history.")
        raise

    finally:
        conn.close()


def complete_automation_run(run_id, status, remark=None):

    conn = get_db_connection()

    try:
        with conn:
            with conn.cursor() as cursor:
                cursor.execute("""
                    UPDATE automation_history
                    SET status = %s,
                        remark = %s,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE run_id = %s
                    AND record_type = 'RUN'
                """, (status, remark, run_id))

    finally:
        conn.close()
        

def get_automation_email_data(run_id):
    """
    Fetch automation run and employee history from PostgreSQL.
    """

    conn = get_db_connection()

    try:
        with conn.cursor() as cursor:

            # Fetch run details
            cursor.execute("""
                SELECT
                    status,
                    remark,
                    metadata,
                    created_at
                FROM automation_history
                WHERE run_id = %s
                  AND record_type = 'RUN'
            """, (run_id,))

            run_data = cursor.fetchone()

            if not run_data:
                raise ValueError(
                    f"Automation run not found: {run_id}"
                )

            # Fetch employee details
            cursor.execute("""
                SELECT
                    employee_code,
                    status,
                    remark,
                    created_at
                FROM automation_history
                WHERE run_id = %s
                  AND record_type = 'EMPLOYEE'
                ORDER BY id
            """, (run_id,))

            employee_data = cursor.fetchall()

        return run_data, employee_data

    finally:
        conn.close()