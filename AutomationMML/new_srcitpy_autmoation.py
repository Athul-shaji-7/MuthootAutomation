import os
import re
import sys
import logging
from datetime import datetime
from pathlib import Path
from data__matching import setup_logger
from db_history import save_employee_history

from dotenv import load_dotenv
from playwright.sync_api import (
    sync_playwright,
    TimeoutError as PlaywrightTimeoutError
)

load_dotenv()

APP_URL = "https://mpg.peoplestrong.com/oneweb/#/home"
PROFILE_DIR = Path("./peoplestrong_browser_profile")
# LOG_DIR = Path("./logs")


# def setup_logger():
#     """Log to the terminal and to a new file in the logs folder."""

#     LOG_DIR.mkdir(exist_ok=True)

#     log_file = LOG_DIR / f"peoplestrong_{datetime.now():%Y%m%d_%H%M%S}.log"

#     logger = logging.getLogger("peoplestrong")
#     logger.setLevel(logging.INFO)

#     formatter = logging.Formatter(
#         "%(asctime)s | %(levelname)s | %(message)s",
#         datefmt="%Y-%m-%d %H:%M:%S"
#     )

#     for handler in (
#         logging.StreamHandler(sys.stdout),
#         logging.FileHandler(log_file, encoding="utf-8")
#     ):
#         handler.setFormatter(formatter)
#         logger.addHandler(handler)

#     logger.info("Log file: %s", log_file)

#     return logger


logger = setup_logger()


def get_credentials():
    employee_id = os.getenv("PEOPLESTRONG_EMPLOYEE_ID")
    password = os.getenv("PEOPLESTRONG_PASSWORD")

    if not employee_id or not password:
        raise ValueError("Credentials missing in .env")

    return employee_id, password





def login_to_peoplestrong(page, employee_id, password):

    logger.info("Opening PeopleStrong...")

    page.goto(APP_URL, wait_until="domcontentloaded")
    page.wait_for_timeout(8000)

    logger.info("Initial URL: %s", page.url)

    # ------------------------------------------------
    # Helper: Check whether a locator is visible
    # ------------------------------------------------
    def is_visible(locator):
        try:
            return locator.count() > 0 and locator.first.is_visible()
        except Exception:
            return False

    # ------------------------------------------------
    # Helper: Detect login forms
    # ------------------------------------------------
    def detect_login_form():

        # Muthoot login form
        muthoot_username = page.get_by_placeholder(
            "EmployeeID", exact=False
        )

        muthoot_password = page.get_by_placeholder(
            "Password", exact=False
        )

        if (
            is_visible(muthoot_username)
            and is_visible(muthoot_password)
        ):
            return "MUTHOOT"

        # ADFS login form
        adfs_username = page.locator("#userNameInput")
        adfs_password = page.locator("#passwordInput")

        if (
            is_visible(adfs_username)
            and is_visible(adfs_password)
        ):
            return "ADFS"

        return None

    # ------------------------------------------------
    # Helper: Verify authenticated Flutter application
    # ------------------------------------------------
    def is_application_loaded():

        if "mpg.peoplestrong.com" not in page.url:
            return False

        if detect_login_form():
            return False

        # Flutter application root
        flutter_root = page.locator("flt-glass-pane")

        return flutter_root.count() > 0

    # ------------------------------------------------
    # STEP 1: Wait for redirects and detect login state
    # ------------------------------------------------
    logger.info("Checking authentication status...")

    login_type = None

    for attempt in range(20):

        login_type = detect_login_form()

        if login_type:
            logger.info("Login form detected: %s", login_type)
            break

        if is_application_loaded():

            logger.info("PeopleStrong application detected.")

            # Allow time for delayed session redirects
            page.wait_for_timeout(5000)

            if is_application_loaded():
                logger.info("Existing authenticated session verified.")
                logger.info("Current URL: %s", page.url)
                return

        page.wait_for_timeout(1000)

    # ------------------------------------------------
    # STEP 2: Handle Muthoot login
    # ------------------------------------------------
    if login_type == "MUTHOOT":

        logger.info("Entering Muthoot credentials...")

        username_field = page.get_by_placeholder(
            "EmployeeID", exact=False
        )

        password_field = page.get_by_placeholder(
            "Password", exact=False
        )

        username_field.fill(employee_id)
        password_field.fill(password)

        logger.info("Credentials entered.")

        sign_in_button = page.get_by_role(
            "button",
            name="Sign in",
            exact=False
        )

        sign_in_button.click()

        logger.info("Muthoot Sign in clicked.")

    # ------------------------------------------------
    # STEP 3: Handle ADFS login
    # ------------------------------------------------
    elif login_type == "ADFS":

        logger.info("Entering ADFS credentials...")

        page.locator("#userNameInput").fill(employee_id)
        page.locator("#passwordInput").fill(password)

        page.locator("#submitButton").click()

        logger.info("ADFS login submitted.")

    else:

        raise Exception(
            "Could not verify an authenticated session "
            "or identify a supported login form."
        )

    # ------------------------------------------------
    # STEP 4: Wait for authentication to complete
    # ------------------------------------------------
    logger.info("Waiting for PeopleStrong authentication...")

    authenticated = False

    for attempt in range(120):

        if is_application_loaded():

            # Confirm the app remains loaded
            page.wait_for_timeout(3000)

            if is_application_loaded():
                authenticated = True
                break

        page.wait_for_timeout(1000)

    # ------------------------------------------------
    # STEP 5: Final verification
    # ------------------------------------------------
    if not authenticated:

        logger.error("Final URL: %s", page.url)

        raise Exception(
            "PeopleStrong authentication could not be verified."
        )

    logger.info("PeopleStrong login successful.")
    logger.info("Authenticated URL: %s", page.url)




