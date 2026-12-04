"""Caisses du commerçant : liste avec indicateurs, ajout, renommage, activation."""
import sqlite3
from datetime import datetime

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException

from .. import caisses as cz
from ..analytics import period_bounds
from ..db import DATE_FMT, get_db
from ..deps import as_of_dep, current_merchant
from ..i18n import caisse_label, lang_dep, tr
from ..schemas import CaisseIn, CaisseUpdate

router = APIRouter(prefix="/caisses", tags=["Caisses"])


def caisses_with_stats(conn: sqlite3.Connection, merchant_id: str, start: pd.Timestamp, end: pd.Timestamp, lang: str) -> list[dict]:
    rows = conn.execute("SELECT * FROM caisses WHERE merchant_id = ? ORDER BY CASE type WHEN 'comptoir' THEN 0 ELSE 1 END, rang",
                        (merchant_id,)).fetchall()
    stats = {r["caisse_id"]: r for r in conn.execute(
        """SELECT caisse_id, COUNT(*) AS n, SUM(CASE WHEN transaction_status = 'Accepted' THEN amount ELSE 0 END) AS enc,
                  SUM(CASE WHEN transaction_status = 'Accepted' THEN 1 ELSE 0 END) AS n_acc,
                  SUM(CASE WHEN transaction_status = 'Declined' THEN 1 ELSE 0 END) AS n_dec, MAX(transaction_date) AS derniere
           FROM transactions WHERE merchant_id = ? AND transaction_date >= ? AND transaction_date <= ? GROUP BY caisse_id""",
        (merchant_id, start.strftime(DATE_FMT), end.strftime(DATE_FMT)))}
    totals = dict(conn.execute("SELECT caisse_id, COUNT(*) FROM transactions WHERE merchant_id = ? GROUP BY caisse_id",
                               (merchant_id,)).fetchall())
    all_enc = sum((st["enc"] or 0) for st in stats.values()) or 0
    out = []
    for r in rows:
        st = stats.get(r["caisse_id"])
        n, enc = (st["n"], st["enc"] or 0) if st else (0, 0)
        n_acc, n_dec = (st["n_acc"], st["n_dec"]) if st else (0, 0)
        out.append({
            "caisse_id": r["caisse_id"], "nom": r["nom"], "nom_affiche": caisse_label(r["nom"], r["type"], r["rang"], lang),
            "type": r["type"], "type_libelle": tr(lang, f"caisse_type_{r['type']}"), "rang": r["rang"], "actif": bool(r["actif"]),
            "nb_transactions": n, "encaisse": round(enc, 2), "nb_acceptees": n_acc, "nb_rejetees": n_dec,
            "taux_rejet": round(n_dec / n, 4) if n else 0.0, "panier_moyen": round(enc / n_acc, 2) if n_acc else 0.0,
            "part_encaisse": round(enc / all_enc, 4) if all_enc else 0.0,
            "derniere_transaction": st["derniere"] if st else None, "nb_total": int(totals.get(r["caisse_id"], 0)),
        })
    return out


@router.get("")
def list_caisses(date_debut: str | None = None, date_fin: str | None = None, m: dict = Depends(current_merchant),
                 conn: sqlite3.Connection = Depends(get_db), as_of: pd.Timestamp = Depends(as_of_dep), lang: str = Depends(lang_dep)):
    start, end = period_bounds(as_of, date_debut, date_fin)
    return {"periode": {"debut": start.date().isoformat(), "fin": end.date().isoformat()},
            "caisses": caisses_with_stats(conn, m["merchant_id"], start, end, lang)}


@router.post("", status_code=201)
def add_caisse(body: CaisseIn, m: dict = Depends(current_merchant), conn: sqlite3.Connection = Depends(get_db),
               lang: str = Depends(lang_dep)):
    mid = m["merchant_id"]
    if conn.execute("SELECT COUNT(*) FROM caisses WHERE merchant_id = ?", (mid,)).fetchone()[0] >= cz.MAX_CAISSES:
        raise HTTPException(409, tr(lang, "err_caisse_max"))
    now = datetime.now().strftime(DATE_FMT)
    if body.type == "en_ligne":
        if conn.execute("SELECT 1 FROM caisses WHERE merchant_id = ? AND type = 'en_ligne'", (mid,)).fetchone():
            raise HTTPException(409, tr(lang, "err_caisse_online_exists"))
        cid, rang = cz.caisse_id(mid, online=True), 0
    else:
        rang = (conn.execute("SELECT MAX(rang) FROM caisses WHERE merchant_id = ? AND type = 'comptoir'", (mid,)).fetchone()[0] or 0) + 1
        cid = cz.caisse_id(mid, rang)
        while conn.execute("SELECT 1 FROM caisses WHERE caisse_id = ?", (cid,)).fetchone():
            rang += 1
            cid = cz.caisse_id(mid, rang)
    conn.execute("INSERT INTO caisses (caisse_id, merchant_id, nom, type, rang, actif, created_at) VALUES (?,?,?,?,?,1,?)",
                 (cid, mid, body.nom.strip(), body.type, rang, now))
    conn.commit()
    return {"caisse_id": cid}


@router.put("/{caisse_id}")
def update_caisse(caisse_id: str, body: CaisseUpdate, m: dict = Depends(current_merchant),
                  conn: sqlite3.Connection = Depends(get_db), lang: str = Depends(lang_dep)):
    row = conn.execute("SELECT * FROM caisses WHERE caisse_id = ? AND merchant_id = ?", (caisse_id, m["merchant_id"])).fetchone()
    if not row:
        raise HTTPException(404, tr(lang, "err_caisse_not_found"))
    if body.actif is False and row["type"] == "comptoir":
        others = conn.execute("SELECT COUNT(*) FROM caisses WHERE merchant_id = ? AND type = 'comptoir' AND actif = 1 AND caisse_id <> ?",
                              (m["merchant_id"], caisse_id)).fetchone()[0]
        if not others:
            raise HTTPException(409, tr(lang, "err_caisse_last"))
    if body.nom is not None:
        conn.execute("UPDATE caisses SET nom = ? WHERE caisse_id = ?", (body.nom.strip(), caisse_id))
    if body.actif is not None:
        conn.execute("UPDATE caisses SET actif = ? WHERE caisse_id = ?", (int(body.actif), caisse_id))
    conn.commit()
    return {"ok": True}
