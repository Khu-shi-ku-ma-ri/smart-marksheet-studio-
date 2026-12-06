import os, sqlite3, shutil, io
from pathlib import Path
from datetime import date, datetime
from flask import Flask, render_template, request, redirect, url_for, flash, send_file, abort, session
from werkzeug.utils import secure_filename

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("SMART_MARKSHEET_DATA", APP_DIR / "data"))
(DATA_DIR / "PDFs").mkdir(parents=True, exist_ok=True)
DB = DATA_DIR / "smart_marksheet.db"
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key")
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "ChangeMe123!")

SCHEMA = """
CREATE TABLE IF NOT EXISTS students(
 id INTEGER PRIMARY KEY AUTOINCREMENT, reg_no TEXT UNIQUE NOT NULL, enrollment_no TEXT,
 name TEXT NOT NULL, father TEXT, mother TEXT, dob TEXT, gender TEXT, mobile TEXT,
 alt_mobile TEXT, email TEXT, address TEXT, village TEXT, post_office TEXT, district TEXT,
 state TEXT, pin TEXT, aadhaar TEXT, photo TEXT, admission_date TEXT, session TEXT,
 category TEXT, course TEXT, class_name TEXT, batch TEXT, center TEXT, roll_no TEXT, status TEXT);
CREATE TABLE IF NOT EXISTS centers(
 id INTEGER PRIMARY KEY AUTOINCREMENT, center_name TEXT NOT NULL, center_code TEXT UNIQUE,
 head_name TEXT, phone TEXT, email TEXT, address TEXT, district TEXT, state TEXT, pin TEXT,
 affiliation_no TEXT, registration_no TEXT, status TEXT);
CREATE TABLE IF NOT EXISTS courses(
 id INTEGER PRIMARY KEY AUTOINCREMENT, course_name TEXT NOT NULL, course_code TEXT UNIQUE,
 duration TEXT, course_type TEXT, fees REAL DEFAULT 0, eligibility TEXT, description TEXT);
CREATE TABLE IF NOT EXISTS subjects(
 id INTEGER PRIMARY KEY AUTOINCREMENT, course TEXT, subject_name TEXT NOT NULL,
 subject_code TEXT, max_marks REAL DEFAULT 100, pass_marks REAL DEFAULT 33,
 theory_max REAL DEFAULT 100, practical_max REAL DEFAULT 0, internal_max REAL DEFAULT 0);
CREATE TABLE IF NOT EXISTS payments(
 id INTEGER PRIMARY KEY AUTOINCREMENT, receipt_no TEXT UNIQUE, reg_no TEXT, student_name TEXT,
 center TEXT, course TEXT, total_fees REAL DEFAULT 0, amount REAL NOT NULL,
 payment_date TEXT, mode TEXT, transaction_id TEXT, remarks TEXT);
CREATE TABLE IF NOT EXISTS exams(
 id INTEGER PRIMARY KEY AUTOINCREMENT, exam_name TEXT NOT NULL, exam_code TEXT,
 exam_type TEXT, session TEXT, course TEXT, exam_date TEXT);
CREATE TABLE IF NOT EXISTS marks(
 id INTEGER PRIMARY KEY AUTOINCREMENT, exam_id INTEGER, reg_no TEXT, student_name TEXT,
 roll_no TEXT, course TEXT, subject TEXT, max_marks REAL, pass_marks REAL,
 theory REAL DEFAULT 0, practical REAL DEFAULT 0, internal REAL DEFAULT 0,
 obtained REAL DEFAULT 0, UNIQUE(exam_id, reg_no, subject));
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS custom_fields(
 id INTEGER PRIMARY KEY AUTOINCREMENT, module TEXT, field_name TEXT, field_type TEXT,
 required INTEGER DEFAULT 0, options TEXT);
"""
def db():
    con=sqlite3.connect(DB); con.row_factory=sqlite3.Row
    con.executescript(SCHEMA); return con
def rows(sql,args=()):
    with db() as c: return c.execute(sql,args).fetchall()
def one(sql,args=()):
    with db() as c: return c.execute(sql,args).fetchone()
def run(sql,args=()):
    with db() as c: cur=c.execute(sql,args); return cur.lastrowid

