import os
import io
import uuid
from datetime import datetime
from flask import Flask, render_template, request, jsonify, send_file
from PIL import Image
from dotenv import load_dotenv
from supabase import create_client, Client

# ReportLab Imports
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Image as RLImage, Table, TableStyle, HRFlowable, KeepTogether
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.pdfgen import canvas

load_dotenv()

app = Flask(__name__)

# Supabase Client Setup
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError("Missing SUPABASE_URL or SUPABASE_KEY environment variables.")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

ALLOWED_EXTENSIONS = {'jpg', 'jpeg', 'png'}
MAX_FILE_SIZE_MB = 5

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def calculate_age(dob_str):
    if not dob_str:
        return 0
    try:
        dob = datetime.strptime(dob_str, '%Y-%m-%d')
        today = datetime.today()
        return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
    except ValueError:
        return 0

class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#4A5568"))
        if self._pageNumber > 1:
            self.drawString(36, 762, "OFFICIAL RECORD - PRISONER REGISTRATION DOSSIER")
            self.setStrokeColor(colors.HexColor("#CBD5E0"))
            self.setLineWidth(0.5)
            self.line(36, 756, 576, 756)
        
        footer_text = f"CONFIDENTIAL & RESTRICTED  |  Page {self._pageNumber} of {page_count}"
        self.drawRightString(576, 20, footer_text)
        self.drawString(36, 20, "Department of Correctional Services - Official Record")
        self.setStrokeColor(colors.HexColor("#E2E8F0"))
        self.setLineWidth(0.5)
        self.line(36, 32, 576, 32)
        self.restoreState()


