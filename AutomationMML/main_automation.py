from new_srcitpy_autmoation import playwright_main
from data__matching import extract_resignation_employees,match_resignation_employees
from db_history import complete_automation_run,create_automation_run,setup_logger
from mail_configuration import send_outlook_email



logger = setup_logger()


# # MAIN EXECUTION
# if __name__ == "__main__":

#     # Function 1
#     resignation_data = extract_resignation_employees()

#     # Function 2 receives function 1's result directly
#     eligible_employees = match_resignation_employees(
#         resignation_data
#     )

#     employee_codes = [
#     employee["Employee Code"]
#     for employee in eligible_employees
#     ]

#     logger.info("resignation_employee_codes %s", employee_codes[0:51])
    

#     playwright_main(employee_codes[0:51])




if __name__ == "__main__":

    run_id = None

    try:

        # STEP 1: Extract resignation employees
        resignation_data = extract_resignation_employees()

        # STEP 2: Match with FNF report and filter
        eligible_employees, metadata = match_resignation_employees(
            resignation_data
        )

        # STEP 3: Create automation run with metadata
       
        run_id = create_automation_run(metadata)

        # STEP 4: Get eligible employee codes
        employee_codes = [
            employee["Employee Code"]
            for employee in eligible_employees
        ]

        logger.info("Run ID: %s", run_id)
        logger.info(
            "Eligible employee count: %s",
            len(employee_codes)
        )

        logger.info(
            "Eligible employee codes: %s",
            employee_codes[:5]
        )

        # STEP 5: Pass run_id and eligible_employees
        # to your PeopleStrong processing function.
        playwright_main(employee_codes[:3],run_id)

        complete_automation_run(
        run_id,
        "COMPLETED",
        "Employee processing completed"
        )
          # Send Outlook email
        # send_outlook_email(run_id)

        # Do not mark employees SUCCESS here.
        # Save their individual history after actual processing.

    except Exception as error:

        logger.exception("Resignation extraction failed.")

        if run_id:
            complete_automation_run(
                run_id,
                "FAILED",
                str(error)
            )

        raise
