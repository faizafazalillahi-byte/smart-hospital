from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_roles
from ..models import Department, Doctor, User
from ..schemas import DepartmentCreate, DepartmentOut

router = APIRouter(prefix="/departments", tags=["Departments"])

# Departments are the same for all hospitals (such as "Cardiology"). They can be filtered by hospital:
# ?hospital_id= returns only the departments that have doctors in that hospital.


@router.get("", response_model=list[DepartmentOut])
def list_departments(hospital_id: int | None = Query(default=None), db: Session = Depends(get_db)):
    """Departments (public). If a hospital is given, only that hospital's departments are returned."""
    query = select(Department).order_by(Department.name)
    if hospital_id is not None:
        query = query.where(Department.id.in_(select(Doctor.department_id).where(Doctor.hospital_id == hospital_id)))
    return db.scalars(query).all()


@router.post("", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED)
def create_department(data: DepartmentCreate, db: Session = Depends(get_db),
                      _admin: User = Depends(require_roles("admin", "super_admin"))):
    name = data.name.strip()
    if db.scalar(select(Department).where(Department.name == name)):
        raise HTTPException(status_code=400, detail="This department already exists.")
    dept = Department(name=name)
    db.add(dept)
    db.commit()
    db.refresh(dept)
    return dept


@router.patch("/{department_id}", response_model=DepartmentOut)
def rename_department(department_id: int, data: DepartmentCreate, db: Session = Depends(get_db),
                      _super: User = Depends(require_roles("super_admin"))):
    """Platform admin only: rename a department (this affects all hospitals)."""
    dept = db.get(Department, department_id)
    if dept is None:
        raise HTTPException(status_code=404, detail="Department not found.")
    name = data.name.strip()
    if db.scalar(select(Department).where(Department.name == name, Department.id != department_id)):
        raise HTTPException(status_code=400, detail="This department already exists.")
    dept.name = name
    db.commit()
    return dept


@router.delete("/{department_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_department(department_id: int, db: Session = Depends(get_db),
                      _super: User = Depends(require_roles("super_admin"))):
    """Platform admin only: only when no doctor is in this department."""
    dept = db.get(Department, department_id)
    if dept is None:
        raise HTTPException(status_code=404, detail="Department not found.")
    if db.scalar(select(Doctor.id).where(Doctor.department_id == department_id).limit(1)):
        raise HTTPException(status_code=400, detail="Doctors are assigned to this department. Move them first.")
    db.delete(dept)
    db.commit()
