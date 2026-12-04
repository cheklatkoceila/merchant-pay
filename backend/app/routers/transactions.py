"""Module 2 – Suivi des transactions : liste, recherche, filtres, détail, export CSV."""
import csv
import io
import math
import sqlite3
from datetime import datetime

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse

from ..analytics import CHANNELS, STATUSES
from ..db import get_db
from ..deps import current_merchant
from ..i18n import CATEGORY, CHANNEL, STATUS, caisse_label, label, lang_dep, tr

router = APIRouter(prefix="/transactions", tags=["Transactions"])

SORTS = {
    "date_desc": "transaction_date DESC", "date_asc": "transaction_date ASC",
    "montant_desc": "amount DESC", "montant_asc": "amount ASC",
}


def _where(merchant_id, q, statut, canal, date_debut, date_fin, montant_min, montant_max, caisse=None):
    sql, params = ["t.merchant_id = ?"], [merchant_id]
    if caisse:
        values = [c for c in caisse.split(",") if c]
        if values:
            sql.append(f"t.caisse_id IN ({','.join('?' * len(values))})")
            params += values
    if q:
        q = q.strip()
        try:
            value = float(q.replace(" ", "").replace(",", "."))
            sql.append("(t.transaction_id LIKE ? OR ABS(t.amount - ?) < 1)")
            params += [f"%{q}%", value]
        except ValueError:
            sql.append("(t.transaction_id LIKE ? OR t.payment_channel LIKE ?)")
            params += [f"%{q}%", f"%{q}%"]
    if statut:
        values = [s for s in statut.split(",") if s in STATUSES]
        if values:
            sql.append(f"t.transaction_status IN ({','.join('?' * len(values))})")
            params += values
    if canal:
        values = [c for c in canal.split(",") if c in CHANNELS]
        if values:
            sql.append(f"t.payment_channel IN ({','.join('?' * len(values))})")
            params += values
    if date_debut:
        sql.append("t.transaction_date >= ?")
        params.append(pd.Timestamp(date_debut).strftime("%Y-%m-%d 00:00:00"))
    if date_fin:
        sql.append("t.transaction_date <= ?")
        params.append(pd.Timestamp(date_fin).strftime("%Y-%m-%d 23:59:59"))
    if montant_min is not None:
        sql.append("t.amount >= ?")
        params.append(montant_min)
    if montant_max is not None:
        sql.append("t.amount <= ?")
        params.append(montant_max)
    return " AND ".join(sql), params


FROM = "transactions t LEFT JOIN caisses c ON c.caisse_id = t.caisse_id"
COLS = ("t.transaction_id, t.transaction_date, t.amount, t.payment_channel, t.transaction_status, t.source, t.caisse_id, "
        "c.nom AS caisse_nom, c.type AS caisse_type, c.rang AS caisse_rang")
SORTS = {k: "t." + v for k, v in SORTS.items()}


def _item(r, lang: str = "fr") -> dict:
    d = dict(r)
    d["canal_court"] = label(CHANNEL, lang, d["payment_channel"])
    d["statut_libelle"] = label(STATUS, lang, d["transaction_status"])
    d["caisse_libelle"] = caisse_label(d.get("caisse_nom"), d.get("caisse_type"), d.get("caisse_rang"), lang) if d.get("caisse_id") else ""
    for k in ("caisse_nom", "caisse_type", "caisse_rang"):
        d.pop(k, None)
    return d


@router.get("")
def list_transactions(
    q: str | None = Query(None, description="Identifiant, montant ou canal"),
    statut: str | None = Query(None, description="Accepted,Declined,Cancelled,Refunded (séparés par des virgules)"),
    canal: str | None = None,
    date_debut: str | None = None,
    date_fin: str | None = None,
    montant_min: float | None = None,
    montant_max: float | None = None,
    tri: str = "date_desc",
    page: int = Query(1, ge=1),
    taille: int = Query(20, ge=1, le=200),
    caisse: str | None = Query(None, description="Identifiant(s) de caisse, séparés par des virgules"),
    m: dict = Depends(current_merchant),
    conn: sqlite3.Connection = Depends(get_db),
    lang: str = Depends(lang_dep),
):
    where, params = _where(m["merchant_id"], q, statut, canal, date_debut, date_fin, montant_min, montant_max, caisse)
    agg = _totals(conn, where, params)
    rows = conn.execute(
        f"""SELECT {COLS} FROM {FROM} WHERE {where} ORDER BY {SORTS.get(tri, SORTS['date_desc'])} LIMIT ? OFFSET ?""",
        (*params, taille, (page - 1) * taille)).fetchall()
    return {"items": [_item(r, lang) for r in rows], "total": agg["n"], "page": page, "taille": taille,
            "pages": max(math.ceil(agg["n"] / taille), 1), "somme_montants": round(agg["total"], 2),
            "somme_encaissee": round(agg["encaisse"], 2)}


