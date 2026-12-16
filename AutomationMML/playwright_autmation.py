
import os
import re
from pathlib import Path

from dotenv import load_dotenv
from playwright.sync_api import (
    sync_playwright,
    TimeoutError as PlaywrightTimeoutError
)

load_dotenv()

APP_URL = "https://mpg.peoplestrong.com/oneweb/#/home"
PROFILE_DIR = Path("./peoplestrong_browser_profile")





def get_credentials():
    employee_id = os.getenv("PEOPLESTRONG_EMPLOYEE_ID")
    password = os.getenv("PEOPLESTRONG_PASSWORD")

    if not employee_id or not password:
        raise ValueError("Credentials missing in .env")

    return employee_id, password





def login_to_peoplestrong(page, employee_id, password):

    print("\nOpening PeopleStrong...")

    page.goto(APP_URL, wait_until="domcontentloaded")
    page.wait_for_timeout(8000)

    print("Initial URL:", page.url)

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
    print("\nChecking authentication status...")

    login_type = None

    for attempt in range(20):

        login_type = detect_login_form()

        if login_type:
            print("Login form detected:", login_type)
            break

        if is_application_loaded():

            print("PeopleStrong application detected.")

            # Allow time for delayed session redirects
            page.wait_for_timeout(5000)

            if is_application_loaded():
                print("Existing authenticated session verified.")
                print("Current URL:", page.url)
                return

        page.wait_for_timeout(1000)

    # ------------------------------------------------
    # STEP 2: Handle Muthoot login
    # ------------------------------------------------
    if login_type == "MUTHOOT":

        print("\nEntering Muthoot credentials...")

        username_field = page.get_by_placeholder(
            "EmployeeID", exact=False
        )

        password_field = page.get_by_placeholder(
            "Password", exact=False
        )

        username_field.fill(employee_id)
        password_field.fill(password)

        print("Credentials entered.")

        sign_in_button = page.get_by_role(
            "button",
            name="Sign in",
            exact=False
        )

        sign_in_button.click()

        print("Muthoot Sign in clicked.")

    # ------------------------------------------------
    # STEP 3: Handle ADFS login
    # ------------------------------------------------
    elif login_type == "ADFS":

        print("\nEntering ADFS credentials...")

        page.locator("#userNameInput").fill(employee_id)
        page.locator("#passwordInput").fill(password)

        page.locator("#submitButton").click()

        print("ADFS login submitted.")

    else:

        page.screenshot(
            path="login_detection_failed.png",
            full_page=True
        )

        raise Exception(
            "Could not verify an authenticated session "
            "or identify a supported login form."
        )

    # ------------------------------------------------
    # STEP 4: Wait for authentication to complete
    # ------------------------------------------------
    print("\nWaiting for PeopleStrong authentication...")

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

        page.screenshot(
            path="login_verification_failed.png",
            full_page=True
        )

        print("Final URL:", page.url)

        raise Exception(
            "PeopleStrong authentication could not be verified."
        )

    print("\nPeopleStrong login successful.")
    print("Authenticated URL:", page.url)

    page.screenshot(
        path="login_success.png",
        full_page=True
    )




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

    print("\nStep 1: Expanding sidebar...")

    # Screenshot shows the double-chevron at the top
    # of the collapsed sidebar.
    page.mouse.click(94, 52)

    page.wait_for_timeout(2000)

    page.screenshot(path="sidebar_expanded.png")

    print("Step 2: Locating Exit menu...")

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
        print("Exit menu not found.")
        print("Current URL:", page.url)

        page.screenshot(
            path="exit_menu_not_found.png",
            full_page=True
        )

        raise Exception("Could not locate Exit menu.")

    print("Step 3: Hovering over Exit...")

    found_exit.hover()

    page.wait_for_timeout(2000)

    print("Step 4: Searching View Exit History...")

    history = page.get_by_text(
        "View Exit History",
        exact=True
    ).first

    history.wait_for(
        state="visible",
        timeout=30000
    )

    print("Step 5: Clicking View Exit History...")

    history.click()

    page.wait_for_timeout(5000)

    print("Exit History opened!")
    print("Final URL:", page.url)

    page.screenshot(
        path="exit_history_page.png",
        full_page=True
    )

    return page.url





def expand_sidebar(page):
    print("\nExpanding PeopleStrong sidebar...")

    # Click the double-chevron icon
    page.mouse.click(48, 62)
    page.wait_for_timeout(2000)

    page.screenshot(path="sidebar_expanded.png")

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

    print("Sidebar dimensions:", result)
    print("Screenshot saved: sidebar_expanded.png")



def open_exit_menu(page):
    print("\nHovering over Exit menu...")

    # Hover over the Exit menu item
    page.mouse.move(50, 258)
    page.wait_for_timeout(2000)

    # Capture the submenu
    page.screenshot(path="exit_submenu.png")

    print("Current URL:", page.url)
    print("Screenshot saved: exit_submenu.png")




