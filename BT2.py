import re
from fastapi import FastAPI, HTTPException, Query, Status
from pydantic import BaseModel, Field, field_validator
from typing import Optional, List
from datetime import date
from enum import Enum

app = FastAPI(title="IT Asset Management API")

# --- ENUMS (Trạng thái cố định) ---
class AssetStatus(str, Enum):
    READY = "READY"
    ALLOCATED = "ALLOCATED"
    REPAIRING = "REPAIRING"
    SCRAPPED = "SCRAPPED"


# --- ASSET SCHEMAS (Tài sản thiết bị) ---
class AssetCreate(BaseModel):
    serial_number: str = Field(..., description="Mã thiết bị duy nhất")
    model: str = Field(..., min_length=2, max_length=255, description="Tên dòng máy/thiết bị từ 2-255 ký tự")
    stock_available: int = Field(..., ge=0, description="Số lượng tồn kho phải lớn hơn hoặc bằng 0")
    status: AssetStatus

class AssetUpdate(BaseModel):
    model: Optional[str] = Field(None, min_length=2, max_length=255)
    stock_available: Optional[int] = Field(None, ge=0)
    status: Optional[AssetStatus] = None

class AssetResponse(BaseModel):
    id: int
    serial_number: str
    model: str
    stock_available: int
    status: AssetStatus


# --- ALLOCATION SCHEMAS (Cấp phát thiết bị) ---
class AllocationCreate(BaseModel):
    asset_id: int
    employee_email: str
    allocated_quantity: int = Field(..., gt=0, description="Số lượng cấp phát phải lớn hơn 0")
    start_date: date
    duration_months: int = Field(..., ge=1, le=12, description="Thời gian mượn từ 1 đến 12 tháng")

    # Sử dụng Regex để kiểm tra định dạng email hợp lệ
    @field_validator('employee_email')
    @classmethod
    def validate_email(cls, v: str) -> str:
        email_regex = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
        if not re.match(email_regex, v):
            raise ValueError("Định dạng email của nhân viên không hợp lệ.")
        return v

class AllocationResponse(BaseModel):
    id: int
    asset_id: int
    employee_email: str
    allocated_quantity: int
    start_date: date
    duration_months: int
    
 # Đặt ngay dưới Bước 1

assets_db = [
    {"id": 1, "serial_number": "SN-MAC-01", "model": "MacBook Pro M3", "stock_available": 5, "status": AssetStatus.READY},
    {"id": 2, "serial_number": "SN-DELL-02", "model": "Dell UltraSharp 27", "stock_available": 10, "status": AssetStatus.READY},
    {"id": 3, "serial_number": "SN-THINK-03", "model": "ThinkPad X1 Carbon", "stock_available": 0, "status": AssetStatus.REPAIRING}
]

allocations_db = [
    {
        "id": 1,
        "asset_id": 1,
        "employee_email": "dev.nguyen@company.com",
        "allocated_quantity": 1,
        "start_date": date(2026, 7, 1),
        "duration_months": 12
    }
]

# Bộ đếm ID tự động tăng
asset_id_counter = 4
allocation_id_counter = 2

   # Đặt tiếp tục ở phía dưới Bước 2

# --- 3.1. Khai báo tài sản thiết bị mới ---
@app.post("/assets", response_model=AssetResponse, status_code=Status.HTTP_201_CREATED)
def create_asset(asset_data: AssetCreate):
    global asset_id_counter
    # Kiểm tra trùng serial_number (Unique)
    for a in assets_db:
        if a["serial_number"].upper() == asset_data.serial_number.upper():
            raise HTTPException(status_code=400, detail="Serial number already exists.")
            
    new_asset = asset_data.model_dump()
    new_asset["id"] = asset_id_counter
    assets_db.append(new_asset)
    asset_id_counter += 1
    return new_asset