def find_sidebar_exit(page):
    """Find the Exit menu item in the left navigation."""

    candidates = page.get_by_text("Exit", exact=True)

    for i in range(candidates.count()):
        element = candidates.nth(i)

        if not element.is_visible():
            continue

        box = element.bounding_box()

        if box and box["x"] < 250 and box["y"] > 80:
            return element

    return None


def open_exit_history(page):

    logger.info("Step 1: Expanding sidebar...")

    # Screenshot shows the double-chevron at the top
    # of the collapsed sidebar.
    page.mouse.click(94, 52)

    page.wait_for_timeout(2000)

    logger.info("Step 2: Locating Exit menu...")

    exit_menu = page.get_by_text(
        "Exit",
        exact=True
    )

    found_exit = None

    for i in range(exit_menu.count()):

        item = exit_menu.nth(i)

        if item.is_visible():
            box = item.bounding_box()

            if box and box["x"] < 250 and box["y"] > 80:
                found_exit = item
                break

    if found_exit is None:
        logger.error("Exit menu not found.")
        logger.error("Current URL: %s", page.url)

        raise Exception("Could not locate Exit menu.")

    logger.info("Step 3: Hovering over Exit...")

    found_exit.hover()

    page.wait_for_timeout(2000)

    logger.info("Step 4: Searching View Exit History...")

    history = page.get_by_text(
        "View Exit History",
        exact=True
    ).first

    history.wait_for(
        state="visible",
        timeout=30000
    )

    logger.info("Step 5: Clicking View Exit History...")

    history.click()

    page.wait_for_timeout(5000)

    logger.info("Exit History opened!")
    logger.info("Final URL: %s", page.url)

    return page.url





def expand_sidebar(page):
    logger.info("Expanding PeopleStrong sidebar...")

    # Click the double-chevron icon
    page.mouse.click(48, 62)
    page.wait_for_timeout(2000)

    result = page.evaluate("""() => {
        return [...document.querySelectorAll('flt-platform-view')]
            .map(el => {
                const r = el.getBoundingClientRect();
                return {
                    id: el.id,
                    x: Math.round(r.x),
                    y: Math.round(r.y),
                    width: Math.round(r.width),
                    height: Math.round(r.height)
                };
            });
    }""")

    logger.info("Sidebar dimensions: %s", result)