def click_view_exit_history(page):
    print("\nClicking View Exit History...")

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
        print("A new tab was opened.")
    else:
        target_page = page
        print("Navigation occurred in the existing tab.")

    print("Final URL:", target_page.url)
    print("Page title:", target_page.title())

    target_page.screenshot(path="exit_history_final.png")

    return target_page






def select_role_for_all_activities(page):
    print("\nSelecting Role For All Activities...")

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

    print("Role option found:", role_option.count())

    # 4. Select role
    role_option.click()
    page.wait_for_timeout(1000)

    # 5. Verify selected role
    selected_role = dropdown.inner_text().strip()
    print("Selected role:", selected_role)

    if "role for all activities" not in selected_role.casefold():
        raise Exception("Role selection verification failed.")

    print("Role selection verified successfully.")

    # 6. Locate actual OK link
    ok_button = page.locator(
        "a.btn.btn-default"
    ).filter(
        has_text="OK"
    )

    ok_button.wait_for(state="visible", timeout=15000)

    print("OK link found:", ok_button.count())

    # 7. Click OK
    ok_button.click()

    print("OK clicked successfully.")

    # 8. Wait for page response
    page.wait_for_timeout(5000)

    print("Current URL:", page.url)

    # 9. Save screenshot
    page.screenshot(path="role_selection_completed.png")

    print("Role selection completed.")




def remove_resignation_date_filter(page):
    print("\nRemoving Resignation Date filter...")

    filter_chip = page.locator(
        ".chips-wrapper .chip"
    ).filter(has_text="Year : 2026")

    filter_chip.wait_for(state="visible", timeout=15000)
    print("Filter chip found.")

    remove_button = filter_chip.locator(
        "span.close-btn[title='Remove']"
    )

    if remove_button.count() != 1:
        raise Exception("Remove button not found uniquely.")

    # Get the actual X button coordinates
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

    print("Remove button coordinates:", coordinates)

    # Move mouse to the center of the X
    x = coordinates["x"] + coordinates["width"] / 2
    y = coordinates["y"] + coordinates["height"] / 2

    page.mouse.move(x, y)
    page.wait_for_timeout(1000)

    print("Mouse hovered over Remove button.")

    # Click at the exact X position
    page.mouse.click(x, y)

    print("Remove button clicked.")

    page.wait_for_timeout(2000)

    # Verify removal
    remaining_filter = page.locator(
        ".chips-wrapper .chip"
    ).filter(has_text="Year : 2026")

    if remaining_filter.count() == 0:
        print("Filter removed successfully.")
    else:
        raise Exception("Filter removal verification failed.")

    page.screenshot(path="filter_removed.png", full_page=True)

    # input("\nInspect the browser. Press ENTER when ready...")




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
        print("Page loader disappeared.")

    except PlaywrightTimeoutError:
        page.screenshot(
            path="loader_timeout.png",
            full_page=True
        )
        raise Exception(
            "PeopleStrong loader did not disappear."
        )


def search_employee(page, employee_code):

    print("\nSearching employee:", employee_code)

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

    print("Employee code entered:", employee_code)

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

    print("Search button clicked.")

    # Step 6: Wait for search results loading
    wait_for_page_loader(page)

    # Step 7: Capture results
    page.screenshot(
        path=f"employee_search_{employee_code}.png",
        full_page=True
    )

    print("Search completed:", employee_code)






def open_resignation_record(page, employee_code):
    print(f"\nOpening resignation record for: {employee_code}")

    # Find rows matching the employee code
    employee_rows = page.locator("tr").filter(
        has_text=employee_code
    )

    employee_rows.first.wait_for(
        state="visible",
        timeout=15000
    )

    row_count = employee_rows.count()

    print("Matching rows:", row_count)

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

    print("Selected first matching row.")
    print("Resignation Code:", resignation_code)

    # Open the selected record
    resignation_link.click()

    print("Resignation record opened.")

    page.wait_for_timeout(4000)

    print("Current URL:", page.url)

    page.screenshot(
        path=f"resignation_{employee_code}.png",
        full_page=True
    )








