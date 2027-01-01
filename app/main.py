"""Electricity Bill Splitter — FastAPI app."""
from pathlib import Path

import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app import db
from app.calc import BillInput, BillResult, calculate

STATIC = Path(__file__).parent / "static"

app = FastAPI(title="Electricity Bill Splitter")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.exception_handler(RuntimeError)
def config_error(_request, exc: RuntimeError):
    """Setup problems (e.g. missing DATABASE_URL) show as a readable message, not a crash."""
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@app.exception_handler(psycopg.OperationalError)
def db_unreachable(_request, exc: psycopg.OperationalError):
    return JSONResponse(status_code=503, content={"detail": f"Cannot reach the database: {exc}"})


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/calculate", response_model=BillResult)
def api_calculate(bill: BillInput):
    """Calculate only. Nothing is saved."""
    return calculate(bill)


@app.post("/api/bills")
def api_save(bill: BillInput):
    """Calculate and save. Saving the same month again replaces the old one."""
    result = calculate(bill)
    bill_id = db.save_bill(result)
    return {"id": bill_id, "result": result}


@app.get("/api/bills")
def api_list():
    return db.list_bills()


@app.get("/api/history")
def api_history():
    """All saved months with each person's figures (for the History tab)."""
    return db.history()


@app.get("/api/bills/latest")
def api_latest():
    """Last saved month. The screen uses it to pre-fill names and previous readings."""
    return db.get_bill()


@app.get("/api/bills/{bill_id}")
def api_get(bill_id: int):
    bill = db.get_bill(bill_id)
    if not bill:
        raise HTTPException(404, "Bill not found")
    return bill


@app.delete("/api/bills/{bill_id}")
def api_delete(bill_id: int):
    if not db.delete_bill(bill_id):
        raise HTTPException(404, "Bill not found")
    return {"deleted": bill_id}