# --- 3.2. Xem toàn bộ danh mục tài sản (Tìm kiếm & Lọc nâng cao) ---
@app.get("/assets", response_model=List[AssetResponse])
def get_assets(
    keyword: Optional[str] = Query(None, description="Tìm kiếm theo serial_number hoặc model"),
    status: Optional[AssetStatus] = Query(None, description="Lọc theo trạng thái phần cứng"),
    min_stock: Optional[int] = Query(None, description="Lọc số lượng tồn kho khả dụng tối thiểu")
):
    results = assets_db
    if keyword:
        keyword_lower = keyword.lower()
        results = [
            a for a in results 
            if keyword_lower in a["model"].lower() or keyword_lower in a["serial_number"].lower()
        ]
    if status:
        results = [a for a in results if a["status"] == status]
    if min_stock is not None:
        results = [a for a in results if a["stock_available"] >= min_stock]
    return results


# --- 3.3. Lấy thông tin chi tiết một tài sản ---
@app.get("/assets/{asset_id}", response_model=AssetResponse)
def get_asset_by_id(asset_id: int):
    for a in assets_db:
        if a["id"] == asset_id:
            return a
    raise HTTPException(status_code=404, detail="Asset not found")


# --- 3.4. Cập nhật cấu hình thông tin tài sản ---
@app.put("/assets/{asset_id}", response_model=AssetResponse)
def update_asset(asset_id: int, asset_data: AssetUpdate):
    for a in assets_db:
        if a["id"] == asset_id:
            update_dict = asset_data.model_dump(exclude_unset=True)
            for key, value in update_dict.items():
                a[key] = value
            return a
    raise HTTPException(status_code=404, detail="Asset not found")


# --- 3.5. Xóa tài sản thiết bị khỏi hệ thống ---
@app.delete("/assets/{asset_id}", status_code=Status.HTTP_200_OK)
def delete_asset(asset_id: int):
    for i, a in enumerate(assets_db):
        if a["id"] == asset_id:
            assets_db.pop(i)
            return {"message": f"Asset with ID {asset_id} deleted successfully."}
    raise HTTPException(status_code=404, detail="Asset not found")

# Đặt ở cuối cùng của file code

# --- 4.1. Thực hiện đăng ký cấp phát thiết bị ---
@app.post("/allocations", response_model=AllocationResponse, status_code=Status.HTTP_201_CREATED)
def create_allocation(allocation_data: AllocationCreate):
    global allocation_id_counter
    
    # Điều kiện 1: asset_id cấp phát bắt buộc phải tồn tại
    target_asset = None
    for a in assets_db:
        if a["id"] == allocation_data.asset_id:
            target_asset = a
            break
            
    if not target_asset:
        raise HTTPException(status_code=400, detail="Asset ID does not exist.")
        
    # Điều kiện 2: Thiết bị bàn giao phải có status = "READY"
    if target_asset["status"] != AssetStatus.READY:
        raise HTTPException(
            status_code=400, 
            detail=f"Selected asset is not READY. Current status: {target_asset['status']}"
        )
        
    # Điều kiện 3: Số lượng yêu cầu không được vượt quá số lượng tồn kho khả dụng thực tế
    if allocation_data.allocated_quantity > target_asset["stock_available"]:
        raise HTTPException(
            status_code=400, 
            detail=f"Allocated quantity ({allocation_data.allocated_quantity}) exceeds available stock ({target_asset['stock_available']})."
        )
        
    # Trừ bớt số lượng trong kho sau khi cấp phát thành công (Logic nghiệp vụ mở rộng thực tế)
    target_asset["stock_available"] -= allocation_data.allocated_quantity
    if target_asset["stock_available"] == 0:
        target_asset["status"] = AssetStatus.ALLOCATED # Chuyển trạng thái nếu hết kho
        
    # Tiến hành lưu lịch sử cấp phát
    new_allocation = allocation_data.model_dump()
    new_allocation["id"] = allocation_id_counter
    allocations_db.append(new_allocation)
    allocation_id_counter += 1
    return new_allocation


# --- 4.2. Lấy danh sách lịch sử cấp phát ---
@app.get("/allocations", response_model=List[AllocationResponse])
def get_allocations():
    return allocations_db