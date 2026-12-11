from flask import Blueprint, render_template, request, redirect, url_for, flash
from datetime import date, datetime
from .models import Member, Attendance, Event, Finance, Visitor, User
from .decorators import login_required
from .extensions import db
from sqlalchemy import or_
import os
import re
from werkzeug.utils import secure_filename
from flask import current_app
from flask import send_file
from io import BytesIO
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image
)

from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors

main = Blueprint("main", __name__)

@main.route("/contributions")
@login_required
def contributions():
    till_number = current_app.config["MPESA_TILL_NUMBER"]

    return render_template(
        "contributions/index.html",
        till_number=till_number
    )


@main.route("/")
@login_required
def dashboard():

    total_members = Member.query.count()

    total_events = Event.query.count()

    total_attendance = Attendance.query.count()

    total_visitors = Visitor.query.count()

    pending_followups = Visitor.query.filter_by(
        follow_up_status="Pending"
    ).count()

    contacted_visitors = Visitor.query.filter_by(
        follow_up_status="Contacted"
    ).count()

    converted_visitors = Visitor.query.filter_by(
        follow_up_status="Converted"
    ).count()

    finance_records = Finance.query.all()

    income = sum(
        r.amount
        for r in finance_records
        if r.category == "Income"
    )

    expenses = sum(
        r.amount
        for r in finance_records
        if r.category == "Expense"
    )

    balance = income - expenses


    finance_data = {
        "income": income,
        "expenses": expenses
    }


    attendance_data = {

        "present": Attendance.query.filter_by(
            status="Present"
        ).count(),

        "absent": Attendance.query.filter_by(
            status="Absent"
        ).count()

    }
    member_data = {}

    members = Member.query.all()

    for member in members:

        month = member.date_joined.strftime("%B") if member.date_joined else "Unknown"

        if month in member_data:
            member_data[month] += 1
        else:
            member_data[month] = 1





    upcoming_events = Event.query.filter(
        Event.event_date >= date.today()
    ).order_by(
        Event.event_date.asc()
    ).limit(5).all()



    return render_template(
        "dashboard/index.html",
        total_members=total_members,
        total_events=total_events,
        total_attendance=total_attendance,
        total_visitors=total_visitors,
        pending_followups=pending_followups,
        contacted_visitors=contacted_visitors,
        converted_visitors=converted_visitors,
        balance=balance,
        upcoming_events=upcoming_events,
        finance_data=finance_data,
        attendance_data=attendance_data,
member_data=member_data
    )

@main.route("/members")
@login_required
def members():

    search = request.args.get("search", "").strip()

    department = request.args.get("department", "").strip()

    page = request.args.get("page", 1, type=int)


    query = Member.query


    if search:

        query = query.filter(
            or_(
                Member.full_name.ilike(f"%{search}%"),
                Member.phone.ilike(f"%{search}%"),
                Member.email.ilike(f"%{search}%"),
                Member.department.ilike(f"%{search}%")
            )
        )


    if department:

        query = query.filter(
            Member.department == department
        )


    members = query.order_by(
        Member.full_name.asc()
    ).paginate(
        page=page,
        per_page=10,
        error_out=False
    )


    total_members = Member.query.count()


    male_members = Member.query.filter_by(
        gender="Male"
    ).count()


    female_members = Member.query.filter_by(
        gender="Female"
    ).count()


    departments = db.session.query(
        Member.department
    ).distinct().count()


    department_list = db.session.query(
        Member.department
    ).distinct().all()


    return render_template(
        "members/index.html",
        members=members,
        search=search,
        department=department,
        department_list=department_list,
        total_members=total_members,
        male_members=male_members,
        female_members=female_members,
        departments=departments
    )
@main.route("/members/add", methods=["GET", "POST"])
@login_required
def add_member():

    if request.method == "POST":

        filename = None

        photo = request.files.get("photo")

        if photo and photo.filename:

            filename = secure_filename(photo.filename)

            upload_folder = os.path.join(
                current_app.root_path,
                "static",
                "uploads",
                "members"
            )

            os.makedirs(upload_folder, exist_ok=True)

            photo.save(os.path.join(upload_folder, filename))

        member = Member(
            full_name=request.form["full_name"],
            phone=request.form["phone"],
            email=request.form["email"],
            gender=request.form["gender"],
            department=request.form["department"],
            photo=filename
        )

        db.session.add(member)
        db.session.commit()

        return redirect(url_for("main.members"))

    return render_template("members/add.html")