FIELDS = {
"Students":[("reg_no","Registration Number","text"),("enrollment_no","Enrollment Number","text"),("name","Student Name","text"),("father","Father's Name","text"),("mother","Mother's Name","text"),("dob","Date of Birth","date"),("gender","Gender","choice:Male|Female|Other"),("mobile","Mobile Number","text"),("alt_mobile","Alternate Mobile","text"),("email","Email","email"),("address","Complete Address","long"),("village","Village","text"),("post_office","Post Office","text"),("district","District","text"),("state","State","text"),("pin","PIN Code","text"),("aadhaar","Aadhaar (optional)","text"),("admission_date","Admission Date","date"),("session","Academic Session","text"),("category","Category","text"),("course","Course","text"),("class_name","Class","text"),("batch","Batch","text"),("center","Center","text"),("roll_no","Roll Number","text"),("status","Status","choice:Active|Completed|Inactive")],
"Centers":[("center_name","Center Name","text"),("center_code","Center Code","text"),("head_name","Center Head","text"),("phone","Contact Number","text"),("email","Email","email"),("address","Address","long"),("district","District","text"),("state","State","text"),("pin","PIN Code","text"),("affiliation_no","Affiliation Number","text"),("registration_no","Registration Number","text"),("status","Status","choice:Active|Inactive")],
"Courses":[("course_name","Course Name","text"),("course_code","Course Code","text"),("duration","Duration","text"),("course_type","Course Type","text"),("fees","Course Fees","number"),("eligibility","Eligibility","text"),("description","Description","long")],
"Subjects":[("course","Course","text"),("subject_name","Subject Name","text"),("subject_code","Subject Code","text"),("max_marks","Maximum Marks","number"),("pass_marks","Passing Marks","number"),("theory_max","Theory Maximum","number"),("practical_max","Practical Maximum","number"),("internal_max","Internal Maximum","number")],
"Examinations":[("exam_name","Examination Name","text"),("exam_code","Exam Code","text"),("exam_type","Exam Type","text"),("session","Academic Session","text"),("course","Course","text"),("exam_date","Exam Date","date")]
}
TABLES={"Students":"students","Centers":"centers","Courses":"courses","Subjects":"subjects","Examinations":"exams"}
DISPLAY={"Students":["reg_no","name","father","mobile","course","center","session","status"],"Centers":["center_name","center_code","head_name","phone","district","status"],"Courses":["course_name","course_code","duration","fees","course_type"],"Subjects":["course","subject_name","subject_code","max_marks","pass_marks"],"Examinations":["exam_name","exam_code","session","course","exam_date"]}
LABELS={k:v for group in FIELDS.values() for k,v,_ in group}
NAV=[("Dashboard","/"),("Students","/module/Students"),("Centers","/module/Centers"),("Courses","/module/Courses"),("Subjects","/module/Subjects"),("Fees Management","/fees"),("Examinations","/module/Examinations"),("Marks Entry","/marks"),("Marksheet Generator","/document/marksheet"),("Certificate Generator","/document/certificate"),("Custom Fields","/custom-fields"),("Reports","/reports"),("Institution Settings","/settings"),("Backup & Restore","/backup")]

@app.context_processor
def inject(): return {"nav":NAV,"institution":(one("SELECT value FROM settings WHERE key='institution_name'") or {"value":"SMART MARKSHEET STUDIO"})["value"]}

@app.before_request
def require_login():
    if request.endpoint in ("login", "static") or session.get("logged_in"):
        return
    return redirect(url_for("login", next=request.path))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if request.form.get("username") == ADMIN_USERNAME and request.form.get("password") == ADMIN_PASSWORD:
            session.clear(); session["logged_in"] = True
            return redirect(request.args.get("next") or url_for("dashboard"))
        flash("Username या password गलत है।", "danger")
    return render_template("login.html")

@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))
@app.route("/")
def dashboard():
    stats=[("Total Students",one("SELECT COUNT(*) n FROM students")["n"]),("Centers",one("SELECT COUNT(*) n FROM centers")["n"]),("Courses",one("SELECT COUNT(*) n FROM courses")["n"]),("Examinations",one("SELECT COUNT(*) n FROM exams")["n"]),("Marksheet Records",one("SELECT COUNT(*) n FROM marks")["n"]),("Fees Collected",f"₹{one('SELECT COALESCE(SUM(amount),0) n FROM payments')['n']:,.2f}")]
    return render_template("dashboard.html",stats=stats,recent=rows("SELECT reg_no,name,course,center FROM students ORDER BY id DESC LIMIT 8"))