def _totals(conn: sqlite3.Connection, where: str, params: list) -> sqlite3.Row:
    return conn.execute(
        f"""SELECT COUNT(*) AS n, COALESCE(SUM(t.amount), 0) AS total,
                   COALESCE(SUM(CASE WHEN t.transaction_status = 'Accepted' THEN t.amount ELSE 0 END), 0) AS encaisse,
                   COALESCE(SUM(CASE WHEN t.transaction_status = 'Declined' THEN t.amount ELSE 0 END), 0) AS rejete,
                   COALESCE(SUM(CASE WHEN t.transaction_status = 'Cancelled' THEN t.amount ELSE 0 END), 0) AS annule,
                   COALESCE(SUM(CASE WHEN t.transaction_status = 'Refunded' THEN t.amount ELSE 0 END), 0) AS rembourse,
                   SUM(CASE WHEN t.transaction_status = 'Accepted' THEN 1 ELSE 0 END) AS n_acc,
                   SUM(CASE WHEN t.transaction_status = 'Declined' THEN 1 ELSE 0 END) AS n_dec,
                   MIN(t.transaction_date) AS premiere, MAX(t.transaction_date) AS derniere
            FROM {FROM} WHERE {where}""", params).fetchone()


PRINT_MAX = 5000


@router.get("/impression")
def print_list(statut: str | None = None, canal: str | None = None, date_debut: str | None = None,
               date_fin: str | None = None, q: str | None = None, caisse: str | None = None,
               tri: str = "date_desc", m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db),
               lang: str = Depends(lang_dep)):
    """Toutes les transactions filtrées (5 000 au plus), avec les totaux : page imprimable ou enregistrée en PDF."""
    where, params = _where(m["merchant_id"], q, statut, canal, date_debut, date_fin, None, None, caisse)
    agg = _totals(conn, where, params)
    rows = conn.execute(f"SELECT {COLS} FROM {FROM} WHERE {where} ORDER BY {SORTS.get(tri, SORTS['date_desc'])} LIMIT ?",
                        (*params, PRINT_MAX)).fetchall()
    return {"items": [_item(r, lang) for r in rows], "total": agg["n"], "limite": PRINT_MAX, "tronque": agg["n"] > PRINT_MAX,
            "totaux": {k: (round(agg[k], 2) if isinstance(agg[k], float) else agg[k]) for k in agg.keys()},
            "commercant": {"merchant_id": m["merchant_id"], "business_name": m["business_name"], "owner_name": m["owner_name"],
                           "city": m["city"], "address": m["address"], "categorie_libelle": label(CATEGORY, lang, m["category"])},
            "genere_le": datetime.now().strftime("%Y-%m-%d %H:%M")}


@router.get("/export")
def export_csv(statut: str | None = None, canal: str | None = None, date_debut: str | None = None,
               date_fin: str | None = None, q: str | None = None, caisse: str | None = None,
               m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db)):
    where, params = _where(m["merchant_id"], q, statut, canal, date_debut, date_fin, None, None, caisse)
    rows = conn.execute(f"SELECT t.* FROM {FROM} WHERE {where} ORDER BY t.transaction_date DESC", params).fetchall()
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["transaction_id", "merchant_id", "transaction_date", "amount", "payment_channel",
                "transaction_status", "merchant_category", "source", "caisse_id"])
    for r in rows:
        w.writerow([r["transaction_id"], r["merchant_id"], r["transaction_date"], f"{r['amount']:.2f}".replace(".", ","),
                    r["payment_channel"], r["transaction_status"], r["merchant_category"], r["source"], r["caisse_id"] or ""])
    return StreamingResponse(iter(["﻿" + buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": f"attachment; filename=transactions_{m['merchant_id']}.csv"})


@router.get("/{transaction_id}")
def transaction_detail(transaction_id: str, m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db),
                       lang: str = Depends(lang_dep)):
    row = conn.execute(f"SELECT t.*, c.nom AS caisse_nom, c.type AS caisse_type, c.rang AS caisse_rang FROM {FROM} "
                       "WHERE t.transaction_id = ? AND t.merchant_id = ?", (transaction_id, m["merchant_id"])).fetchone()
    if not row:
        raise HTTPException(404, tr(lang, "err_tx"))
    t = _item(row, lang)
    day = t["transaction_date"][:10]
    same_day = conn.execute(
        """SELECT COUNT(*) AS n, COALESCE(SUM(CASE WHEN transaction_status = 'Accepted' THEN amount ELSE 0 END), 0) AS enc
           FROM transactions WHERE merchant_id = ? AND substr(transaction_date, 1, 10) = ?""",
        (m["merchant_id"], day)).fetchone()
    stats = conn.execute(
        """SELECT COUNT(*) AS n, SUM(CASE WHEN amount < ? THEN 1 ELSE 0 END) AS below,
                  AVG(CASE WHEN transaction_status = 'Accepted' THEN amount END) AS panier
           FROM transactions WHERE merchant_id = ?""", (t["amount"], m["merchant_id"])).fetchone()
    t.update({
        "explication_statut": tr(lang, f"help_{t['transaction_status']}"),
        "encaisse": t["amount"] if t["transaction_status"] == "Accepted" else 0.0,
        "contexte": {
            "transactions_meme_jour": same_day["n"], "encaisse_meme_jour": round(same_day["enc"], 2),
            "percentile_montant": round(stats["below"] / stats["n"], 4) if stats["n"] else None,
            "ecart_panier_moyen_pct": round(t["amount"] / stats["panier"] - 1, 4) if stats["panier"] else None,
        },
        "commercant": {"merchant_id": m["merchant_id"], "business_name": m["business_name"], "category": m["category"]},
    })
    return t