@main.route("/members/edit/<int:id>", methods=["GET", "POST"])
@login_required
def edit_member(id):

    member = Member.query.get_or_404(id)
    finance_records = Finance.query.filter_by(
    member_id=id
).order_by(
    Finance.date.desc()
).all()

    if request.method == "POST":

        member.full_name = request.form["full_name"]
        member.phone = request.form["phone"]
        member.email = request.form["email"]
        member.gender = request.form["gender"]
        member.department = request.form["department"]

        photo = request.files.get("photo")

        if photo and photo.filename:

            filename = secure_filename(photo.filename)

            upload_folder = os.path.join(
                current_app.root_path,
                "static",
                "uploads",
                "members"
            )

            os.makedirs(upload_folder, exist_ok=True)

            # Delete old photo
            if member.photo:

                old_photo = os.path.join(
                    upload_folder,
                    member.photo
                )

                if os.path.exists(old_photo):
                    os.remove(old_photo)

            # Save new photo
            photo.save(
                os.path.join(upload_folder, filename)
            )

            # Update database
            member.photo = filename

        db.session.commit()

        return redirect(url_for("main.members"))

    return render_template(
        "members/edit.html",
        member=member
    )

@main.route("/members/delete/<int:id>")
@login_required
def delete_member(id):

    member = Member.query.get_or_404(id)


    # Delete member photo
    if member.photo:

        upload_folder = os.path.join(
            current_app.root_path,
            "static",
            "uploads",
            "members"
        )

        photo_path = os.path.join(
            upload_folder,
            member.photo
        )

        if os.path.exists(photo_path):
            os.remove(photo_path)


    # Delete member record
    db.session.delete(member)
    db.session.commit()


    return redirect(url_for("main.members"))
@main.route("/members/profile/<int:id>")
@login_required
def member_profile(id):

    member = Member.query.get_or_404(id)

    finance_records = Finance.query.filter_by(
        member_id=id
    ).order_by(
        Finance.date.desc()
    ).all()


    attendance_records = Attendance.query.filter_by(
        member_id=id
    ).all()


    total_attendance = len(attendance_records)


    present_count = Attendance.query.filter_by(
        member_id=id,
        status="Present"
    ).count()


    absent_count = Attendance.query.filter_by(
        member_id=id,
        status="Absent"
    ).count()


    attendance_percentage = 0

    if total_attendance > 0:

        attendance_percentage = round(
            (present_count / total_attendance) * 100
        )


    total_given = sum(
        record.amount
        for record in finance_records
        if record.category == "Income"
    )


    tithe_total = sum(
    record.amount
    for record in finance_records
    if "tithe" in record.description.lower()
)


    offering_total = sum(
    record.amount
    for record in finance_records
    if "offering" in record.description.lower()
)


    donation_total = sum(
    record.amount
    for record in finance_records
    if "donation" in record.description.lower()
)


    return render_template(
        "members/profile.html",
        member=member,
        attendance_records=attendance_records,
        total_attendance=total_attendance,
        present_count=present_count,
        absent_count=absent_count,
        attendance_percentage=attendance_percentage,
        finance_records=finance_records,
        total_given=total_given,
        tithe_total=tithe_total,
        offering_total=offering_total,
        donation_total=donation_total,
        today=date.today()
    )

