"""Import the existing Excel/CSV deployment tracker."""
import csv
import io
import warnings

from . import config, db

COLUMN_MAP = {
    "ID": "id",
    "Phase": "phase",
    "REQ#": "req_number",
    "Tech Assign": "tech",
    "Status": "status",
    "Shared Device (Y/N)": "shared_device",
    "Deployment Type": "deployment_type",
    "Device Assigned SN": "new_device_sn",
    "DubSupport Tag (Y/N)": "dubsupport_tag",
    "Accessories": "accessories",
    "Device Location": "location",
    "Assigned To (User)": "user_name",
    "Assigned To NetID": "netid",
    "Department Contact": "dept_contact",
    "Department": "department",
    "Old Device Returned": "old_device_returned",
    "Notes": "notes",
    "Serial Number": "old_device_sn",
    "Last Login": "last_login",
    # optional columns if you add them to the sheet
    "Email": "user_email",
    "Department Contact Email": "dept_contact_email",
}

# openpyxl skips Excel extensions it can't read (the workbook's dropdowns); nothing we import.
warnings.filterwarnings("ignore", message=".*extension is not supported", module="openpyxl")

NO_EMAIL_NETIDS = {"", "N/A", "NA", "UWFTECH"}  # shared/team accounts


XLSX_SHEET = "Master"   # the workbook tab that holds every phase, kept current
# Master has Y/N columns instead of one Accessories column.
ACCESSORY_COLUMNS = [("Docking Station (Y/N)", "Dock"), ("KeyboardMouse (Y/N)", "Keyboard/Mouse"),
                     ("Video Cables (Y/N)", "Video Cables")]


def import_csv(text: str, overwrite: bool = False) -> dict:
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    return _import_rows(({(k or "").strip(): (v or "").strip() for k, v in raw.items()} for raw in reader),
                        overwrite, "tracker CSV")


def import_xlsx(data: bytes, overwrite: bool = False) -> dict:
    """Import the tracker workbook as-is, reading its Master tab."""
    try:
        import openpyxl
    except ImportError as exc:
        raise ValueError("Reading .xlsx needs openpyxl: run .venv/bin/pip install -r requirements.txt") from exc
    try:
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception as exc:
        raise ValueError(f"Couldn't open the workbook: {exc}") from exc
    ws = next((wb[n] for n in wb.sheetnames if n.strip().lower() == XLSX_SHEET.lower()), None)
    if ws is None:
        raise ValueError(f"The workbook has no '{XLSX_SHEET}' tab. Tabs found: {', '.join(wb.sheetnames[:20])}")
    rows = ws.iter_rows(values_only=True)
    headers = [str(h).strip() if h is not None else "" for h in next(rows, [])]

    def cell(header, value):
        if value is None:
            return ""
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        if value == 0 and header not in ("Phase",):
            return ""   # empty lookup formulas show up as 0 (e.g. Device Location)
        return str(value).strip()

    def records():
        for values in rows:
            rec = {h: cell(h, v) for h, v in zip(headers, values) if h}
            if not any(rec.values()):
                continue
            if "Accessories" not in rec:
                rec["Accessories"] = ", ".join(name for col, name in ACCESSORY_COLUMNS
                                               if rec.get(col, "").lower() in ("yes", "y"))
            yield rec

    try:
        return _import_rows(records(), overwrite, f"tracker workbook ({ws.title} tab)")
    finally:
        wb.close()


def _import_rows(records, overwrite: bool, source: str) -> dict:
    created = updated = skipped = 0
    with db.session() as conn:
        for raw in records:
            row = {}
            for header, value in raw.items():
                field = COLUMN_MAP.get(header)
                if field:
                    row[field] = value
            if not row.get("id"):
                skipped += 1
                continue
            row["status"] = row.get("status") or "Verify"
            # The sheet has no "Complete" status: deployed with the old device back is complete.
            if row["status"] == "Deployed" and row.get("old_device_returned", "").lower() == "yes":
                row["status"] = "Complete"
            row["netid"] = row.get("netid", "").lower() if row.get("netid", "").upper() \
                not in NO_EMAIL_NETIDS else row.get("netid", "")
            if not row.get("user_email") and row["netid"].upper() not in NO_EMAIL_NETIDS:
                row["user_email"] = f"{row['netid']}@{config.EMAIL_DOMAIN}"
            row["last_login"] = row.get("last_login", "").replace("NETID\\", "")

            existing = db.get_deployment(conn, row["id"])
            if existing and not overwrite:
                skipped += 1
                continue
            row["updated_at"] = db.now_iso()
            if existing:
                db.update_fields(conn, row["id"], row)
                db.log(conn, row["id"], "system", f"Re-imported from {source}")
                updated += 1
            else:
                row["created_at"] = row["updated_at"]
                cols = ", ".join(row)
                conn.execute(f"INSERT INTO deployments ({cols}) VALUES ({', '.join('?' * len(row))})",
                             tuple(row.values()))
                db.log(conn, row["id"], "system", f"Imported from {source}")
                created += 1
    return {"created": created, "updated": updated, "skipped": skipped}


def export_csv() -> str:
    out = io.StringIO()
    headers = [h for h in COLUMN_MAP] + ["Scheduled Start", "Reminders Sent"]
    w = csv.writer(out)
    w.writerow(headers)
    with db.session() as conn:
        for r in conn.execute("SELECT * FROM deployments ORDER BY id"):
            r = dict(r)
            w.writerow([r[COLUMN_MAP[h]] for h in COLUMN_MAP] + [r["scheduled_start"], r["reminder_count"]])
    return out.getvalue()
