import ast
import csv
import io
import json
import math
import uuid
from sqlalchemy import delete, func, select
from app.db.database import SessionLocal
from app.db.models import (
    ActiveLearningItem,
    ActivityLog,
    Alert,
    AnalysisRun,
    Comment,
    ModelRun,
    Observation,
    Planet,
    SavedTarget,
    TessCandidate,
    User,
)
from app.science.habitability import classify_hz, compute_esi


def _f(v):
    if v in (None, "") or isinstance(v, bool):
        return None
    try:
        n = float(v)
        return n if math.isfinite(n) else None
    except (TypeError, ValueError):
        return None


def _first_present(data: dict, *keys):
    for k in keys:
        if k in data and data[k] not in (None, ""):
            return data[k]
    return None


def _parse_payload(raw: str | None) -> dict:
    if not raw:
        return {}
    try:
        obj = json.loads(raw)
        return obj if isinstance(obj, dict) else {}
    except json.JSONDecodeError:
        try:
            obj = ast.literal_eval(raw)
            return obj if isinstance(obj, dict) else {}
        except Exception:
            return {}


def _safe_csv_cell(v):
    s = "" if v is None else str(v)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


def ensure_user(email, password_hash, display_name="Researcher", role="researcher", user_id=None):
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == email.strip().lower()))
        if not u:
            u = User(
                id=user_id or uuid.uuid4().hex,
                email=email.strip().lower(),
                password_hash=password_hash,
                display_name=display_name,
                role=role,
            )
            db.add(u)
            db.commit()
            db.refresh(u)
        return u


def user_by_email(email):
    with SessionLocal() as db:
        return db.scalar(select(User).where(User.email == email.strip().lower()))


def user_by_id(uid):
    with SessionLocal() as db:
        return db.get(User, uid)


def log_activity(uid, action, detail=""):
    with SessionLocal() as db:
        db.add(ActivityLog(user_id=uid, action=action, detail=detail))
        db.commit()


def upsert_planet(data, source="NASA"):
    name = str(data.get("pl_name") or data.get("name") or "").strip()
    if not name:
        raise ValueError("Planet name (pl_name or name) is required")
    with SessionLocal() as db:
        p = db.scalar(select(Planet).where(Planet.name == name)) or Planet(name=name)
        p.host_star = data.get("hostname") or data.get("host_star") or p.host_star
        p.radius_earth = _f(_first_present(data, "pl_rade", "radius_earth"))
        p.mass_earth = _f(_first_present(data, "pl_masse", "mass_earth"))
        p.orbital_period_days = _f(_first_present(data, "pl_orbper", "orbital_period_days"))
        p.equilibrium_temp_k = _f(_first_present(data, "pl_eqt", "equilibrium_temp_k"))
        p.stellar_flux = _f(_first_present(data, "pl_insol", "stellar_flux"))
        p.source = source
        p.payload_json = json.dumps(data, default=str)
        db.add(p)
        db.commit()
        db.refresh(p)
        return p


def update_planet_by_id(planet_id: int, data: dict, source: str = "COSMOS user"):
    with SessionLocal() as db:
        p = db.get(Planet, planet_id)
        if not p:
            return None
        payload = _parse_payload(p.payload_json)
        payload.update(data)
        new_name = str(payload.get("pl_name") or payload.get("name") or p.name).strip()
        p.name = new_name or p.name
        payload["pl_name"] = p.name
        p.host_star = payload.get("hostname") or payload.get("host_star") or p.host_star
        p.radius_earth = _f(_first_present(payload, "pl_rade", "radius_earth"))
        p.mass_earth = _f(_first_present(payload, "pl_masse", "mass_earth"))
        p.orbital_period_days = _f(_first_present(payload, "pl_orbper", "orbital_period_days"))
        p.equilibrium_temp_k = _f(_first_present(payload, "pl_eqt", "equilibrium_temp_k"))
        p.stellar_flux = _f(_first_present(payload, "pl_insol", "stellar_flux"))
        p.source = source
        p.payload_json = json.dumps(payload, default=str)
        db.commit()
        db.refresh(p)
        return p