@main.route("/members/profile/pdf/<int:id>")
@login_required
def member_profile_pdf(id):

    member = Member.query.get_or_404(id)

    attendance_records = Attendance.query.filter_by(
        member_id=id
    ).all()

    total_attendance = len(attendance_records)

    present_count = Attendance.query.filter_by(
        member_id=id,
        status="Present"
    ).count()

    attendance_percentage = 0

    if total_attendance > 0:
        attendance_percentage = round(
            (present_count / total_attendance) * 100
        )

    finance_records = Finance.query.filter_by(
        member_id=id
    ).all()

    total_given = sum(
        record.amount
        for record in finance_records
        if record.category == "Income"
    )

    tithe_total = sum(
        record.amount
        for record in finance_records
        if record.description
        and record.description.lower() == "tithe"
    )

    offering_total = sum(
        record.amount
        for record in finance_records
        if record.description
        and record.description.lower() == "offering"
    )

    donation_total = sum(
        record.amount
        for record in finance_records
        if record.description
        and record.description.lower() == "donation"
    )

    buffer = BytesIO()

    pdf = SimpleDocTemplate(buffer)

    styles = getSampleStyleSheet()
    content = []

    logo_path = os.path.join(
        current_app.root_path,
        "static",
        "images",
        "logo.png"
    )

    if os.path.exists(logo_path):
        logo = Image(
            logo_path,
            width=80,
            height=80
        )
        content.append(logo)

    content.append(Spacer(1, 10))

    content.append(
        Paragraph(
            "Faith Alive Church",
            styles["Title"]
        )
    )

    content.append(
        Paragraph(
            "Member Profile Report",
            styles["Heading2"]
        )
    )

    content.append(Spacer(1, 20))

    content.append(
        Paragraph(
            f"Name: {member.full_name}",
            styles["Normal"]
        )
    )

    content.append(
        Paragraph(
            f"Phone: {member.phone}",
            styles["Normal"]
        )
    )

    content.append(
        Paragraph(
            f"Email: {member.email}",
            styles["Normal"]
        )
    )

    content.append(
        Paragraph(
            f"Department: {member.department}",
            styles["Normal"]
        )
    )

    content.append(Spacer(1, 20))

    summary_data = [
        ["Attendance", "Value"],
        ["Total Records", str(total_attendance)],
        ["Present", str(present_count)],
        ["Attendance Rate", f"{attendance_percentage}%"],
        ["", ""],
        ["Giving", "Amount"],
        ["Total Giving", f"KSh {total_given:,.2f}"],
        ["Tithes", f"KSh {tithe_total:,.2f}"],
        ["Offerings", f"KSh {offering_total:,.2f}"],
        ["Donations", f"KSh {donation_total:,.2f}"],
    ]

    summary_table = Table(summary_data, colWidths=[220, 180])

    summary_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0,0), (1,0), colors.darkblue),
            ("TEXTCOLOR", (0,0), (1,0), colors.white),
            ("BACKGROUND", (0,5), (1,5), colors.darkblue),
            ("TEXTCOLOR", (0,5), (1,5), colors.white),
            ("GRID", (0,0), (-1,-1), 1, colors.grey),
            ("BACKGROUND", (0,1), (-1,-1), colors.beige),
            ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
            ("FONTNAME", (0,5), (-1,5), "Helvetica-Bold"),
            ("BOTTOMPADDING", (0,0), (-1,0), 10),
            ("BOTTOMPADDING", (0,5), (-1,5), 10),
            ("ALIGN", (1,0), (1,-1), "RIGHT"),
        ])
    )

    content.append(summary_table)
    content.append(Spacer(1, 20))

    content.append(
        Paragraph(
            "Giving History",
            styles["Heading2"]
        )
    )

    content.append(Spacer(1, 10))

    giving_data = [
        ["Date", "Category", "Amount", "Description"]
    ]

    for record in finance_records:
        giving_data.append([
            str(record.date),
            record.category,
            f"KSh {record.amount:,.2f}",
            record.description or ""
        ])

    if len(giving_data) == 1:
        giving_data.append([
            "-",
            "-",
            "-",
            "No giving records found"
        ])

    giving_table = Table(
        giving_data,
        colWidths=[80, 90, 100, 180]
    )

    giving_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0,0), (-1,0), colors.darkblue),
            ("TEXTCOLOR", (0,0), (-1,0), colors.white),
            ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
            ("GRID", (0,0), (-1,-1), 1, colors.grey),
            ("BACKGROUND", (0,1), (-1,-1), colors.whitesmoke),
            ("BOTTOMPADDING", (0,0), (-1,0), 10),
            ("ALIGN", (2,1), (2,-1), "RIGHT"),
        ])
    )

    content.append(giving_table)

    content.append(Spacer(1, 30))

    signature_data = [
        ["____________________", "", "____________________"],
        ["Pastor", "", "Church Secretary"]
    ]

    signature_table = Table(
        signature_data,
        colWidths=[180, 80, 180]
    )

    signature_table.setStyle(
        TableStyle([
        ("ALIGN", (0,0), (-1,-1), "CENTER"),
        ("FONTNAME", (0,1), (-1,-1), "Helvetica-Bold"),
        ("TOPPADDING", (0,0), (-1,-1), 10),
    ])
    )

    content.append(signature_table)

    content.append(Spacer(1, 20))

    content.append(
        Paragraph(
        f"Generated on: {date.today().strftime('%d %B %Y')}",
        styles["Normal"]
    )
    )

    content.append(
        Paragraph(
        "Generated by Faith Alive Church Management System",
        styles["Italic"]
    )
    )
    pdf.build(content)

    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"{member.full_name}_profile.pdf",
        mimetype="application/pdf"
    )