def create_prisoner_pdf_bytes(record, photo_bytes):
    """Generates PDF directly in memory using BytesIO (Vercel serverless friendly)."""
    pdf_buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        pdf_buffer,
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=45
    )

    styles = getSampleStyleSheet()
    PRIMARY = colors.HexColor("#0F2942")
    SECONDARY = colors.HexColor("#1A365D")
    NEUTRAL_DARK = colors.HexColor("#2D3748")
    BG_LIGHT = colors.HexColor("#F7FAFC")
    BORDER_COLOR = colors.HexColor("#CBD5E0")

    styles.add(ParagraphStyle('GovHeader', fontName='Helvetica-Bold', fontSize=15, leading=19, textColor=PRIMARY))
    styles.add(ParagraphStyle('GovSubHeader', fontName='Helvetica-Bold', fontSize=10, leading=13, textColor=SECONDARY))
    styles.add(ParagraphStyle('SectionHeader', fontName='Helvetica-Bold', fontSize=11, leading=14, textColor=PRIMARY, spaceBefore=8, spaceAfter=4))
    styles.add(ParagraphStyle('LabelText', fontName='Helvetica-Bold', fontSize=8.5, leading=11, textColor=PRIMARY))
    styles.add(ParagraphStyle('ValueText', fontName='Helvetica', fontSize=8.5, leading=11, textColor=NEUTRAL_DARK))

    story = []

    # Header
    header_data = [
        [
            Paragraph("DEPARTMENT OF CORRECTIONAL SERVICES<br/><font size=10 color='#1A365D'>PRISONER ADMISSION & REHABILITATION DOSSIER</font>", styles['GovHeader']),
            Paragraph(f"<b>DOSSIER NO:</b> {record['prison_number']}<br/><b>DATE:</b> {record['declaration_date']}", styles['GovSubHeader'])
        ]
    ]
    header_table = Table(header_data, colWidths=[360, 180])
    header_table.setStyle(TableStyle([('VALIGN', (0,0), (-1,-1), 'MIDDLE'), ('ALIGN', (1,0), (1,0), 'RIGHT')]))
    story.append(header_table)
    story.append(HRFlowable(width="100%", thickness=2, color=PRIMARY, spaceBefore=2, spaceAfter=8))

    # Photo & Personal Info
    photo_element = Paragraph("<i>No Image</i>", styles['ValueText'])
    if photo_bytes:
        try:
            photo_stream = io.BytesIO(photo_bytes)
            with Image.open(photo_stream) as img:
                img = img.convert('RGB')
                aspect = img.height / float(img.width)
                target_w = 100
                target_h = int(target_w * aspect)
                if target_h > 125:
                    target_h = 125
                    target_w = int(target_h / aspect)
            photo_stream.seek(0)
            photo_element = RLImage(photo_stream, width=target_w, height=target_h)
        except Exception as e:
            photo_element = Paragraph("<i>Photo Error</i>", styles['ValueText'])

    personal_details_data = [
        [Paragraph("Full Name:", styles['LabelText']), Paragraph(f"{record.get('first_name','')} {record.get('middle_name','')} {record.get('last_name','')}", styles['ValueText'])],
        [Paragraph("Gender:", styles['LabelText']), Paragraph(record.get('gender','-'), styles['ValueText'])],
        [Paragraph("Date of Birth / Age:", styles['LabelText']), Paragraph(f"{record.get('date_of_birth','-')} ({record.get('age','-')} Yrs)", styles['ValueText'])],
        [Paragraph("Nationality:", styles['LabelText']), Paragraph(record.get('nationality','-'), styles['ValueText'])],
        [Paragraph("Religion:", styles['LabelText']), Paragraph(record.get('religion','-'), styles['ValueText'])],
        [Paragraph("Marital Status:", styles['LabelText']), Paragraph(record.get('marital_status','-'), styles['ValueText'])],
        [Paragraph("Languages Known:", styles['LabelText']), Paragraph(", ".join(record.get('languages') or []) or "None", styles['ValueText'])],
    ]
    
    details_table = Table(personal_details_data, colWidths=[110, 290])
    details_table.setStyle(TableStyle([('VALIGN', (0,0), (-1,-1), 'MIDDLE'), ('BACKGROUND', (0,0), (-1,-1), BG_LIGHT)]))

    id_card_table = Table([[details_table, photo_element]], colWidths=[410, 130])
    id_card_table.setStyle(TableStyle([('VALIGN', (0,0), (-1,-1), 'TOP'), ('ALIGN', (1,0), (1,0), 'CENTER'), ('BOX', (0,0), (-1,-1), 1, BORDER_COLOR), ('PADDING', (0,0), (-1,-1), 6)]))
    story.append(id_card_table)

    def make_section_table(title, data, col_widths):
        rows = [[Paragraph(str(item), styles['LabelText'] if idx % 2 == 0 else styles['ValueText']) for idx, item in enumerate(row)] for row in data]
        t = Table(rows, colWidths=col_widths)
        t.setStyle(TableStyle([
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
            ('GRID', (0,0), (-1,-1), 0.5, BORDER_COLOR),
            ('BACKGROUND', (0,0), (0,-1), BG_LIGHT),
            ('BACKGROUND', (2,0), (2,-1), BG_LIGHT) if len(col_widths) >= 4 else ('NOP', (0,0), (0,0)),
            ('TOPPADDING', (0,0), (-1,-1), 3),
            ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ]))
        return KeepTogether([
            Paragraph(f"<b>{title.upper()}</b>", styles['SectionHeader']),
            HRFlowable(width="100%", thickness=1, color=SECONDARY, spaceBefore=1, spaceAfter=4),
            t, Spacer(1, 6)
        ])

    story.append(make_section_table("Contact Information", [
        ["Mobile Number:", record.get('mobile_number') or "N/A", "Email Address:", record.get('email') or "N/A"],
        ["Permanent Address:", record.get('permanent_address','-'), "City / State:", f"{record.get('city','-')}, {record.get('state','-')}"],
        ["PIN Code:", record.get('pin_code','-'), "Country:", record.get('country','-')]
    ], [100, 170, 90, 180]))

    story.append(make_section_table("Family & Next of Kin Details", [
        ["Relative Name:", record.get('relative_name','-'), "Relationship:", record.get('relationship','-')],
        ["Primary Contact:", record.get('relative_contact','-'), "Alt Contact:", record.get('relative_alt_contact') or "N/A"],
        ["Relative Address:", record.get('relative_address','-'), "Email:", record.get('relative_email') or "N/A"]
    ], [100, 170, 90, 180]))

    story.append(make_section_table("Legal & Conviction Details", [
        ["Crime Classification:", record.get('crime_classification','-'), "FIR Number:", record.get('fir_number') or "N/A"],
        ["Case Number:", record.get('case_number','-'), "Court Name:", record.get('court_name','-')],
        ["Sentence Duration:", record.get('sentence_duration','-'), "Date of Admission:", record.get('date_of_admission','-')],
        ["Crime Description:", record.get('crime_description','-'), "", ""]
    ], [110, 160, 100, 170]))

    story.append(make_section_table("Educational & Vocational Background", [
        ["Highest Qualification:", record.get('highest_qualification','-'), "Can Read/Write:", record.get('can_read_write','-')],
        ["Previous Occupation:", record.get('previous_occupation','-'), "Vocational Skills:", ", ".join(record.get('skills') or []) or "None Listed"]
    ], [120, 150, 100, 170]))

    story.append(make_section_table("Medical Assessment Record", [
        ["Blood Group:", record.get('blood_group','-'), "Disabilities:", record.get('disabilities') or "None"],
        ["Existing Diseases:", record.get('existing_diseases') or "None", "Allergies:", record.get('allergies') or "None"],
        ["Current Medications:", record.get('current_medications') or "None", "Emergency Notes:", record.get('emergency_notes') or "None"]
    ], [110, 160, 100, 170]))

    rehab_str = ", ".join(record.get('rehabilitation_interests') or []) or "None Selected"
    story.append(make_section_table("Rehabilitation & Goals", [
        ["Rehab Interests:", rehab_str],
        ["Post-Release Goals:", record.get('personal_goals') or "None stated"]
    ], [120, 420]))

    decl_data = [[
        Paragraph("<b>Declaration:</b> I declare that the information provided is true to the best of my knowledge.", styles['ValueText']),
        Paragraph(f"<b>Digitally Signed By:</b><br/><i>{record.get('typed_signature','')}</i><br/><font size=7 color='#718096'>Recorded on {record.get('declaration_date','')}</font>", styles['ValueText'])
    ]]
    decl_table = Table(decl_data, colWidths=[360, 180])
    decl_table.setStyle(TableStyle([('VALIGN', (0,0), (-1,-1), 'MIDDLE'), ('BOX', (0,0), (-1,-1), 1, PRIMARY), ('PADDING', (0,0), (-1,-1), 6), ('BACKGROUND', (0,0), (-1,-1), BG_LIGHT)]))
    
    story.append(KeepTogether([
        Paragraph("<b>OFFICIAL DECLARATION & ATTESTATION</b>", styles['SectionHeader']),
        HRFlowable(width="100%", thickness=1, color=SECONDARY, spaceBefore=1, spaceAfter=4),
        decl_table
    ]))

    doc.build(story, canvasmaker=NumberedCanvas)
    pdf_buffer.seek(0)
    return pdf_buffer.getvalue()