@app.route("/module/<module>")
def module_list(module):
    if module not in TABLES: abort(404)
    q=request.args.get("q","").strip(); table=TABLES[module]; cols=DISPLAY[module]
    if q:
        where=" OR ".join(f"CAST({x} AS TEXT) LIKE ?" for x in cols)
        data=rows(f"SELECT * FROM {table} WHERE {where} ORDER BY id DESC",tuple([f"%{q}%"]*len(cols)))
    else: data=rows(f"SELECT * FROM {table} ORDER BY id DESC")
    return render_template("module.html",module=module,cols=cols,data=data,q=q)
@app.route("/module/<module>/new",methods=["GET","POST"])
@app.route("/module/<module>/<int:rid>/edit",methods=["GET","POST"])
def module_form(module,rid=None):
    if module not in TABLES: abort(404)
    record=one(f"SELECT * FROM {TABLES[module]} WHERE id=?",(rid,)) if rid else None
    if request.method=="POST":
        vals={k:request.form.get(k,"").strip() for k,_,_ in FIELDS[module]}
        if module=="Students" and (not vals["reg_no"] or not vals["name"]): flash("Registration Number और Student Name जरूरी हैं।","danger")
        elif module=="Centers" and not vals["center_name"]: flash("Center Name जरूरी है।","danger")
        elif module=="Courses" and not vals["course_name"]: flash("Course Name जरूरी है।","danger")
        elif module=="Subjects" and not vals["subject_name"]: flash("Subject Name जरूरी है।","danger")
        elif module=="Examinations" and not vals["exam_name"]: flash("Examination Name जरूरी है।","danger")
        else:
            for k,_,typ in FIELDS[module]:
                if typ=="number": vals[k]=float(vals[k] or 0)
            try:
                if rid:
                    run(f"UPDATE {TABLES[module]} SET "+",".join(f"{k}=?" for k in vals)+" WHERE id=?",tuple(vals.values())+(rid,))
                else: run(f"INSERT INTO {TABLES[module]} ({','.join(vals)}) VALUES ({','.join('?' for _ in vals)})",tuple(vals.values()))
                flash("Record save हो गया।","success"); return redirect(url_for("module_list",module=module))
            except sqlite3.IntegrityError as e: flash("Duplicate value या database error: "+str(e),"danger")
    return render_template("form.html",module=module,fields=FIELDS[module],record=record)
@app.post("/module/<module>/<int:rid>/delete")
def module_delete(module,rid):
    if module not in TABLES: abort(404)
    run(f"DELETE FROM {TABLES[module]} WHERE id=?",(rid,)); flash("Record delete हो गया।","success")
    return redirect(url_for("module_list",module=module))

@app.route("/fees",methods=["GET","POST"])
def fees():
    if request.method=="POST":
        s=one("SELECT * FROM students WHERE reg_no=?",(request.form.get("reg_no","").strip(),))
        try:
            if not s: raise ValueError("Student registration number नहीं मिला।")
            amt=float(request.form.get("amount") or 0)
            if amt<=0: raise ValueError("Payment amount शून्य से अधिक होना चाहिए।")
            course=one("SELECT fees FROM courses WHERE course_name=?",(s["course"],))
            total=float(course["fees"] or 0) if course else 0
            receipt="FEE-"+datetime.now().strftime("%Y%m%d%H%M%S%f")
            run("""INSERT INTO payments(receipt_no,reg_no,student_name,center,course,total_fees,amount,payment_date,mode,transaction_id,remarks)
            VALUES(?,?,?,?,?,?,?,?,?,?,?)""",(receipt,s["reg_no"],s["name"],s["center"],s["course"],total,amt,request.form.get("payment_date"),request.form.get("mode"),request.form.get("transaction_id"),request.form.get("remarks")))
            flash("Payment saved. Receipt: "+receipt,"success")
        except Exception as e: flash(str(e),"danger")
        return redirect(url_for("fees"))
    return render_template("fees.html",payments=rows("SELECT * FROM payments ORDER BY id DESC"))