def _normalize_planet_row(p: Planet) -> dict:
    payload = _parse_payload(p.payload_json)
    out = dict(payload)
    out.setdefault("pl_name", p.name)
    out.setdefault("hostname", p.host_star)
    if p.radius_earth is not None:
        out["pl_rade"] = p.radius_earth
    elif out.get("pl_rade") not in (None, ""):
        out["pl_rade"] = _f(out.get("pl_rade"))
    if p.mass_earth is not None:
        out["pl_masse"] = p.mass_earth
    elif out.get("pl_masse") not in (None, ""):
        out["pl_masse"] = _f(out.get("pl_masse"))
    if p.orbital_period_days is not None:
        out["pl_orbper"] = p.orbital_period_days
    elif out.get("pl_orbper") not in (None, ""):
        out["pl_orbper"] = _f(out.get("pl_orbper"))
    if p.equilibrium_temp_k is not None:
        out["pl_eqt"] = p.equilibrium_temp_k
    if p.stellar_flux is not None:
        out["pl_insol"] = p.stellar_flux
    teff = _f(out.get("st_teff")) or 5778.0
    out["esi_score"] = out.get("esi_score") if _f(out.get("esi_score")) is not None else compute_esi(
        _f(out.get("pl_rade")), _f(out.get("pl_insol")), _f(out.get("pl_eqt")), _f(out.get("pl_masse"))
    )
    out["hz_class"] = out.get("hz_class") or classify_hz(
        _f(out.get("pl_insol")), _f(out.get("pl_eqt")), teff
    )
    out["db_id"] = p.id
    out["source"] = p.source
    return out


def list_planets(query=None, limit=50, offset=0):
    with SessionLocal() as db:
        q = select(Planet).order_by(Planet.name).offset(offset).limit(limit)
        if query:
            q = select(Planet).where(Planet.name.ilike(f"%{query}%")).order_by(Planet.name).offset(offset).limit(limit)
        return [_normalize_planet_row(p) for p in db.scalars(q).all()]


def count_planets(query=None):
    with SessionLocal() as db:
        q = select(func.count(Planet.id))
        if query:
            q = q.where(Planet.name.ilike(f"%{query}%"))
        return db.scalar(q) or 0


def save_analysis(target_name, result, user_id=None):
    prov = result.setdefault("provenance", {})
    aid = prov.get("analysis_id") or uuid.uuid4().hex
    prov["analysis_id"] = aid
    score = float(result.get("candidate_assessment", {}).get("score", 0) or 0)
    label = result.get("candidate_assessment", {}).get("label", "Assessment")
    with SessionLocal() as db:
        existing = db.get(AnalysisRun, aid)
        public_token = (
            existing.public_token if existing and existing.public_token else prov.get("public_token") or uuid.uuid4().hex
        )
        prov["public_token"] = public_token
        db.merge(
            AnalysisRun(
                id=aid,
                user_id=user_id,
                target_name=target_name,
                score=score,
                label=label,
                public_token=public_token,
                result_json=json.dumps(result, default=str),
            )
        )
        db.commit()
    return aid


def get_analysis_record(aid):
    with SessionLocal() as db:
        r = db.get(AnalysisRun, aid)
        if not r:
            return None
        return {
            "id": r.id,
            "user_id": r.user_id,
            "target_name": r.target_name,
            "score": r.score,
            "label": r.label,
            "public_token": r.public_token,
            "result": json.loads(r.result_json),
        }


def get_analysis(aid):
    rec = get_analysis_record(aid)
    return rec["result"] if rec else None


def recent_analyses(user_id=None, limit=20, offset=0):
    with SessionLocal() as db:
        q = select(AnalysisRun).order_by(AnalysisRun.created_at.desc()).offset(offset).limit(limit)
        if user_id:
            q = q.where(AnalysisRun.user_id == user_id)
        return [
            {
                "id": r.id,
                "target_name": r.target_name,
                "score": r.score,
                "label": r.label,
                "created_at": r.created_at.isoformat(),
            }
            for r in db.scalars(q).all()
        ]


def count_analyses(user_id=None):
    with SessionLocal() as db:
        q = select(func.count(AnalysisRun.id))
        if user_id:
            q = q.where(AnalysisRun.user_id == user_id)
        return db.scalar(q) or 0


def save_observation(target_name, source, observation_type, status="Observed", metadata=None, planet_id=None):
    with SessionLocal() as db:
        r = Observation(
            target_name=target_name,
            source=source,
            observation_type=observation_type,
            status=status,
            metadata_json=json.dumps(metadata or {}, default=str),
            planet_id=planet_id,
        )
        db.add(r)
        db.commit()
        db.refresh(r)
        return r.id