@main.route("/attendance")
@login_required
def attendance():

    occasion = request.args.get("occasion", "").strip()
    attendance_date = request.args.get("date", "").strip()

    query = Attendance.query

    # Filter by occasion
    if occasion:
        query = query.filter(
            Attendance.occasion == occasion
        )

    # Filter by date
    if attendance_date:
        try:
            attendance_date_obj = datetime.strptime(
                attendance_date,
                "%Y-%m-%d"
            ).date()

            query = query.filter(
                Attendance.date == attendance_date_obj
            )

        except ValueError:
            pass

    records = query.order_by(
        Attendance.date.desc()
    ).all()

    # Statistics based on filtered records
    total = len(records)

    present = sum(
        1
        for record in records
        if record.status == "Present"
    )

    absent = sum(
        1
        for record in records
        if record.status == "Absent"
    )

    percentage = (
        round((present / total) * 100, 1)
        if total > 0
        else 0
    )

    return render_template(
        "attendance/index.html",
        records=records,
        total=total,
        present=present,
        absent=absent,
        percentage=percentage,
        occasion=occasion,
        attendance_date=attendance_date
    )

@main.route("/attendance/report")
@login_required
def attendance_report():

    occasion = request.args.get("occasion", "").strip()
    attendance_date = request.args.get("date", "").strip()

    query = Attendance.query

    # Filter by occasion
    if occasion:
        query = query.filter(
            Attendance.occasion == occasion
        )

    # Filter by date
    if attendance_date:
        try:
            attendance_date_obj = datetime.strptime(
                attendance_date,
                "%Y-%m-%d"
            ).date()

            query = query.filter(
                Attendance.date == attendance_date_obj
            )

        except ValueError:
            pass

    records = query.order_by(
        Attendance.date.asc(),
        Attendance.member_id.asc()
    ).all()

    total = len(records)

    present = sum(
        1
        for record in records
        if record.status == "Present"
    )

    absent = sum(
        1
        for record in records
        if record.status == "Absent"
    )

    percentage = (
        round((present / total) * 100, 1)
        if total > 0
        else 0
    )

    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=(595.27, 841.89),
        rightMargin=40,
        leftMargin=40,
        topMargin=40,
        bottomMargin=40
    )

    styles = getSampleStyleSheet()

    story = []

    # Church logo
    logo_path = os.path.join(
        current_app.root_path,
        "static",
        "images",
        "logo.png"
    )

    if os.path.exists(logo_path):

        logo = Image(
            logo_path,
            width=80,
            height=80
        )

        story.append(logo)

    story.append(
        Paragraph(
            "FAITH ALIVE CHURCH",
            styles["Title"]
        )
    )

    story.append(
        Paragraph(
            "Attendance Report",
            styles["Heading2"]
        )
    )

    story.append(Spacer(1, 12))

    story.append(
        Paragraph(
            "Attendance Report",
            styles["Heading2"]
        )
    )

    story.append(Spacer(1, 12))

    # Report details
    report_occasion = occasion if occasion else "All Occasions"
    report_date = attendance_date if attendance_date else "All Dates"

    story.append(
        Paragraph(
            f"<b>Service / Occasion:</b> {report_occasion}",
            styles["Normal"]
        )
    )

    story.append(
        Paragraph(
            f"<b>Date:</b> {report_date}",
            styles["Normal"]
        )
    )

    story.append(Spacer(1, 15))

    # Summary
    summary_data = [
        ["Total Records", "Present", "Absent", "Attendance Rate"],
        [
            str(total),
            str(present),
            str(absent),
            f"{percentage}%"
        ]
    ]

    summary_table = Table(
        summary_data,
        colWidths=[120, 120, 120, 120]
    )

    summary_table.setStyle(
    TableStyle([

        # Header
        (
            "BACKGROUND",
            (0, 0),
            (-1, 0),
            colors.HexColor("#0B2E5B")
        ),

        (
            "TEXTCOLOR",
            (0, 0),
            (-1, 0),
            colors.white
        ),

        (
            "FONTNAME",
            (0, 0),
            (-1, 0),
            "Helvetica-Bold"
        ),

        # Summary values
        (
            "BACKGROUND",
            (0, 1),
            (-1, 1),
            colors.HexColor("#FEE65B")
        ),

        (
            "TEXTCOLOR",
            (0, 1),
            (-1, 1),
            colors.black
        ),

        (
            "FONTNAME",
            (0, 1),
            (-1, 1),
            "Helvetica-Bold"
        ),

        # Alignment
        (
            "ALIGN",
            (0, 0),
            (-1, -1),
            "CENTER"
        ),

        # Text size
        (
            "FONTSIZE",
            (0, 0),
            (-1, -1),
            9
        ),

        # Borders
        (
            "GRID",
            (0, 0),
            (-1, -1),
            0.5,
            colors.HexColor("#1D5B97")
        ),

        # Spacing
        (
            "PADDING",
            (0, 0),
            (-1, -1),
            8
        ),

    ])
)

    story.append(summary_table)

    story.append(Spacer(1, 20))

    # Attendance records
    table_data = [
        ["No.", "Member", "Occasion", "Date", "Status"]
    ]

    for index, record in enumerate(records, start=1):

        table_data.append([
            str(index),
            record.member.full_name,
            record.occasion,
            str(record.date),
            record.status
        ])

    attendance_table = Table(
        table_data,
        repeatRows=1,
        colWidths=[35, 145, 145, 80, 70]
    )

    attendance_table.setStyle(
        TableStyle([

            # Table header
            (
                "BACKGROUND",
                (0, 0),
                (-1, 0),
                colors.HexColor("#1D5B97")
            ),

            (
                "TEXTCOLOR",
                (0, 0),
                (-1, 0),
                colors.white
            ),

            (
                "FONTNAME",
                (0, 0),
                (-1, 0),
                "Helvetica-Bold"
            ),

            # General table styling
            (
                "FONTSIZE",
                (0, 0),
                (-1, -1),
                8
            ),

            (
                "GRID",
                (0, 0),
                (-1, -1),
                0.5,
                colors.grey
            ),

            (
                "ALIGN",
                (0, 0),
                (0, -1),
                "CENTER"
            ),

            (
                "ALIGN",
                (3, 1),
                (4, -1),
                "CENTER"
            ),

            (
                "PADDING",
                (0, 0),
                (-1, -1),
                6
            ),

            # Present status
            (
                "BACKGROUND",
                (4, 1),
                (4, -1),
                colors.HexColor("#4DA3E2")
            ),

            (
                "TEXTCOLOR",
                (4, 1),
                (4, -1),
                colors.white
            ),

        ])
    )

    # Highlight absent records
    for row_index, record in enumerate(records, start=1):

        if record.status == "Absent":

            attendance_table.setStyle(
                TableStyle([
                    (
                        "BACKGROUND",
                        (4, row_index),
                        (4, row_index),
                        colors.HexColor("#EE1200")
                    ),

                    (
                        "TEXTCOLOR",
                        (4, row_index),
                        (4, row_index),
                        colors.white
                    )
                ])
            )

    story.append(attendance_table)

    # Report footer
    story.append(Spacer(1, 25))

    generated_date = datetime.now().strftime(
        "%d %B %Y, %I:%M %p"
    )

    story.append(
        Paragraph(
            f"Report generated on {generated_date}",
            styles["Normal"]
        )
    )

    story.append(
        Paragraph(
            "Faith Alive Church — Attendance Management System",
            styles["Normal"]
        )
    )

    document.build(story)

    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name="attendance_report.pdf",
        mimetype="application/pdf"
    )

