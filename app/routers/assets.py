from datetime import date
from typing import Annotated, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.dependencies.auth import get_current_user
from app.dependencies.permissions import require_admin
from app.models.employee import Employee
from app.models.operations import CompanyAsset
from app.models.user import User
from app.schemas.operations import AssetAssignRequest, AssetCreate, AssetResponse

router = APIRouter()


def _serialize_asset(a: CompanyAsset) -> AssetResponse:
    return AssetResponse(
        id=a.id,
        asset_tag=a.asset_tag,
        name=a.name,
        category=a.category,
        serial_number=a.serial_number,
        status=a.status,
        assigned_to_employee_id=a.assigned_to_employee_id,
        assigned_employee_name=a.assigned_employee.full_name if a.assigned_employee else None,
        assigned_employee_code=a.assigned_employee.employee_code if a.assigned_employee else None,
        assigned_date=a.assigned_date,
        purchase_date=a.purchase_date,
        purchase_cost=a.purchase_cost,
        notes=a.notes,
        created_at=a.created_at,
    )


@router.get("", response_model=list[AssetResponse])
def list_assets(
    current_user: Annotated[User, Depends(require_admin)],
    db: Session = Depends(get_db),
    status_filter: Optional[str] = Query(default=None),
):
    query = (
        db.query(CompanyAsset)
        .options(joinedload(CompanyAsset.assigned_employee))
        .filter(CompanyAsset.organization_id == current_user.organization_id)
    )
    if status_filter:
        query = query.filter(CompanyAsset.status == status_filter.upper())
    rows = query.order_by(CompanyAsset.created_at.desc()).all()
    return [_serialize_asset(a) for a in rows]


@router.get("/me", response_model=list[AssetResponse])
def list_my_assets(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    if not current_user.employee:
        return []
    rows = (
        db.query(CompanyAsset)
        .options(joinedload(CompanyAsset.assigned_employee))
        .filter(
            CompanyAsset.organization_id == current_user.organization_id,
            CompanyAsset.assigned_to_employee_id == current_user.employee.id,
        )
        .order_by(CompanyAsset.created_at.desc())
        .all()
    )
    return [_serialize_asset(a) for a in rows]


@router.post("", response_model=AssetResponse, status_code=status.HTTP_201_CREATED)
def create_asset(
    payload: AssetCreate,
    current_user: Annotated[User, Depends(require_admin)],
    db: Session = Depends(get_db),
):
    existing = db.query(CompanyAsset).filter(CompanyAsset.asset_tag == payload.asset_tag.strip().upper()).first()
    if existing:
        raise HTTPException(status_code=409, detail="Asset tag already exists.")

    asset_status = "ASSIGNED" if payload.assigned_to_employee_id else "AVAILABLE"
    asset = CompanyAsset(
        organization_id=current_user.organization_id,
        asset_tag=payload.asset_tag.strip().upper(),
        name=payload.name.strip(),
        category=payload.category,
        serial_number=payload.serial_number,
        status=asset_status,
        assigned_to_employee_id=payload.assigned_to_employee_id,
        assigned_date=date.today() if payload.assigned_to_employee_id else None,
        purchase_date=payload.purchase_date,
        purchase_cost=payload.purchase_cost,
        notes=payload.notes,
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return _serialize_asset(asset)


@router.patch("/{asset_id}/assign", response_model=AssetResponse)
def assign_or_return_asset(
    asset_id: int,
    payload: AssetAssignRequest,
    current_user: Annotated[User, Depends(require_admin)],
    db: Session = Depends(get_db),
):
    asset = (
        db.query(CompanyAsset)
        .options(joinedload(CompanyAsset.assigned_employee))
        .filter(CompanyAsset.id == asset_id, CompanyAsset.organization_id == current_user.organization_id)
        .first()
    )
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found.")

    if payload.employee_id is not None:
        emp = (
            db.query(Employee)
            .filter(Employee.id == payload.employee_id, Employee.organization_id == current_user.organization_id)
            .first()
        )
        if not emp:
            raise HTTPException(status_code=404, detail="Target employee not found.")
        asset.assigned_to_employee_id = emp.id
        asset.assigned_date = date.today()
        asset.status = payload.status or "ASSIGNED"
    else:
        asset.assigned_to_employee_id = None
        asset.assigned_date = None
        asset.status = payload.status or "AVAILABLE"

    if payload.notes is not None:
        asset.notes = payload.notes
    db.commit()
    db.refresh(asset)
    return _serialize_asset(asset)


@router.delete("/{asset_id}")
def delete_asset(
    asset_id: int,
    current_user: Annotated[User, Depends(require_admin)],
    db: Session = Depends(get_db),
):
    asset = (
        db.query(CompanyAsset)
        .filter(CompanyAsset.id == asset_id, CompanyAsset.organization_id == current_user.organization_id)
        .first()
    )
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found.")
    db.delete(asset)
    db.commit()
    return {"deleted": True, "asset_id": asset_id}