def save_model_run(aid, name, version, metrics):
    with SessionLocal() as db:
        db.add(
            ModelRun(
                id=uuid.uuid4().hex,
                analysis_id=aid,
                model_name=name,
                model_version=version,
                metrics_json=json.dumps(metrics or {}, default=str),
            )
        )
        db.commit()


def save_target(uid, name, planet_id=None):
    with SessionLocal() as db:
        existing = db.scalar(
            select(SavedTarget).where(SavedTarget.user_id == uid, SavedTarget.target_name == name)
        )
        if existing:
            return existing.id
        r = SavedTarget(user_id=uid, target_name=name, planet_id=planet_id)
        db.add(r)
        db.commit()
        db.refresh(r)
        return r.id


def saved_targets(uid, limit=50, offset=0):
    with SessionLocal() as db:
        rows = db.scalars(
            select(SavedTarget)
            .where(SavedTarget.user_id == uid)
            .order_by(SavedTarget.created_at.desc())
            .offset(offset)
            .limit(limit)
        ).all()
        return [
            {
                "id": r.id,
                "target_name": r.target_name,
                "planet_id": r.planet_id,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]


def delete_saved_target(uid, sid):
    with SessionLocal() as db:
        res = db.execute(delete(SavedTarget).where(SavedTarget.id == sid, SavedTarget.user_id == uid))
        db.commit()
        return (res.rowcount or 0) > 0


def add_comment(uid, target, body):
    with SessionLocal() as db:
        r = Comment(user_id=uid, target_name=target, body=body)
        db.add(r)
        db.commit()
        db.refresh(r)
        return {
            "id": r.id,
            "target_name": r.target_name,
            "body": r.body,
            "created_at": r.created_at.isoformat(),
        }


def comments(target):
    with SessionLocal() as db:
        rows = db.scalars(
            select(Comment).where(Comment.target_name == target).order_by(Comment.created_at.desc())
        ).all()
        return [
            {
                "id": r.id,
                "target_name": r.target_name,
                "body": r.body,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]


def create_alert(uid, target, alert_type="update"):
    with SessionLocal() as db:
        r = Alert(user_id=uid, target_name=target, alert_type=alert_type)
        db.add(r)
        db.commit()
        db.refresh(r)
        return r.id


def user_alerts(uid):
    with SessionLocal() as db:
        return [
            {"id": r.id, "target_name": r.target_name, "type": r.alert_type, "enabled": r.enabled}
            for r in db.scalars(select(Alert).where(Alert.user_id == uid)).all()
        ]


def user_activity(uid, limit=50):
    with SessionLocal() as db:
        rows = db.scalars(
            select(ActivityLog)
            .where(ActivityLog.user_id == uid)
            .order_by(ActivityLog.created_at.desc())
            .limit(limit)
        ).all()
        return [{"action": r.action, "detail": r.detail, "created_at": r.created_at.isoformat()} for r in rows]


def set_verification_token(uid, token):
    with SessionLocal() as db:
        u = db.get(User, uid)
        if not u:
            return False
        u.verification_token = token
        db.commit()
        return True


def verify_user_token(token):
    if not token or not token.strip():
        return False
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.verification_token == token))
        if not u:
            return False
        u.is_verified = True
        u.verification_token = None
        db.commit()
        return True


def set_reset_token(email, token):
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == email.strip().lower()))
        if not u:
            return False
        u.reset_token = token
        db.commit()
        return True


def reset_password(token, password_hash):
    if not token or not token.strip():
        return False
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.reset_token == token))
        if not u:
            return False
        u.password_hash = password_hash
        u.reset_token = None
        db.commit()
        return True


def public_analysis(token):
    if not token or not token.strip():
        return None
    with SessionLocal() as db:
        r = db.scalar(select(AnalysisRun).where(AnalysisRun.public_token == token))
        return json.loads(r.result_json) if r else None


def analysis_csv(aid):
    result = get_analysis(aid)
    if not result:
        return None
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["field", "value"])
    data = result.get("target_data") or result.get("properties") or {}
    for k, v in data.items():
        w.writerow([_safe_csv_cell(k), _safe_csv_cell(v)])
    return out.getvalue()


