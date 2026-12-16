from new_srcitpy_autmoation import playwright_main
from data__matching import extract_resignation_employees,match_resignation_employees

from data__matching import setup_logger

logger = setup_logger()


# MAIN EXECUTION
if __name__ == "__main__":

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

    logger.info("resignation_employee_codes %s", employee_codes[0:51])
    

    playwright_main(employee_codes[0:51])