@main.route("/attendance/add", methods=["GET", "POST"])
@login_required
def add_attendance():

    members = Member.query.order_by(
        Member.full_name.asc()
    ).all()

    if request.method == "POST":

        member_id = request.form["member_id"]
        attendance_date = date.today()
        occasion = request.form["occasion"]
        status = request.form["status"]

        # Check for duplicate attendance
        existing_record = Attendance.query.filter_by(
            member_id=member_id,
            date=attendance_date,
            occasion=occasion
        ).first()

        if existing_record:

            flash(
                "Attendance for this member has already been "
                "recorded for this service and date.",
                "warning"
            )

            return redirect(
                url_for("main.attendance")
            )

        attendance = Attendance(
            member_id=member_id,
            date=attendance_date,
            occasion=occasion,
            status=status
        )

        db.session.add(attendance)
        db.session.commit()

        return redirect(
            url_for("main.attendance")
        )

    return render_template(
        "attendance/add.html",
        members=members
    )

@main.route("/events")
@login_required
def events():

    all_events = Event.query.order_by(
        Event.event_date.asc()
    ).all()

    return render_template(
        "events/index.html",
        events=all_events
    )


@main.route("/events/add", methods=["GET", "POST"])
@login_required
def add_event():

    if request.method == "POST":

        event = Event(
            title=request.form["title"],
            description=request.form["description"],
            event_date=request.form["event_date"]
        )

        db.session.add(event)
        db.session.commit()

        return redirect(url_for("main.events"))

    return render_template("events/add.html")