def analysis_trend(target_name, user_id=None, limit=20):
    with SessionLocal() as db:
        q = select(AnalysisRun).where(AnalysisRun.target_name == target_name)
        if user_id:
            q = q.where(AnalysisRun.user_id == user_id)
        rows = db.scalars(q.order_by(AnalysisRun.created_at.asc()).limit(limit)).all()
        return [{"id": r.id, "score": r.score, "created_at": r.created_at.isoformat()} for r in rows]


def summary(uid=None):
    with SessionLocal() as db:
        total_planets = int(db.scalar(select(func.count(Planet.id))) or 0)
        habitable_count = int(
            db.scalar(
                select(func.count(Planet.id)).where(
                    Planet.equilibrium_temp_k.between(180, 320)
                )
            )
            or 0
        )
        qa = select(func.count(AnalysisRun.id))
        qavg = select(func.avg(AnalysisRun.score))
        qrec = select(AnalysisRun).order_by(AnalysisRun.created_at.desc()).limit(5)
        if uid:
            qa = qa.where(AnalysisRun.user_id == uid)
            qavg = qavg.where(AnalysisRun.user_id == uid)
            qrec = qrec.where(AnalysisRun.user_id == uid)
        total = int(db.scalar(qa) or 0)
        avg = float(db.scalar(qavg) or 0)
        saved = int(db.scalar(select(func.count(SavedTarget.id)).where(SavedTarget.user_id == uid)) or 0) if uid else 0
        recent = [
            {
                "id": r.id,
                "target_name": r.target_name,
                "score": r.score,
                "label": r.label,
                "created_at": r.created_at.isoformat(),
            }
            for r in db.scalars(qrec).all()
        ]
    return {
        "total_planets": total_planets,
        "habitable_candidates": habitable_count,
        "total_analyses": total,
        "average_candidate_score": round(avg, 1),
        "saved_targets": saved,
        "recent": recent,
    }


def queue_active_learning(target, uncertainty, payload, priority=None):
    with SessionLocal() as db:
        r = ActiveLearningItem(
            target_name=target,
            uncertainty=float(uncertainty),
            priority=float(priority if priority is not None else uncertainty),
            payload_json=json.dumps(payload, default=str),
        )
        db.add(r)
        db.commit()
        db.refresh(r)
        return r.id


def active_learning_queue(limit=100):
    with SessionLocal() as db:
        rows = db.scalars(
            select(ActiveLearningItem).order_by(ActiveLearningItem.priority.desc()).limit(limit)
        ).all()
        return [
            {
                "id": r.id,
                "target_name": r.target_name,
                "uncertainty": r.uncertainty,
                "priority": r.priority,
                "status": r.status,
                "payload": json.loads(r.payload_json),
            }
            for r in rows
        ]


def list_tess_candidates(disposition=None, limit=50, offset=0):
    with SessionLocal() as db:
        q = select(TessCandidate).order_by(TessCandidate.esi_score.desc().nulls_last(), TessCandidate.toi.desc())
        if disposition:
            q = q.where(TessCandidate.disposition == disposition.strip().upper())
        q = q.offset(offset).limit(limit)
        rows = db.scalars(q).all()
        return [
            {
                "id": r.id,
                "toi": r.toi,
                "tid": r.tid,
                "pl_name": r.pl_name,
                "disposition": r.disposition,
                "orbital_period_days": r.orbital_period_days,
                "radius_earth": r.radius_earth,
                "equilibrium_temp_k": r.equilibrium_temp_k,
                "stellar_flux": r.stellar_flux,
                "transit_depth_ppm": r.transit_depth_ppm,
                "stellar_teff_k": r.stellar_teff_k,
                "esi_score": r.esi_score,
                "hz_class": r.hz_class,
                "fetched_at": r.fetched_at.isoformat() if r.fetched_at else None,
            }
            for r in rows
        ]


def count_tess_candidates(disposition=None):
    with SessionLocal() as db:
        q = select(func.count(TessCandidate.id))
        if disposition:
            q = q.where(TessCandidate.disposition == disposition.strip().upper())
        return int(db.scalar(q) or 0)


def top_habitable_local(limit=50):
    with SessionLocal() as db:
        rows = db.scalars(
            select(Planet)
            .where(Planet.radius_earth.is_not(None))
            .limit(500)
        ).all()
    normalized = [_normalize_planet_row(p) for p in rows]
    scored = [r for r in normalized if r.get("esi_score") is not None]
    scored.sort(key=lambda r: float(r.get("esi_score") or 0), reverse=True)
    return scored[:limit]