def open_exit_menu(page):
    logger.info("Hovering over Exit menu...")

    # Hover over the Exit menu item
    page.mouse.move(50, 258)
    page.wait_for_timeout(2000)

    logger.info("Current URL: %s", page.url)




def click_view_exit_history(page):
    logger.info("Clicking View Exit History...")

    context = page.context
    opened_pages = []

    # Detect whether PeopleStrong opens a separate tab
    context.on("page", lambda new_page: opened_pages.append(new_page))

    # Actual coordinates from the 1366 x 768 screenshot
    page.mouse.move(320, 460)
    page.wait_for_timeout(500)

    page.mouse.click(320, 460)

    # Wait for navigation or a new tab
    page.wait_for_timeout(8000)

    if opened_pages:
        target_page = opened_pages[-1]
        target_page.wait_for_load_state("domcontentloaded")
        logger.info("A new tab was opened.")
    else:
        target_page = page
        logger.info("Navigation occurred in the existing tab.")

    logger.info("Final URL: %s", target_page.url)
    logger.info("Page title: %s", target_page.title())

    return target_page






def select_role_for_all_activities(page):
    logger.info("Selecting Role For All Activities...")

    # 1. Locate the dropdown
    dropdown = page.locator("#requestType a.dropdown-button")
    dropdown.wait_for(state="visible", timeout=15000)

    # 2. Open dropdown
    dropdown.click()
    page.wait_for_timeout(1000)

    # 3. Locate role option
    role_option = page.locator(
        "li.tooltip-section"
    ).filter(
        has=page.locator("label").filter(
            has_text="Role For All Activities"
        )
    )

    role_option.wait_for(state="visible", timeout=15000)

    logger.info("Role option found: %s", role_option.count())

    # 4. Select role
    role_option.click()
    page.wait_for_timeout(1000)

    # 5. Verify selected role
    selected_role = dropdown.inner_text().strip()
    logger.info("Selected role: %s", selected_role)

    if "role for all activities" not in selected_role.casefold():
        raise Exception("Role selection verification failed.")

    logger.info("Role selection verified successfully.")

    # 6. Locate actual OK link
    ok_button = page.locator(
        "a.btn.btn-default"
    ).filter(
        has_text="OK"
    )

    ok_button.wait_for(state="visible", timeout=15000)

    logger.info("OK link found: %s", ok_button.count())

    # 7. Click OK
    ok_button.click()

    logger.info("OK clicked successfully.")

    # 8. Wait for page response
    page.wait_for_timeout(5000)

    logger.info("Current URL: %s", page.url)

    logger.info("Role selection completed.")




def remove_resignation_date_filter(page):
    print("\nChecking Resignation Date filter...")

    filter_chip = page.locator(
        ".chips-wrapper .chip"
    ).filter(
        has_text="Year : 2026"
    )

    # Check whether the filter exists.
    if filter_chip.count() == 0:
        print("Resignation Date filter already removed. Skipping.")
        return

    filter_chip.wait_for(
        state="visible",
        timeout=60000
    )

    print("Filter chip found.")

    remove_button = filter_chip.locator(
        "span.close-btn[title='Remove']"
    )

    if remove_button.count() != 1:
        raise Exception("Remove button not found uniquely.")

    coordinates = remove_button.evaluate("""
        el => {
            const rect = el.getBoundingClientRect();
            return {
                x: rect.x,
                y: rect.y,
                width: rect.width,
                height: rect.height
            };
        }
    """)

    x = coordinates["x"] + coordinates["width"] / 2
    y = coordinates["y"] + coordinates["height"] / 2

    page.mouse.click(x, y)

    # Verify filter removal.
    filter_chip.wait_for(
        state="detached",
        timeout=30000
    )

    print("Filter removed successfully.")




def wait_for_page_loader(page, timeout=60000):
    """
    Wait until PeopleStrong loading overlay disappears.
    """

    loader = page.locator(".loader")

    try:
        loader.first.wait_for(
            state="hidden",
            timeout=timeout
        )
        logger.info("Page loader disappeared.")

    except PlaywrightTimeoutError:
        raise Exception(
            "PeopleStrong loader did not disappear."
        )