@main.route("/events/edit/<int:id>", methods=["GET", "POST"])
@login_required
def edit_event(id):

    event = Event.query.get_or_404(id)

    if request.method == "POST":

        event.title = request.form["title"]
        event.description = request.form["description"]
        event.event_date = request.form["event_date"]

        db.session.commit()

        return redirect(url_for("main.events"))

    return render_template(
        "events/edit.html",
        event=event
    )


@main.route("/events/delete/<int:id>")
@login_required
def delete_event(id):

    event = Event.query.get_or_404(id)

    db.session.delete(event)
    db.session.commit()

    return redirect(url_for("main.events"))
@main.route("/finance")
@login_required
def finance():

    category = request.args.get("category", "").strip()
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()

    query = Finance.query


    # Category Filter
    if category:

        query = query.filter(
            Finance.category == category
        )


    # Start Date Filter
    if start_date:

        try:

            start_date_obj = datetime.strptime(
                start_date,
                "%Y-%m-%d"
            ).date()

            query = query.filter(
                Finance.date >= start_date_obj
            )

        except ValueError:

            pass


    # End Date Filter
    if end_date:

        try:

            end_date_obj = datetime.strptime(
                end_date,
                "%Y-%m-%d"
            ).date()

            query = query.filter(
                Finance.date <= end_date_obj
            )

        except ValueError:

            pass


    # Get filtered records
    records = query.order_by(
        Finance.date.desc()
    ).all()


    # Calculate totals from filtered records
    income = sum(
        record.amount
        for record in records
        if record.category == "Income"
    )


    expenses = sum(
        record.amount
        for record in records
        if record.category == "Expense"
    )


    balance = income - expenses


    # Record counts
    total_records = len(records)


    income_records = sum(
        1
        for record in records
        if record.category == "Income"
    )


    expense_records = sum(
        1
        for record in records
        if record.category == "Expense"
    )


    finance_summary = {

        "total_records": total_records,

        "income_records": income_records,

        "expense_records": expense_records

    }


    return render_template(

        "finance/index.html",

        records=records,

        income=income,

        expenses=expenses,

        balance=balance,

        finance_summary=finance_summary,

        category=category,

        start_date=start_date,

        end_date=end_date

    )

@main.route("/finance/add", methods=["GET", "POST"])
@login_required
def add_finance():

    members = Member.query.order_by(
        Member.full_name.asc()
    ).all()

    if request.method == "POST":

        member_id = request.form.get("member_id")

        if member_id == "":
            member_id = None

        record = Finance(
            member_id=member_id,
            category=request.form["category"],
            amount=request.form["amount"],
            description=request.form["description"],
            date=date.today()
        )

        db.session.add(record)
        db.session.commit()

        return redirect(url_for("main.finance"))

    return render_template(
        "finance/add.html",
        members=members
    )

