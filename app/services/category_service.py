from typing import List, Tuple, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_
from fastapi import HTTPException, status
from app.models.category import Category
from app.models.medicine import Medicine
from app.schemas.category import CategoryCreate, CategoryUpdate


def get_categories(
    db: Session,
    skip: int = 0,
    limit: int = 50,
    search: Optional[str] = None,
    is_active: Optional[bool] = None,
) -> Tuple[List[Category], int]:
    query = db.query(Category)
    if is_active is not None:
        query = query.filter(Category.is_active == is_active)
    if search:
        search_fmt = f"%{search}%"
        query = query.filter(
            or_(Category.name.ilike(search_fmt), Category.description.ilike(search_fmt))
        )
    total = query.count()
    items = query.order_by(Category.name.asc()).offset(skip).limit(limit).all()
    return items, total


def get_category_by_id(db: Session, category_id: int) -> Category:
    category = db.query(Category).filter(Category.id == category_id).first()
    if not category:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Category with ID {category_id} not found."
        )
    return category


def create_category(db: Session, category_in: CategoryCreate) -> Category:
    existing = db.query(Category).filter(Category.name.ilike(category_in.name.strip())).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Category '{category_in.name}' already exists."
        )
    category = Category(
        name=category_in.name.strip(),
        description=category_in.description.strip() if category_in.description else None,
        is_active=True
    )
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


def update_category(db: Session, category_id: int, category_in: CategoryUpdate) -> Category:
    category = get_category_by_id(db, category_id)
    if category_in.name is not None and category_in.name.strip() != category.name:
        existing = db.query(Category).filter(
            Category.name.ilike(category_in.name.strip()),
            Category.id != category_id
        ).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Another category with name '{category_in.name}' already exists."
            )
        category.name = category_in.name.strip()
    if category_in.description is not None:
        category.description = category_in.description.strip() if category_in.description else None
    if category_in.is_active is not None:
        category.is_active = category_in.is_active

    db.commit()
    db.refresh(category)
    return category


def delete_or_deactivate_category(db: Session, category_id: int) -> bool:
    category = get_category_by_id(db, category_id)
    attached = db.query(Medicine).filter(Medicine.category_id == category_id).count()
    if attached > 0:
        category.is_active = False
        db.commit()
        return False
    db.delete(category)
    db.commit()
    return True