# --- ROUTES ---

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/generate', methods=['POST'])
def generate():
    try:
        prison_number = request.form.get('prison_number', '').strip()
        if not prison_number:
            prison_number = f"PRIS-{uuid.uuid4().hex[:6].upper()}"

        # 1. Check uniqueness in Supabase DB
        existing = supabase.table('prisoners').select('id').eq('prison_number', prison_number).execute()
        if existing.data:
            return jsonify({
                "status": "error",
                "message": f"Prison Number '{prison_number}' already exists in Supabase database."
            }), 400

        # 2. Validate mandatory fields
        required_fields = {
            'first_name': 'First Name', 'last_name': 'Last Name',
            'date_of_birth': 'Date of Birth', 'gender': 'Gender',
            'nationality': 'Nationality', 'marital_status': 'Marital Status',
            'permanent_address': 'Permanent Address', 'city': 'City',
            'state': 'State', 'pin_code': 'PIN Code', 'country': 'Country',
            'relative_name': 'Relative Name', 'relationship': 'Relationship',
            'relative_contact': 'Relative Contact Number',
            'crime_classification': 'Crime Classification',
            'case_number': 'Case Number', 'court_name': 'Court Name',
            'sentence_duration': 'Sentence Duration',
            'date_of_admission': 'Date of Admission',
            'highest_qualification': 'Highest Qualification',
            'can_read_write': 'Can Read/Write', 'typed_signature': 'Typed Signature'
        }

        missing = [label for field, label in required_fields.items() if not request.form.get(field, '').strip()]
        if missing:
            return jsonify({"status": "error", "message": f"Missing required fields: {', '.join(missing)}"}), 400

        # 3. Validate Photo File
        if 'photo' not in request.files or request.files['photo'].filename == '':
            return jsonify({"status": "error", "message": "Prisoner photograph is strictly required."}), 400

        photo_file = request.files['photo']
        if not allowed_file(photo_file.filename):
            return jsonify({"status": "error", "message": "Invalid photo format. Only JPG, JPEG, and PNG allowed."}), 400

        photo_bytes = photo_file.read()
        if len(photo_bytes) > (MAX_FILE_SIZE_MB * 1024 * 1024):
            return jsonify({"status": "error", "message": "Uploaded photo exceeds 5MB limit."}), 400

        # 4. Upload Photograph to Supabase Storage Bucket ('prisoner-photos')
        ext = photo_file.filename.rsplit('.', 1)[1].lower()
        photo_filename = f"{prison_number}.{ext}"
        
        supabase.storage.from_('prisoner-photos').upload(
            path=photo_filename,
            file=photo_bytes,
            file_options={"content-type": photo_file.content_type or "image/jpeg", "upsert": "true"}
        )
        photo_url = supabase.storage.from_('prisoner-photos').get_public_url(photo_filename)

        # 5. Extract Details & Compute Values
        dob_str = request.form.get('date_of_birth')
        computed_age = calculate_age(dob_str)
        admission_date_str = request.form.get('date_of_admission')
        declaration_date = request.form.get('declaration_date', datetime.today().strftime('%Y-%m-%d'))

        db_record = {
            "prison_number": prison_number,
            "first_name": request.form.get('first_name', '').strip(),
            "middle_name": request.form.get('middle_name', '').strip(),
            "last_name": request.form.get('last_name', '').strip(),
            "gender": request.form.get('gender', ''),
            "date_of_birth": dob_str,
            "age": computed_age,
            "nationality": request.form.get('nationality', '').strip(),
            "religion": request.form.get('religion', '').strip(),
            "marital_status": request.form.get('marital_status', ''),
            "languages": request.form.getlist('languages'),
            "mobile_number": request.form.get('mobile_number', '').strip(),
            "email": request.form.get('email', '').strip(),
            "permanent_address": request.form.get('permanent_address', '').strip(),
            "city": request.form.get('city', '').strip(),
            "state": request.form.get('state', '').strip(),
            "pin_code": request.form.get('pin_code', '').strip(),
            "country": request.form.get('country', '').strip(),
            "relative_name": request.form.get('relative_name', '').strip(),
            "relationship": request.form.get('relationship', ''),
            "relative_contact": request.form.get('relative_contact', '').strip(),
            "relative_alt_contact": request.form.get('relative_alt_contact', '').strip(),
            "relative_address": request.form.get('relative_address', '').strip(),
            "relative_email": request.form.get('relative_email', '').strip(),
            "crime_classification": request.form.get('crime_classification', ''),
            "crime_description": request.form.get('crime_description', '').strip(),
            "fir_number": request.form.get('fir_number', '').strip(),
            "case_number": request.form.get('case_number', '').strip(),
            "court_name": request.form.get('court_name', '').strip(),
            "sentence_duration": request.form.get('sentence_duration', '').strip(),
            "date_of_admission": admission_date_str,
            "highest_qualification": request.form.get('highest_qualification', ''),
            "can_read_write": request.form.get('can_read_write', ''),
            "previous_occupation": request.form.get('previous_occupation', '').strip(),
            "skills": request.form.getlist('skills'),
            "blood_group": request.form.get('blood_group', ''),
            "existing_diseases": request.form.get('existing_diseases', '').strip(),
            "disabilities": request.form.get('disabilities', '').strip(),
            "allergies": request.form.get('allergies', '').strip(),
            "current_medications": request.form.get('current_medications', '').strip(),
            "emergency_notes": request.form.get('emergency_notes', '').strip(),
            "rehabilitation_interests": request.form.getlist('rehabilitation_interests'),
            "personal_goals": request.form.get('personal_goals', '').strip(),
            "typed_signature": request.form.get('typed_signature', '').strip(),
            "photo_url": photo_url
        }

        # 6. Generate PDF in Memory & Upload to Supabase Storage ('prisoner-pdfs')
        pdf_bytes = create_prisoner_pdf_bytes({**db_record, "declaration_date": declaration_date}, photo_bytes)
        pdf_filename = f"PRISON_{prison_number}.pdf"

        supabase.storage.from_('prisoner-pdfs').upload(
            path=pdf_filename,
            file=pdf_bytes,
            file_options={"content-type": "application/pdf", "upsert": "true"}
        )
        pdf_url = supabase.storage.from_('prisoner-pdfs').get_public_url(pdf_filename)

        # 7. Insert Row into Supabase Database
        db_record['pdf_url'] = pdf_url
        supabase.table('prisoners').insert(db_record).execute()

        return jsonify({
            "status": "success",
            "message": "Record successfully stored in Supabase database and PDF generated.",
            "prison_number": prison_number,
            "pdf_url": pdf_url,
            "photo_url": photo_url
        })

    except Exception as e:
        app.logger.error(f"Error: {str(e)}")
        return jsonify({"status": "error", "message": f"Server Error: {str(e)}"}), 500


@app.route('/download/json/<prison_number>')
def fetch_json(prison_number):
    """Dynamically fetches record from Supabase DB and serves as JSON download."""
    res = supabase.table('prisoners').select('*').eq('prison_number', prison_number).execute()
    if not res.data:
        return "Record not found", 404
    
    data = res.data[0]
    json_bytes = io.BytesIO(jsonify(data).get_data())
    return send_file(
        json_bytes,
        mimetype='application/json',
        as_attachment=True,
        download_name=f"{prison_number}.json"
    )


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)