@main.route("/contributions/record", methods=["GET", "POST"])
@login_required
def record_contribution():

    members = Member.query.order_by(
        Member.full_name.asc()
    ).all()

    if request.method == "POST":

        member_id = request.form.get("member_id") or None

        category = request.form.get("category")
        amount = request.form.get("amount")
        transaction_code = request.form.get("transaction_code")
        contributor_name = request.form.get("contributor_name")

        description = (
            f"Contributor: {contributor_name}. "
            f"Giving Category: {category}. "
            f"M-Pesa Transaction Code: {transaction_code}"
        )

        record = Finance(
            member_id=member_id,
            category="Income",
            amount=float(amount),
            description=description,
            date=date.today()
        )

        db.session.add(record)
        db.session.commit()

        return redirect(url_for("main.finance"))

    return render_template(
        "contributions/record.html",
        members=members
    )
@main.route("/finance/edit/<int:id>", methods=["GET", "POST"])
@login_required
def edit_finance(id):

    record = Finance.query.get_or_404(id)

    if request.method == "POST":

        record.category = request.form["category"]
        record.amount = request.form["amount"]
        record.description = request.form["description"]

        db.session.commit()

        return redirect(url_for("main.finance"))

    return render_template(
        "finance/edit.html",
        record=record
    )


@main.route("/finance/delete/<int:id>")
@login_required
def delete_finance(id):

    record = Finance.query.get_or_404(id)

    db.session.delete(record)
    db.session.commit()

    return redirect(url_for("main.finance"))

# ==============================
# VISITORS
# ==============================

@main.route("/visitors")
@login_required
def visitors():

    search = request.args.get("search", "").strip()
    status = request.args.get("status", "").strip()

    query = Visitor.query

    if search:
        query = query.filter(
            or_(
                Visitor.full_name.ilike(f"%{search}%"),
                Visitor.phone.ilike(f"%{search}%"),
                Visitor.email.ilike(f"%{search}%")
            )
        )

    if status:
        query = query.filter(
            Visitor.follow_up_status == status
        )

    visitors = query.order_by(
        Visitor.date_of_visit.desc()
    ).all()

    total_visitors = Visitor.query.count()

    pending_followups = Visitor.query.filter_by(
        follow_up_status="Pending"
    ).count()

    contacted_visitors = Visitor.query.filter_by(
        follow_up_status="Contacted"
    ).count()

    converted_visitors = Visitor.query.filter_by(
        follow_up_status="Converted"
    ).count()

    return render_template(
        "visitors/index.html",
        visitors=visitors,
        search=search,
        status=status,
        total_visitors=total_visitors,
        pending_followups=pending_followups,
        contacted_visitors=contacted_visitors,
        converted_visitors=converted_visitors
    )


@main.route("/visitors/add", methods=["GET", "POST"])
@login_required
def add_visitor():

    if request.method == "POST":

        visitor = Visitor(
            full_name=request.form["full_name"],
            phone=request.form.get("phone"),
            email=request.form.get("email"),
            address=request.form.get("address"),
            date_of_visit=request.form.get("date_of_visit") or date.today(),
            invited_by=request.form.get("invited_by"),
            follow_up_status=request.form.get(
                "follow_up_status",
                "Pending"
            ),
            notes=request.form.get("notes")
        )

        db.session.add(visitor)
        db.session.commit()

        return redirect(url_for("main.visitors"))

    return render_template(
    "visitors/add.html",
    today=date.today()
)


@main.route("/visitors/edit/<int:id>", methods=["GET", "POST"])
@login_required
def edit_visitor(id):

    visitor = Visitor.query.get_or_404(id)

    if request.method == "POST":

        visitor.full_name = request.form["full_name"]
        visitor.phone = request.form.get("phone")
        visitor.email = request.form.get("email")
        visitor.address = request.form.get("address")
        visitor.date_of_visit = (
            request.form.get("date_of_visit")
            or visitor.date_of_visit
        )
        visitor.invited_by = request.form.get("invited_by")
        visitor.follow_up_status = request.form.get(
            "follow_up_status",
            "Pending"
        )
        visitor.notes = request.form.get("notes")

        db.session.commit()

        return redirect(url_for("main.visitors"))

    return render_template(
        "visitors/edit.html",
        visitor=visitor
    )