def search_employee(page, employee_code):

    logger.info("Searching employee: %s", employee_code)

    # Step 1: Wait for previous loading to finish
    wait_for_page_loader(page)

    # Step 2: Locate search input
    search_input = page.locator("#searchMobileOne")

    search_input.wait_for(
        state="visible",
        timeout=15000
    )

    # Step 3: Enter employee code
    search_input.fill(employee_code)

    logger.info("Employee code entered: %s", employee_code)

    # Step 4: Wait for loader before clicking
    wait_for_page_loader(page)

    # Step 5: Click search
    search_button = page.locator(
        "div.search-block button[type='submit']"
    )

    search_button.wait_for(
        state="visible",
        timeout=15000
    )

    search_button.click(timeout=30000)

    logger.info("Search button clicked.")

    # Step 6: Wait for search results loading
    wait_for_page_loader(page)

    logger.info("Search completed: %s", employee_code)






def open_resignation_record(page, employee_code):
    logger.info("Opening resignation record for: %s", employee_code)
    wait_for_page_loader(page, timeout=60000)

    # Find rows matching the employee code
    employee_rows = page.locator("tr").filter(
        has_text=employee_code
    )

    employee_rows.first.wait_for(
        state="visible",
        timeout=60000
    )

    row_count = employee_rows.count()

    logger.info("Matching rows: %s", row_count)

    if row_count == 0:
        raise Exception(
            f"No resignation record found for {employee_code}"
        )

    # Select the first matching row
    employee_row = employee_rows.first

    resignation_link = employee_row.locator("a").first

    resignation_link.wait_for(
        state="visible",
        timeout=10000
    )

    resignation_code = resignation_link.inner_text().strip()

    logger.info("Selected first matching row.")
    logger.info("Resignation Code: %s", resignation_code)

    # Open the selected record
    resignation_link.click()
    logger.info("Resignation record clicked.")

    # Wait for record page to load
    wait_for_page_loader(page, timeout=60000)

    logger.info("Resignation record opened.")

    page.wait_for_timeout(4000)

    logger.info("Current URL: %s", page.url)







def click_close_resignation(page, employee_code):

    logger.info(
        "Opening Close Resignation popup for %s...",
        employee_code
    )

    wait_for_page_loader(page, timeout=60000)

    # Step 1: Open the popup using the main page button
    open_button = page.locator(
        "a.btn.btn-white"
    ).filter(
        has_text="Close Resignation"
    )

    open_button.wait_for(
        state="visible",
        timeout=15000
    )

    if open_button.count() != 1:
        raise Exception(
            "Main Close Resignation button is not unique."
        )

    open_button.scroll_into_view_if_needed()
    open_button.click()

    logger.info("Close Resignation popup opened.")

    # Step 2: Enter closing reason
    closing_reason = (
        "Resigned and Absconded during the Notice Period"
    )

    comment_box = page.locator("textarea:visible").last

    comment_box.wait_for(
        state="visible",
        timeout=15000
    )

    comment_box.fill(closing_reason)

    # Step 3: Verify comment
    entered_comment = comment_box.input_value()

    if entered_comment != closing_reason:
        raise Exception(
            "Closing reason verification failed."
        )

    logger.info("Closing reason entered and verified.")

    # Step 4: Locate actual popup submit button
    submit_button = page.locator(
        "a.btn.btn-default"
    ).filter(
        has_text="Close Resignation"
    )

    submit_button.wait_for(
        state="visible",
        timeout=15000
    )

    if submit_button.count() != 1:
        raise Exception(
            "Popup Close Resignation submit button is not unique."
        )

    logger.info(
        "Actual popup submission button identified."
    )

    # Step 5: Click actual submit button
    submit_button.scroll_into_view_if_needed()

    submit_button.click(timeout=30000)

    logger.info(
        "Close Resignation submission button clicked for %s.",
        employee_code
    )

    # Step 6: Wait for redirect
    page.wait_for_url(
        "**/exit/resignationStatusAll",
        timeout=60000
    )

    logger.info(
        "Redirected to resignation status page."
    )

    logger.info(
        "Close Resignation submission action completed for %s.",
        employee_code
    )

    return True