def click_close_resignation(page):
    print("\nOpening Close Resignation popup...")

    # Step 1: Open popup
    close_link = page.locator(
        "a.btn.btn-white"
    ).filter(
        has_text="Close Resignation"
    )

    close_link.wait_for(state="visible", timeout=15000)
    close_link.scroll_into_view_if_needed()
    close_link.click()

    print("Popup opened successfully.")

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
        raise Exception("Comment verification failed.")

    print("Comment entered successfully.")

    # Step 4: Screenshot
    page.screenshot(
        path="closing_reason_entered.png",
        full_page=True
    )

    # Step 5: Locate ONLY the popup Close anchor
    popup_close_button = page.locator(
        "a.btn.btn-white"
    ).filter(
        has_text="Close"
    ).filter(
        has_not_text="Close Resignation"
    )

    popup_close_button.wait_for(
        state="visible",
        timeout=10000
    )

    if popup_close_button.count() != 1:
        raise Exception("Popup Close control is not unique.")

    print("Correct popup CLOSE link found.")

    # Step 6: Dismiss popup
    popup_close_button.click()

    page.wait_for_timeout(1500)

    # Step 7: Verify popup is dismissed
    if popup_close_button.is_visible():
        raise Exception("Popup did not close.")

    print("Popup dismissed successfully.")
    print("CLOSE RESIGNATION was NOT submitted.")
    print("No resignation closure was performed.")



    # No click yet. Waiting for selector confirmation.


EMPLOYEE_CODES = [
    "MP10172334",
    "MP10169356",
    "MP10107650",
    "MP10133281",
    "MP10122350",
    "MP10163975",
    "MP10176663",
    "MP10145943",
    "MP10174192",
    "MP10161252",
    "MP10168832",
    "MP10171082",
    "MP10121725",
    "MP10154334",
    "MP10159236",
    "MP10164267",
    "MP10164973",
    "MP10169184",
    "MP10169626",
    "MP10170858",
    "MP10146878",
    "MP10153712",
    "MP10164222",
    "MP10135890"
]


def process_multiple_employees(page, employee_codes):
    results = []

    for index, employee_code in enumerate(employee_codes, start=1):

        print("\n" + "=" * 60)
        print(f"PROCESSING EMPLOYEE {index}/{len(employee_codes)}")
        print(f"EMPLOYEE CODE: {employee_code}")
        print("=" * 60)

        try:

            remove_resignation_date_filter(page)

            # Step 1: Search employee
            search_employee(page, employee_code)

            # Step 2: Open resignation record
            open_resignation_record(page, employee_code)

            # Step 3: Open Close Resignation and enter comment
            click_close_resignation(page)

            results.append({
                "employee_code": employee_code,
                "status": "COMMENT_ENTERED",
                "submitted": False
            })

            print(f"Employee {employee_code} processed.")

            # IMPORTANT:
            # The comment has not been submitted.
            # Review it before leaving this record.

            # Step 4: Return to employee list
            page.go_back(wait_until="domcontentloaded")
            page.wait_for_timeout(3000)

            # Verify search page is available
            page.locator(
                "#searchMobileOne"
            ).wait_for(
                state="visible",
                timeout=15000
            )

            print("Returned to Exit History successfully.")

        except Exception as error:

            print(f"ERROR processing {employee_code}: {error}")

            results.append({
                "employee_code": employee_code,
                "status": "FAILED",
                "submitted": False,
                "error": str(error)
            })

            page.screenshot(
                path=f"error_{employee_code}.png",
                full_page=True
            )

            # Recover Exit History page before next employee
            try:
                search_input = page.locator("#searchMobileOne")

                if not search_input.is_visible():
                    page.go_back(wait_until="domcontentloaded")
                    page.wait_for_timeout(3000)

                search_input.wait_for(
                    state="visible",
                    timeout=15000
                )

                print("Recovered Exit History page.")
                print("Continuing with the next employee.")

            except Exception as recovery_error:
                print(f"Page recovery failed: {recovery_error}")
                print("Stopping because the browser page is not ready.")
                break

    print("\n" + "=" * 60)
    print("EMPLOYEE PROCESSING SUMMARY")
    print("=" * 60)

    for result in results:
        print(result)

    return results


def main():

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

            print("Authentication verified. Starting navigation...")
            # STEP 2: Navigate to Exit History
            # final_url = open_exit_history(page)
            page.wait_for_timeout(3000)
            expand_sidebar(page)
            open_exit_menu(page)
            
            exit_history_page = click_view_exit_history(page)

            select_role_for_all_activities(exit_history_page)
            # remove_resignation_date_filter(exit_history_page)
            # input("\nFilter removed. Check the browser and press ENTER to continue...")

            # search_employee(exit_history_page, "MP10180017")
            # open_resignation_record(exit_history_page, "MP10180017")
            # click_close_resignation(exit_history_page)

            results = process_multiple_employees(
                exit_history_page,
                EMPLOYEE_CODES
            )





            print("\n==============================")
            print("AUTOMATION COMPLETED")
            print("==============================")
            # print("Exit History URL:", final_url)

            # STEP 3: Keep browser open
            input(
                "\nExit History is open. "
                "Press ENTER to close browser..."
            )

        except Exception as error:

            print("\nERROR:", error)

            page.screenshot(
                path="peoplestrong_error.png",
                full_page=True
            )

            input(
                "Inspect the browser and press ENTER to close..."
            )

        finally:
            browser.close()


if __name__ == "__main__":
    main()
