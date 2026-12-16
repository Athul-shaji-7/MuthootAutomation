
import os
import html
import logging
import win32com.client

from datetime import datetime

from db_history import (
    get_automation_email_data,
    setup_logger
)

from dotenv import load_dotenv
load_dotenv()

logger = setup_logger()




def create_automation_html(run_id, run_data, employee_data):
    """
    Generate an attractive HTML automation report.
    """

    run_status, run_remark, metadata, created_at = run_data

    metadata = metadata or {}

    extraction = metadata.get("extraction", {})
    filtering = metadata.get("filtering", {})

    success_count = sum(
        1 for employee in employee_data
        if employee[1] == "COMMENT_ENTERED"
    )

    failed_count = sum(
        1 for employee in employee_data
        if employee[1] == "FAILED"
    )

    total_processed = len(employee_data)

    # Failed employee rows
    failed_rows = ""

    for employee in employee_data:

        employee_code, status, remark, employee_created_at = employee

        if status == "FAILED":

            failed_rows += f"""
                <tr>
                    <td>{html.escape(str(employee_code or ""))}</td>
                    <td style="color:#dc2626;font-weight:bold;">
                        {html.escape(str(status or ""))}
                    </td>
                    <td>{html.escape(str(remark or ""))}</td>
                </tr>
            """

    if not failed_rows:
        failed_rows = """
            <tr>
                <td colspan="3"
                    style="text-align:center;color:#16a34a;">
                    No failed employee records.
                </td>
            </tr>
        """

    source_tables = metadata.get("source_tables", [])

    source_table_html = ", ".join(
        html.escape(str(table))
        for table in source_tables
    )

    return f"""
    <!DOCTYPE html>
    <html>
    <body style="
        margin:0;
        padding:20px;
        background:#f3f4f6;
        font-family:Arial,sans-serif;
    ">

    <div style="
        max-width:850px;
        margin:auto;
        background:#ffffff;
        border-radius:10px;
        overflow:hidden;
        border:1px solid #e5e7eb;
    ">

        <div style="
            background:#17365d;
            color:white;
            padding:25px;
        ">
            <h2 style="margin:0;">
                PeopleStrong Automation Report
            </h2>

            <p style="margin-bottom:0;">
                Resignation Processing Summary
            </p>
        </div>

        <div style="padding:25px;">

            <p>Hello Team,</p>

            <p>
                The PeopleStrong resignation automation execution
                report is provided below.
            </p>

            <p>
                <b>Run ID:</b> {html.escape(str(run_id))}
            </p>

            <p>
                <b>Execution Date:</b>
                {html.escape(str(created_at))}
            </p>

            <hr style="border:0;border-top:1px solid #e5e7eb;">

            <h3>Execution Summary</h3>

            <table width="100%" cellspacing="10">
                <tr>
                    <td style="
                        background:#eff6ff;
                        padding:18px;
                        text-align:center;
                        border-radius:8px;
                    ">
                        <h2 style="color:#2563eb;">
                            {total_processed}
                        </h2>
                        Total Processed
                    </td>

                    <td style="
                        background:#ecfdf5;
                        padding:18px;
                        text-align:center;
                        border-radius:8px;
                    ">
                        <h2 style="color:#16a34a;">
                            {success_count}
                        </h2>
                        Comments Entered
                    </td>

                    <td style="
                        background:#fef2f2;
                        padding:18px;
                        text-align:center;
                        border-radius:8px;
                    ">
                        <h2 style="color:#dc2626;">
                            {failed_count}
                        </h2>
                        Failed
                    </td>
                </tr>
            </table>

            <h3>Run Information</h3>

            <table width="100%" cellpadding="10"
                   cellspacing="0"
                   style="border-collapse:collapse;">

                <tr>
                    <td style="border:1px solid #ddd;">
                        Run Status
                    </td>
                    <td style="border:1px solid #ddd;">
                        <b>{html.escape(str(run_status))}</b>
                    </td>
                </tr>

                <tr>
                    <td style="border:1px solid #ddd;">
                        Resignation Employees
                    </td>
                    <td style="border:1px solid #ddd;">
                        {extraction.get("resignation_employees_from_master", 0)}
                    </td>
                </tr>

                <tr>
                    <td style="border:1px solid #ddd;">
                        FNF Records Fetched
                    </td>
                    <td style="border:1px solid #ddd;">
                        {extraction.get("fnf_records_fetched", 0)}
                    </td>
                </tr>

                <tr>
                    <td style="border:1px solid #ddd;">
                        Eligible Employees
                    </td>
                    <td style="border:1px solid #ddd;">
                        {filtering.get("eligible_employees", 0)}
                    </td>
                </tr>

                <tr>
                    <td style="border:1px solid #ddd;">
                        Cutoff Date
                    </td>
                    <td style="border:1px solid #ddd;">
                        {html.escape(str(filtering.get("cutoff_date", "N/A")))}
                    </td>
                </tr>

                <tr>
                    <td style="border:1px solid #ddd;">
                        Filter Condition
                    </td>
                    <td style="border:1px solid #ddd;">
                        {html.escape(str(filtering.get("filter_condition", "N/A")))}
                    </td>
                </tr>

                <tr>
                    <td style="border:1px solid #ddd;">
                        Source Tables
                    </td>
                    <td style="border:1px solid #ddd;">
                        {source_table_html}
                    </td>
                </tr>

            </table>

            <h3 style="margin-top:30px;">
                Failed Employee Details
            </h3>

            <table width="100%" cellpadding="10"
                   cellspacing="0"
                   style="border-collapse:collapse;">

                <tr style="background:#17365d;color:white;">
                    <th align="left">Employee Code</th>
                    <th align="left">Status</th>
                    <th align="left">Remarks</th>
                </tr>

                {failed_rows}

            </table>

            <div style="
                margin-top:25px;
                padding:15px;
                background:#fff7ed;
                border-left:4px solid #f59e0b;
            ">
                <b>Note:</b>
                COMMENT_ENTERED means the comment was entered
                successfully. It does not mean the claim was submitted.
            </div>

            <p style="margin-top:25px;">
                <b>Run Remarks:</b>
                {html.escape(str(run_remark or "N/A"))}
            </p>

        </div>

        <div style="
            background:#f9fafb;
            padding:18px;
            text-align:center;
            color:#6b7280;
            font-size:12px;
        ">
            This is an automated email from PeopleStrong Automation.
            Please do not reply.
        </div>

    </div>

    </body>
    </html>
    """