def process_multiple_employees(page, employee_codes):
    results = []

    for index, employee_code in enumerate(employee_codes, start=1):

        logger.info("=" * 60)
        logger.info("PROCESSING EMPLOYEE %s/%s", index, len(employee_codes))
        logger.info("EMPLOYEE CODE: %s", employee_code)
        logger.info("=" * 60)

        try:

            remove_resignation_date_filter(page)

            # Step 1: Search employee
            search_employee(page, employee_code)

            # Step 2: Open resignation record
            open_resignation_record(page, employee_code)

            # Step 3: Open Close Resignation and enter comment
            click_close_resignation(page,employee_code)

            results.append({
                "employee_code": employee_code,
                "status": "CLOSE_RESIGNATION_CLICKED",
                "submitted": True
            })

            logger.info("Employee %s processed.", employee_code)

            # IMPORTANT:
            # The comment has not been submitted.
            # Review it before leaving this record.

            # Step 4: Return to employee list
           
            logger.info(
                "Close Resignation action completed for %s.",
                employee_code
            )

            logger.info("Returned to resignation status page.")

            logger.info("Returned to Exit History successfully.")

            logger.info("Returned to Exit History successfully.")

        except Exception as error:

            logger.error(
                "ERROR processing %s: %s",
                employee_code,
                error
            )

            results.append({
                "employee_code": employee_code,
                "status": "FAILED",
                "submitted": False,
                "error": str(error)
            })

            # Recover Exit History page before next employee
            try:
                search_input = page.locator("#searchMobileOne")

                if not search_input.is_visible():
                    page.go_back(
                        wait_until="domcontentloaded",
                        timeout=60000
                    )

                search_input.wait_for(
                    state="visible",
                    timeout=60000
                )

                wait_for_page_loader(
                    page,
                    timeout=60000
                )

                logger.info(
                    "Recovered Exit History page for %s.",
                    employee_code
                )
                logger.info("Continuing with the next employee.")

            except Exception as recovery_error:

                logger.error(
                    "Page recovery failed: %s",
                    recovery_error
                )

                logger.error(
                    "Stopping because the browser page is not ready."
                )

                break


    logger.info("=" * 60)
    logger.info("EMPLOYEE PROCESSING SUMMARY")
    logger.info("=" * 60)

    for result in results:
        logger.info("%s", result)

    return results


def playwright_main(employee_codes,run_id):
    logger.info("length %s", len(employee_codes))

    employee_id, password = get_credentials()

    with sync_playwright() as p:

        browser = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=False,
            viewport={
                "width": 1366,
                "height": 768
            }
        )

        page = (
            browser.pages[0]
            if browser.pages
            else browser.new_page()
        )

        try:

            # STEP 1: Login
            login_to_peoplestrong(
                page,
                employee_id,
                password
            )


            if "mpg.peoplestrong.com" not in page.url:
                raise Exception("Not on PeopleStrong after login.")

            logger.info("Authentication verified. Starting navigation...")
            # STEP 2: Navigate to Exit History
            # final_url = open_exit_history(page)
            page.wait_for_timeout(3000)
            expand_sidebar(page)
            open_exit_menu(page)
            
            exit_history_page = click_view_exit_history(page)

            select_role_for_all_activities(exit_history_page)
         
            results = process_multiple_employees(
                exit_history_page,
                employee_codes
            )

            print(results)
            save_employee_history(run_id,results)





            logger.info("==============================")
            logger.info("AUTOMATION COMPLETED")
            logger.info("==============================")
            # print("Exit History URL:", final_url)

            # STEP 3: Keep browser open
          

        except Exception as error:

            logger.exception("ERROR: %s", error)

          
        finally:
            browser.close()


