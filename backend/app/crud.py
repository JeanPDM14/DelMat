"""Capa CRUD generica y especifica de DelMat.

Endurecido en auditoria 2026-05-26:
- Acepta `audit_user_id` y `audit_organization_id` para auditoria multi-tenant correcta.
- Sanitiza datos antes de auditar (sin contrasenas / secretos).
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Type

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from . import models, schemas
from .security import hash_password


# ---------------------------------------------------------------------------
# Helpers CRUD genericos
# ---------------------------------------------------------------------------


def list_records(db: Session, model: Type[models.Base], skip: int = 0, limit: int = 100):
    query = db.query(model)
    if hasattr(model, "deleted_at"):
        query = query.filter(model.deleted_at.is_(None))
    return query.order_by(model.id.desc()).offset(skip).limit(limit).all()


def get_record(db: Session, model: Type[models.Base], record_id: int):
    query = db.query(model).filter(model.id == record_id)
    if hasattr(model, "deleted_at"):
        query = query.filter(model.deleted_at.is_(None))
    record = query.first()
    if record is None:
        raise HTTPException(status_code=404, detail=f"{model.__name__} not found")
    return record


def create_record(
    db: Session,
    model: Type[models.Base],
    payload: dict[str, Any],
    audit: bool = True,
    audit_user_id: int | None = None,
    audit_organization_id: int | None = None,
):
    record = model(**payload)
    db.add(record)
    db.commit()
    db.refresh(record)
    if audit and model is not models.AuditLog:
        org_id = audit_organization_id or _resolve_org_id_from_record(record)
        create_audit_log(
            db,
            action="create",
            entity_name=model.__name__,
            entity_id=str(record.id),
            after_data=payload,
            user_id=audit_user_id,
            organization_id=org_id,
        )
    return record


def update_record(
    db: Session,
    model: Type[models.Base],
    record_id: int,
    payload: dict[str, Any],
    audit_user_id: int | None = None,
):
    record = get_record(db, model, record_id)
    before = model_to_dict(record)
    for key, value in payload.items():
        if hasattr(record, key):
            setattr(record, key, value)
    db.commit()
    db.refresh(record)
    create_audit_log(
        db,
        action="update",
        entity_name=model.__name__,
        entity_id=str(record.id),
        before_data=before,
        after_data=payload,
        user_id=audit_user_id,
        organization_id=_resolve_org_id_from_record(record),
    )
    return record


def soft_delete_record(
    db: Session,
    model: Type[models.Base],
    record_id: int,
    audit_user_id: int | None = None,
):
    record = get_record(db, model, record_id)
    if not hasattr(record, "deleted_at"):
        raise HTTPException(status_code=400, detail="This resource does not support soft delete")
    before = model_to_dict(record)
    record.deleted_at = datetime.now(timezone.utc)
    db.commit()
    create_audit_log(
        db,
        action="soft_delete",
        entity_name=model.__name__,
        entity_id=str(record.id),
        before_data=before,
        user_id=audit_user_id,
        organization_id=_resolve_org_id_from_record(record),
    )
    return {"status": "voided", "id": record_id}


def _resolve_org_id_from_record(record: Any) -> int | None:
    return getattr(record, "organization_id", None)


# ---------------------------------------------------------------------------
# Pacientes
# ---------------------------------------------------------------------------


def create_patient(db: Session, patient: schemas.PatientCreate, audit_user_id: int | None = None):
    data = patient.model_dump()
    if not data.get("medical_record_number"):
        next_id = (db.query(func.count(models.Patient.id)).scalar() or 0) + 1
        data["medical_record_number"] = f"HC-{next_id:06d}"
    return create_record(
        db,
        models.Patient,
        data,
        audit_user_id=audit_user_id,
        audit_organization_id=data.get("organization_id"),
    )


# ---------------------------------------------------------------------------
# Usuarios y RBAC
# ---------------------------------------------------------------------------


def create_user(db: Session, user: schemas.UserCreate, audit_user_id: int | None = None):
    data = user.model_dump()
    ensure_unique_user_email(db, data["email"])
    password = data.pop("password")
    data["hashed_password"] = hash_password(password)
    record = create_record(db, models.User, data, audit=False)
    create_audit_log(
        db,
        action="create_user",
        entity_name="User",
        entity_id=str(record.id),
        after_data=sanitize_user_audit_data(record),
        user_id=audit_user_id,
        organization_id=data.get("organization_id"),
    )
    return record


def ensure_unique_user_email(db: Session, email: str, user_id: int | None = None) -> None:
    query = db.query(models.User).filter(models.User.email == email)
    if user_id is not None:
        query = query.filter(models.User.id != user_id)
    if query.first():
        raise HTTPException(status_code=409, detail="Email already registered")


def get_user_any_status(db: Session, user_id: int) -> models.User:
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


def serialize_permission(permission: models.Permission) -> dict[str, Any]:
    return {
        "id": permission.id,
        "code": permission.code,
        "description": permission.description,
        "module": permission.module,
        "created_at": permission.created_at,
        "updated_at": permission.updated_at,
        "deleted_at": permission.deleted_at,
    }


def sanitize_user_audit_data(user_or_data: models.User | dict[str, Any]) -> dict[str, Any]:
    data = model_to_dict(user_or_data) if not isinstance(user_or_data, dict) else dict(user_or_data)
    for sensitive in ("hashed_password", "password", "client_secret", "access_token", "refresh_token"):
        data.pop(sensitive, None)
    return data


def get_role_permissions(db: Session, role_id: int) -> list[models.Permission]:
    return (
        db.query(models.Permission)
        .join(models.RolePermission, models.RolePermission.permission_id == models.Permission.id)
        .filter(models.RolePermission.role_id == role_id, models.RolePermission.deleted_at.is_(None))
        .order_by(models.Permission.module.asc(), models.Permission.code.asc())
        .all()
    )


def serialize_role(db: Session, role: models.Role) -> dict[str, Any]:
    return {
        "id": role.id,
        "organization_id": role.organization_id,
        "name": role.name,
        "description": role.description,
        "scope": role.scope,
        "is_system": role.is_system,
        "created_at": role.created_at,
        "updated_at": role.updated_at,
        "deleted_at": role.deleted_at,
        "permissions": [serialize_permission(permission) for permission in get_role_permissions(db, role.id)],
    }


def get_user_roles(db: Session, user_id: int) -> list[dict[str, Any]]:
    roles = (
        db.query(models.Role, models.UserRole.branch_id)
        .join(models.UserRole, models.UserRole.role_id == models.Role.id)
        .filter(models.UserRole.user_id == user_id, models.UserRole.deleted_at.is_(None), models.Role.deleted_at.is_(None))
        .order_by(models.Role.name.asc())
        .all()
    )
    return [
        {
            "id": role.id,
            "name": role.name,
            "scope": role.scope,
            "branch_id": branch_id,
            "is_system": role.is_system,
        }
        for role, branch_id in roles
    ]


def get_effective_permissions(db: Session, user_id: int) -> schemas.UserEffectivePermissions:
    get_user_any_status(db, user_id)
    permissions = (
        db.query(models.Permission)
        .join(models.RolePermission, models.RolePermission.permission_id == models.Permission.id)
        .join(models.UserRole, models.UserRole.role_id == models.RolePermission.role_id)
        .filter(
            models.UserRole.user_id == user_id,
            models.UserRole.deleted_at.is_(None),
            models.RolePermission.deleted_at.is_(None),
            models.Permission.deleted_at.is_(None),
        )
        .order_by(models.Permission.module.asc(), models.Permission.code.asc())
        .distinct()
        .all()
    )
    permission_reads = [schemas.PermissionRead.model_validate(permission) for permission in permissions]
    return schemas.UserEffectivePermissions(
        user_id=user_id,
        roles=get_user_roles(db, user_id),
        permissions=permission_reads,
        permission_codes=[permission.code for permission in permissions],
    )


def serialize_user(db: Session, user: models.User) -> dict[str, Any]:
    effective = get_effective_permissions(db, user.id)
    return {
        "id": user.id,
        "created_at": user.created_at,
        "updated_at": user.updated_at,
        "deleted_at": user.deleted_at,
        "organization_id": user.organization_id,
        "branch_id": user.branch_id,
        "email": user.email,
        "full_name": user.full_name,
        "role_title": user.role_title,
        "license_number": user.license_number,
        "specialty": user.specialty,
        "phone": user.phone,
        "two_factor_enabled": user.two_factor_enabled,
        "is_active": user.is_active,
        "roles": effective.roles,
        "effective_permissions": effective.permission_codes,
    }


def list_users_with_roles(db: Session, skip: int = 0, limit: int = 100) -> list[dict[str, Any]]:
    users = db.query(models.User).order_by(models.User.id.desc()).offset(skip).limit(limit).all()
    return [serialize_user(db, user) for user in users]


def get_user_with_roles(db: Session, user_id: int) -> dict[str, Any]:
    return serialize_user(db, get_user_any_status(db, user_id))


def update_user(
    db: Session,
    user_id: int,
    payload: schemas.UserUpdate,
    audit_user_id: int | None = None,
) -> dict[str, Any]:
    user = get_user_any_status(db, user_id)
    data = payload.model_dump(exclude_unset=True)
    if "email" in data and data["email"]:
        ensure_unique_user_email(db, data["email"], user_id)
    before = sanitize_user_audit_data(user)
    if data.get("is_active") is True:
        user.deleted_at = None
    if data.get("is_active") is False:
        user.deleted_at = datetime.now(timezone.utc)
    for key, value in data.items():
        if hasattr(user, key):
            setattr(user, key, value)
    db.commit()
    db.refresh(user)
    create_audit_log(
        db,
        action="update_user",
        entity_name="User",
        entity_id=str(user.id),
        before_data=before,
        after_data=sanitize_user_audit_data(data),
        user_id=audit_user_id,
        organization_id=user.organization_id,
    )
    return serialize_user(db, user)


def deactivate_user(db: Session, user_id: int, audit_user_id: int | None = None) -> dict[str, Any]:
    user = get_user_any_status(db, user_id)
    before = sanitize_user_audit_data(user)
    user.is_active = False
    user.deleted_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)
    create_audit_log(
        db,
        action="deactivate_user",
        entity_name="User",
        entity_id=str(user.id),
        before_data=before,
        after_data={"is_active": False},
        user_id=audit_user_id,
        organization_id=user.organization_id,
    )
    return serialize_user(db, user)


def change_user_password(
    db: Session,
    user_id: int,
    payload: schemas.PasswordChangeRequest,
    audit_user_id: int | None = None,
) -> dict[str, str]:
    user = get_user_any_status(db, user_id)
    user.hashed_password = hash_password(payload.new_password)
    db.commit()
    create_audit_log(
        db,
        action="change_user_password",
        entity_name="User",
        entity_id=str(user.id),
        after_data={"password_changed": True},
        user_id=audit_user_id,
        organization_id=user.organization_id,
    )
    return {"status": "password_changed", "id": str(user.id)}


def assign_user_roles(
    db: Session,
    user_id: int,
    payload: schemas.UserRoleAssignment,
    audit_user_id: int | None = None,
) -> dict[str, Any]:
    user = get_user_any_status(db, user_id)
    role_ids = sorted(set(payload.role_ids))
    roles = (
        db.query(models.Role)
        .filter(models.Role.id.in_(role_ids), models.Role.deleted_at.is_(None))
        .all()
        if role_ids
        else []
    )
    if len(roles) != len(role_ids):
        raise HTTPException(status_code=404, detail="One or more roles were not found")
    if payload.branch_id is not None:
        get_record(db, models.ClinicBranch, payload.branch_id)
    before = {"roles": get_user_roles(db, user_id)}
    db.query(models.UserRole).filter(models.UserRole.user_id == user_id).delete()
    for role_id in role_ids:
        db.add(models.UserRole(user_id=user_id, role_id=role_id, branch_id=payload.branch_id or user.branch_id))
    if roles:
        user.role_title = roles[0].name
    db.commit()
    create_audit_log(
        db,
        action="assign_user_roles",
        entity_name="User",
        entity_id=str(user_id),
        before_data=before,
        after_data={"role_ids": role_ids, "branch_id": payload.branch_id},
        user_id=audit_user_id,
        organization_id=user.organization_id,
    )
    return serialize_user(db, get_user_any_status(db, user_id))


def list_roles_with_permissions(db: Session, skip: int = 0, limit: int = 100) -> list[dict[str, Any]]:
    roles = (
        db.query(models.Role)
        .filter(models.Role.deleted_at.is_(None))
        .order_by(models.Role.name.asc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return [serialize_role(db, role) for role in roles]


def get_role_with_permissions(db: Session, role_id: int) -> dict[str, Any]:
    return serialize_role(db, get_record(db, models.Role, role_id))


def update_role(
    db: Session,
    role_id: int,
    payload: schemas.RoleUpdate,
    audit_user_id: int | None = None,
) -> dict[str, Any]:
    role = get_record(db, models.Role, role_id)
    data = payload.model_dump(exclude_unset=True)
    protected_fields = {"name", "scope", "is_system"}
    if role.is_system and protected_fields.intersection(data):
        raise HTTPException(status_code=400, detail="System role identity cannot be modified")
    before = model_to_dict(role)
    for key, value in data.items():
        if hasattr(role, key):
            setattr(role, key, value)
    db.commit()
    db.refresh(role)
    create_audit_log(
        db,
        action="update_role",
        entity_name="Role",
        entity_id=str(role.id),
        before_data=before,
        after_data=data,
        user_id=audit_user_id,
        organization_id=role.organization_id,
    )
    return serialize_role(db, role)


def assign_role_permissions(
    db: Session,
    role_id: int,
    payload: schemas.RolePermissionUpdate,
    audit_user_id: int | None = None,
) -> dict[str, Any]:
    role = get_record(db, models.Role, role_id)
    permission_ids = sorted(set(payload.permission_ids))
    permissions = (
        db.query(models.Permission)
        .filter(models.Permission.id.in_(permission_ids), models.Permission.deleted_at.is_(None))
        .all()
        if permission_ids
        else []
    )
    if len(permissions) != len(permission_ids):
        raise HTTPException(status_code=404, detail="One or more permissions were not found")
    before = {"permissions": [permission.code for permission in get_role_permissions(db, role_id)]}
    db.query(models.RolePermission).filter(models.RolePermission.role_id == role_id).delete()
    for permission_id in permission_ids:
        db.add(models.RolePermission(role_id=role_id, permission_id=permission_id))
    db.commit()
    create_audit_log(
        db,
        action="assign_role_permissions",
        entity_name="Role",
        entity_id=str(role.id),
        before_data=before,
        after_data={"permission_ids": permission_ids},
        user_id=audit_user_id,
        organization_id=role.organization_id,
    )
    return serialize_role(db, role)


# ---------------------------------------------------------------------------
# Paciente: vista integral
# ---------------------------------------------------------------------------


def get_patient_summary(db: Session, patient_id: int):
    patient = get_record(db, models.Patient, patient_id)
    return {
        "patient": patient,
        "contacts": db.query(models.PatientContact).filter(models.PatientContact.patient_id == patient_id).all(),
        "vital_signs": db.query(models.VitalSigns)
        .filter(models.VitalSigns.patient_id == patient_id)
        .order_by(models.VitalSigns.id.desc())
        .limit(10)
        .all(),
        "histories": db.query(models.MedicalHistory).filter(models.MedicalHistory.patient_id == patient_id).all(),
        "allergies": db.query(models.Allergy).filter(models.Allergy.patient_id == patient_id).all(),
        "diagnoses": db.query(models.Diagnosis).filter(models.Diagnosis.patient_id == patient_id).all(),
        "medications": db.query(models.Medication)
        .filter(models.Medication.patient_id == patient_id, models.Medication.active.is_(True))
        .all(),
        "notes": db.query(models.ClinicalNote)
        .filter(models.ClinicalNote.patient_id == patient_id)
        .order_by(models.ClinicalNote.id.desc())
        .limit(10)
        .all(),
        "files": db.query(models.FileAttachment)
        .filter(models.FileAttachment.patient_id == patient_id)
        .order_by(models.FileAttachment.id.desc())
        .limit(20)
        .all(),
        "appointments": db.query(models.Appointment)
        .filter(models.Appointment.patient_id == patient_id)
        .order_by(models.Appointment.start_time.desc())
        .limit(20)
        .all(),
    }


def dashboard_overview(db: Session):
    patients = db.query(func.count(models.Patient.id)).filter(models.Patient.deleted_at.is_(None)).scalar() or 0
    appointments_today = db.query(func.count(models.Appointment.id)).scalar() or 0
    consultations_month = db.query(func.count(models.Consultation.id)).scalar() or 0
    revenue_month = db.query(func.coalesce(func.sum(models.Invoice.total), 0)).scalar() or 0
    open_leads = (
        db.query(func.count(models.CRMLead.id))
        .filter(models.CRMLead.status.in_(["nuevo", "contactado", "recontactar"]))
        .scalar()
        or 0
    )
    beds_total = db.query(func.count(models.Bed.id)).scalar() or 0
    beds_occupied = db.query(func.count(models.Bed.id)).filter(models.Bed.status == "ocupada").scalar() or 0

    appointment_rows = (
        db.query(models.Appointment.status, func.count(models.Appointment.id))
        .group_by(models.Appointment.status)
        .all()
    )
    diagnosis_rows = (
        db.query(models.Diagnosis.code, models.Diagnosis.description, func.count(models.Diagnosis.id))
        .group_by(models.Diagnosis.code, models.Diagnosis.description)
        .limit(6)
        .all()
    )

    return {
        "patients": patients,
        "appointments_today": appointments_today,
        "consultations_month": consultations_month,
        "revenue_month": revenue_month,
        "open_leads": open_leads,
        "bed_occupancy_rate": round((beds_occupied / beds_total) * 100, 2) if beds_total else 0,
        "appointment_statuses": {status: count for status, count in appointment_rows},
        "frequent_diagnoses": [
            {"code": code, "description": description, "count": count}
            for code, description, count in diagnosis_rows
        ],
        "revenue_by_branch": [{"branch": "Sede Central", "amount": revenue_month}],
    }


# ---------------------------------------------------------------------------
# Audit log
# ---------------------------------------------------------------------------


def create_audit_log(
    db: Session,
    action: str,
    entity_name: str,
    entity_id: str,
    patient_id: int | None = None,
    user_id: int | None = None,
    branch_id: int | None = None,
    organization_id: int | None = None,
    before_data: dict[str, Any] | None = None,
    after_data: dict[str, Any] | None = None,
):
    # Si no se especifica organization_id, intenta derivarlo del actor.
    if organization_id is None and user_id is not None:
        actor = db.query(models.User).filter(models.User.id == user_id).first()
        if actor:
            organization_id = actor.organization_id
    if organization_id is None:
        organization_id = 1  # fallback: organizacion por defecto (logged)

    audit = models.AuditLog(
        organization_id=organization_id,
        branch_id=branch_id,
        user_id=user_id,
        patient_id=patient_id,
        action=action,
        entity_name=entity_name,
        entity_id=entity_id,
        before_data=json_safe(_redact_secrets(before_data or {})),
        after_data=json_safe(_redact_secrets(after_data or {})),
    )
    db.add(audit)
    db.commit()
    return audit


_SECRET_KEYS = {
    "password",
    "new_password",
    "old_password",
    "hashed_password",
    "client_secret",
    "secret",
    "access_token",
    "refresh_token",
    "token",
    "api_key",
}


def _redact_secrets(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: ("[REDACTED]" if key.lower() in _SECRET_KEYS else _redact_secrets(val))
            for key, val in value.items()
        }
    if isinstance(value, list):
        return [_redact_secrets(item) for item in value]
    return value


def json_safe(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [json_safe(item) for item in value]
    return value


def model_to_dict(record: Any) -> dict[str, Any]:
    return {column.name: getattr(record, column.name) for column in record.__table__.columns}