@app.route("/receipt/<receipt>")
def receipt(receipt):
    r=one("SELECT * FROM payments WHERE receipt_no=?",(receipt,))
    if not r: abort(404)
    return render_template("receipt.html",r=r)

@app.route("/marks",methods=["GET","POST"])
def marks():
    exams=rows("SELECT id,exam_name FROM exams ORDER BY id DESC")
    if request.method=="POST":
        try:
            exam_id=int(request.form["exam_id"]); s=one("SELECT * FROM students WHERE reg_no=?",(request.form["reg_no"].strip(),))
            if not s: raise ValueError("Student registration number नहीं मिला।")
            maxm=float(request.form["max_marks"]); pm=float(request.form["pass_marks"]); th=float(request.form.get("theory") or 0); pr=float(request.form.get("practical") or 0); it=float(request.form.get("internal") or 0); obt=th+pr+it
            if obt>maxm: raise ValueError("Obtained marks, maximum marks से अधिक नहीं हो सकते।")
            run("""INSERT INTO marks(exam_id,reg_no,student_name,roll_no,course,subject,max_marks,pass_marks,theory,practical,internal,obtained)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(exam_id,reg_no,subject) DO UPDATE SET max_marks=excluded.max_marks,pass_marks=excluded.pass_marks,theory=excluded.theory,practical=excluded.practical,internal=excluded.internal,obtained=excluded.obtained""",
            (exam_id,s["reg_no"],s["name"],s["roll_no"],s["course"],request.form["subject"],maxm,pm,th,pr,it,obt))
            flash("Marks save हो गए।","success")
        except Exception as e: flash(str(e),"danger")
        return redirect(url_for("marks"))
    return render_template("marks.html",exams=exams,data=rows("SELECT exam_id,reg_no,student_name,subject,max_marks,obtained FROM marks ORDER BY id DESC"))
@app.route("/document/<kind>",methods=["GET","POST"])
def document(kind):
    if kind not in ("marksheet","certificate"): abort(404)
    if request.method=="POST":
        s=one("SELECT * FROM students WHERE reg_no=?",(request.form.get("reg_no","").strip(),))
        if not s: flash("Student नहीं मिला।","danger"); return redirect(url_for("document",kind=kind))
        try:
            from reportlab.lib.pagesizes import A4, landscape
            from reportlab.pdfgen import canvas
            from reportlab.lib.colors import HexColor
            path=DATA_DIR/"PDFs"/(kind+"_"+datetime.now().strftime("%Y%m%d%H%M%S%f")+".pdf")
            size=landscape(A4) if kind=="certificate" else A4
            c=canvas.Canvas(str(path),pagesize=size); w,h=size
            c.setStrokeColor(HexColor("#244d78")); c.setLineWidth(4); c.rect(28,28,w-56,h-56)
            inst=request.form.get("institution") or "INSTITUTION NAME"
            c.setFillColor(HexColor("#17395e")); c.setFont("Helvetica-Bold",22); c.drawCentredString(w/2,h-95,inst[:65])
            if kind=="certificate":
                c.setFont("Helvetica-Bold",25); c.drawCentredString(w/2,h-170,request.form.get("type","Certificate").upper()[:60])
                c.setFont("Helvetica",15); c.drawCentredString(w/2,h-230,"This is to certify that")
                c.setFont("Helvetica-Bold",23); c.drawCentredString(w/2,h-275,s["name"][:60])
                c.setFont("Helvetica",13); c.drawCentredString(w/2,h-320,"has completed the course: "+str(s["course"] or "")[:70])
                c.drawCentredString(w/2,h-350,"Registration No: "+str(s["reg_no"])+"   Session: "+str(s["session"] or ""))
                c.drawString(75,80,"Issue Date: "+request.form.get("issue_date","")); c.drawRightString(w-75,80,"Authorized Signature")
            else:
                c.setFont("Helvetica-Bold",18); c.drawCentredString(w/2,h-135,"STATEMENT OF MARKS")
                y=h-175; c.setFont("Helvetica",10)
                for label,key in [("Student Name","name"),("Father's Name","father"),("Registration No","reg_no"),("Roll Number","roll_no"),("Course","course"),("Center","center"),("Session","session")]:
                    c.drawString(60,y,f"{label}: {s[key] or ''}"); y-=19
                ms=rows("SELECT subject,max_marks,obtained,pass_marks FROM marks WHERE reg_no=? ORDER BY subject",(s["reg_no"],))
                y-=8; c.setFont("Helvetica-Bold",10); c.drawString(60,y,"SUBJECT"); c.drawString(300,y,"MAX"); c.drawString(400,y,"OBTAINED"); c.drawString(510,y,"RESULT")
                y-=18; total=mx=0; passed=True; c.setFont("Helvetica",10)
                for m in ms:
                    ok=float(m["obtained"])>=float(m["pass_marks"]); passed &= ok
                    c.drawString(60,y,str(m["subject"])[:32]); c.drawString(300,y,str(m["max_marks"])); c.drawString(400,y,str(m["obtained"])); c.drawString(510,y,"PASS" if ok else "FAIL")
                    total+=float(m["obtained"]); mx+=float(m["max_marks"]); y-=18
                    if y<65: c.showPage(); y=h-70
                pct=total/mx*100 if mx else 0
                c.setFont("Helvetica-Bold",11); c.drawString(60,y-10,f"TOTAL: {total:g}/{mx:g}   PERCENTAGE: {pct:.2f}%   RESULT: {'PASS' if passed and mx else 'FAIL / NO MARKS'}")
                c.drawString(60,45,"Issue Date: "+request.form.get("issue_date",""))
            c.save()
            return send_file(path,as_attachment=True,download_name=path.name)
        except ImportError: flash("PDF के लिए reportlab install करें।","danger")
        except Exception as e: flash("PDF error: "+str(e),"danger")
    return render_template("document.html",kind=kind)