def send_outlook_email(run_id):
    """
    Send automation report using the logged-in Outlook desktop account.
    No email password required.
    """

    receiver_email = os.getenv("RECEIVER_EMAIL")
    sender_email = os.getenv("SENDER_EMAIL")

    if not receiver_email:
        raise ValueError("RECEIVER_EMAIL is missing in .env")

    logger.info(
        "Preparing Outlook email | Run ID: %s",
        run_id
    )

    # Fetch report data
    run_data, employee_data = get_automation_email_data(run_id)

    # Generate HTML
    html_body = create_automation_html(
        run_id,
        run_data,
        employee_data
    )

    try:

        outlook = win32com.client.Dispatch(
            "Outlook.Application"
        )

        mail = outlook.CreateItem(0)

        # Set sender account if configured
        if sender_email:

            sender_found = False

            for account in outlook.Session.Accounts:

                if account.SmtpAddress.lower() == sender_email.lower():

                    mail.SendUsingAccount = account
                    sender_found = True
                    break

            if not sender_found:
                raise ValueError(
                    f"Sender Outlook account not found: {sender_email}"
                )

        mail.To = receiver_email

        mail.Subject = (
            "PeopleStrong Resignation Automation Report | "
            f"{datetime.now():%d-%b-%Y}"
        )

        mail.HTMLBody = html_body

        # Send email
        mail.Send()

        logger.info(
            "Outlook email sent successfully | Run ID: %s | To: %s",
            run_id,
            receiver_email
        )

        return True

    except Exception:

        logger.exception(
            "Outlook email sending failed | Run ID: %s",
            run_id
        )

        raise
