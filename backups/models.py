"""
数据库模型定义
"""
from datetime import date
from typing import Optional
from pydantic import BaseModel

# ============ 数据模型 ============

class Team(BaseModel):
    id: Optional[int] = None
    name: str
    member_count: int
    description: Optional[str] = None

class Project(BaseModel):
    id: Optional[int] = None
    name: str
    description: Optional[str] = None

class Version(BaseModel):
    id: Optional[int] = None
    project_id: int
    name: str
    start_date: date
    end_date: date
    estimated_man_months: float
    is_split_iterations: bool = False

class Iteration(BaseModel):
    id: Optional[int] = None
    version_id: int
    name: str
    start_date: date
    end_date: date
    workload_percentage: int  # 该迭代占总工作量的百分比

class IterationTeamAssignment(BaseModel):
    """迭代-团队分配"""
    id: Optional[int] = None
    iteration_id: int
    team_id: int
    estimated_man_months: float  # 该团队在此迭代中的预估人月

class WeeklyLoad(BaseModel):
    id: Optional[int] = None
    team_id: int
    week_start: date
    total_workload: float
    capacity: float
    overload_ratio: float
    risk_level: str  # LOW/MEDIUM/HIGH/CRITICAL

# ============ API 请求模型 ============

class TeamCreate(BaseModel):
    name: str
    member_count: int
    description: Optional[str] = None

class ProjectCreate(BaseModel):
    name: str
    description: Optional[str] = None

class VersionCreate(BaseModel):
    project_id: int
    name: str
    start_date: date
    end_date: date
    estimated_man_months: float
    is_split_iterations: bool = False

class IterationCreate(BaseModel):
    version_id: int
    name: str
    start_date: date
    end_date: date
    workload_percentage: int

class IterationTeamAssignmentCreate(BaseModel):
    """创建迭代-团队分配"""
    iteration_id: int
    team_id: int
    estimated_man_months: float

class VersionUpdate(BaseModel):
    name: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    estimated_man_months: Optional[float] = None