@app.route("/custom-fields",methods=["GET","POST"])
def custom_fields():
    if request.method=="POST":
        run("INSERT INTO custom_fields(module,field_name,field_type,required) VALUES(?,?,?,?)",(request.form["module"],request.form["field_name"],request.form["field_type"],1 if request.form.get("required") else 0))
        flash("Custom field save हो गया।","success"); return redirect(url_for("custom_fields"))
    return render_template("custom_fields.html",data=rows("SELECT * FROM custom_fields ORDER BY id DESC"))
@app.post("/custom-fields/<int:rid>/delete")
def custom_delete(rid):
    run("DELETE FROM custom_fields WHERE id=?",(rid,)); return redirect(url_for("custom_fields"))
@app.route("/settings",methods=["GET","POST"])
def settings():
    keys=[("institution_name","Institution Name"),("address","Address"),("phone","Phone"),("email","Email"),("website","Website"),("registration_no","Registration Number"),("affiliation_no","Affiliation Number"),("principal","Principal / Director Name")]
    if request.method=="POST":
        for k,_ in keys: run("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(k,request.form.get(k,"")))
        flash("Institution settings save हो गईं।","success"); return redirect(url_for("settings"))
    vals={k:(one("SELECT value FROM settings WHERE key=?",(k,)) or {"value":""})["value"] for k,_ in keys}
    return render_template("settings.html",keys=keys,vals=vals)
@app.route("/backup",methods=["GET","POST"])
def backup():
    if request.method=="POST":
        path=DATA_DIR/("smart_marksheet_backup_"+date.today().isoformat()+".db")
        shutil.copy2(DB,path); return send_file(path,as_attachment=True)
    return render_template("backup.html")
@app.route("/reports")
def reports():
    return render_template("reports.html")
@app.route("/export/<table>")
def export(table):
    allowed={"students":"students","centers":"centers","courses":"courses","payments":"payments","marks":"marks","exams":"exams"}
    if table not in allowed: abort(404)
    import csv
    data=rows("SELECT * FROM "+allowed[table])
    out=io.StringIO(); writer=csv.writer(out)
    if data:
        writer.writerow(data[0].keys())
        for r in data: writer.writerow([r[k] for k in r.keys()])
    return send_file(io.BytesIO(out.getvalue().encode("utf-8-sig")),mimetype="text/csv",as_attachment=True,download_name=table+".csv")
if __name__=="__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