@main.route("/visitors/delete/<int:id>")
@login_required
def delete_visitor(id):

    visitor = Visitor.query.get_or_404(id)

    db.session.delete(visitor)
    db.session.commit()

    return redirect(url_for("main.visitors"))

@main.route("/admin/profile", methods=["GET", "POST"])
@login_required
def admin_profile():

    from flask import session

    # Get the currently logged-in admin
    user_id = session.get("user_id")

    user = User.query.get_or_404(user_id)

    if request.method == "POST":

        photo = request.files.get("photo")

        if photo and photo.filename:

            filename = secure_filename(photo.filename)

            upload_folder = os.path.join(
                current_app.root_path,
                "static",
                "uploads",
                "admin"
            )

            os.makedirs(
                upload_folder,
                exist_ok=True
            )

            photo.save(
                os.path.join(
                    upload_folder,
                    filename
                )
            )

            user.photo = filename

            db.session.commit()

            flash(
                "Admin profile photo updated successfully.",
                "success"
            )

            return redirect(
                url_for("main.admin_profile")
            )

    return render_template(
        "admin/profile.html",
        user=user
    )


@main.route("/admin/profile/remove-photo", methods=["POST"])
@login_required
def remove_admin_photo():

    from flask import session

    user_id = session.get("user_id")

    user = User.query.get_or_404(user_id)

    # Delete the physical photo file
    if user.photo:

        upload_folder = os.path.join(
            current_app.root_path,
            "static",
            "uploads",
            "admin"
        )

        photo_path = os.path.join(
            upload_folder,
            user.photo
        )

        if os.path.isfile(photo_path):
            os.remove(photo_path)

    # Remove photo reference from database
    user.photo = None
    
    db.session.commit()
    

    flash(
        "Admin profile photo removed successfully.",
        "success"
    )

    return redirect(
        url_for("main.admin_profile")
    )

@main.route("/admin/profile/change-password", methods=["POST"])
@login_required
def change_admin_password():

    from flask import session

    user_id = session.get("user_id")

    user = User.query.get_or_404(user_id)

    current_password = request.form.get("current_password")
    new_password = request.form.get("new_password")
    confirm_password = request.form.get("confirm_password")

    # Check current password
    if not user.check_password(current_password):

        flash(
            "Your current password is incorrect.",
            "danger"
        )

        return redirect(
            url_for("main.admin_profile")
        )

    # Check that new passwords match
    if new_password != confirm_password:

        flash(
            "The new passwords do not match.",
            "warning"
        )

        return redirect(
            url_for("main.admin_profile")
        )

    # Check minimum password length
    if len(new_password) < 8:

        flash(
            "New password must be at least 8 characters long.",
            "warning"
        )

        return redirect(
            url_for("main.admin_profile")
        )

    # Check for at least one uppercase letter
    if not re.search(r"[A-Z]", new_password):

        flash(
            "New password must contain at least one uppercase letter.",
            "warning"
        )

        return redirect(
            url_for("main.admin_profile")
        )

    # Check for at least one lowercase letter
    if not re.search(r"[a-z]", new_password):

        flash(
        "New password must contain at least one lowercase letter.",
        "warning"
        )

        return redirect(
        url_for("main.admin_profile")
        )
    # Check for at least one number
    if not re.search(r"[0-9]", new_password):

        flash(
        "New password must contain at least one number.",
        "warning"
        )

        return redirect(
        url_for("main.admin_profile")
        )

    # Check for at least one special character
    if not re.search(r"[^A-Za-z0-9]", new_password):

        flash(
        "New password must contain at least one special character.",
        "warning"
        )

        return redirect(
        url_for("main.admin_profile")
        )
    # Update password
    user.set_password(new_password)

    db.session.commit()

    flash(
        "Your password has been changed successfully.",
        "success"
    )

    return redirect(
        url_for("main.admin_profile")
    )