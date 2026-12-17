

from datetime import date, datetime, timedelta

from dotenv import load_dotenv

# from db_history import complete_automation_run,create_automation_run,get_db_connection,setup_logger

from db_history import get_db_connection,setup_logger



load_dotenv()




logger = setup_logger()





# FUNCTION 1: Extract resigned employees from master_data
def extract_resignation_employees():

    conn = get_db_connection()

    try:
        with conn.cursor() as cursor:

            query = """
              SELECT [Employee Code]
                FROM [MFL_RPA_FNF].[dbo].[MasterFile]
                WHERE LOWER(TRIM([Employment Status])) = 'resigned'
                    AND LOWER(TRIM([Current Stage])) NOT IN (
                        'completed',
                        'n/a',
                        'resignation release fnf'
                    )
                    AND [Employee Code] IS NOT NULL
                    AND TRIM([Employee Code]) <> '';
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
               WITH LatestAttendance AS
                    (
                        SELECT
                            employeeno,
                            employeename,
                            dateoflastattendancepunch,
                            ROW_NUMBER() OVER
                            (
                                PARTITION BY employeeno
                                ORDER BY dateoflastattendancepunch DESC
                            ) AS rn
                        FROM RPA_FNF_Report
                        WHERE dateoflastattendancepunch >= '2026-01-01'
                    )
                    SELECT
                        employeeno,
                        employeename,
                        dateoflastattendancepunch
                    FROM LatestAttendance
                    WHERE rn = 1
                    ORDER BY employeeno;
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

    metadata = {
        "source_tables": [
            "public.master_data",
            "public.rpa_fnf_report"
        ],
        "extraction": {
            "resignation_employees_from_master": len(resignation_data),
            "fnf_records_fetched": len(db_records)
        },
        "filtering": {
            "eligible_employees": len(eligible_records),
            "cutoff_date": cutoff_date.isoformat(),
            "filter_condition": "Last attendance punch older than 7 days"
        }
    }

    return eligible_records, metadata


# MAIN EXECUTION

# if __name__ == "__main__":

#     run_id = None

#     try:

#         # STEP 1: Extract resignation employees
#         resignation_data = extract_resignation_employees()

#         # STEP 2: Match with FNF report and filter
#         eligible_employees, metadata = match_resignation_employees(
#             resignation_data
#         )

#         # STEP 3: Create automation run with metadata
#         run_id = create_automation_run(metadata)

#         # STEP 4: Get eligible employee codes
#         employee_codes = [
#             employee["Employee Code"]
#             for employee in eligible_employees
#         ]

#         logger.info("Run ID: %s", run_id)
#         logger.info(
#             "Eligible employee count: %s",
#             len(employee_codes)
#         )

#         logger.info(
#             "Eligible employee codes: %s",
#             employee_codes[:5]
#         )

#         # STEP 5: Pass run_id and eligible_employees
#         # to your PeopleStrong processing function.

#         # Do not mark employees SUCCESS here.
#         # Save their individual history after actual processing.

#     except Exception as error:

#         logger.exception("Resignation extraction failed.")

#         if run_id:
#             complete_automation_run(
#                 run_id,
#                 "FAILED",
#                 str(error)
#             )

#         raise
