"""
人力资源负载均衡系统 - 数据模型
基于人员、小组、版本迭代的任务分配与负载管理
"""
from datetime import date
from typing import Optional, List
from pydantic import BaseModel

# ============ 基础数据模型 ============

class SkillDimension(BaseModel):
    """能力维度"""
    id: Optional[int] = None
    name: str  # 维度名称，如"后端开发"、"前端开发"、"测试"等
    description: Optional[str] = None

class Person(BaseModel):
    """人员"""
    id: Optional[int] = None
    name: str
    skills: dict = {}  # {dimension_id: star_rating (1-5)}
    description: Optional[str] = None

class Group(BaseModel):
    """小组"""
    id: Optional[int] = None
    name: str
    leader_id: Optional[int] = None  # 组长（人员ID）
    member_ids: List[int] = []  # 成员列表（人员ID）
    description: Optional[str] = None

class Project(BaseModel):
    """项目"""
    id: Optional[int] = None
    name: str
    description: Optional[str] = None

class Version(BaseModel):
    """版本"""
    id: Optional[int] = None
    project_id: int
    name: str
    start_date: date
    end_date: date
    estimated_man_months: float
    is_split_iterations: bool = False

class Iteration(BaseModel):
    """迭代"""
    id: Optional[int] = None
    version_id: int
    name: str
    start_date: date
    end_date: date
    workload_percentage: int  # 该迭代占总工作量的百分比

# ============ 分配模型 ============

class IterationGroupAssignment(BaseModel):
    """迭代分配到小组"""
    id: Optional[int] = None
    iteration_id: int
    group_id: int
    estimated_man_months: float  # 分配给该组的总人月

class IterationPersonAssignment(BaseModel):
    """迭代任务分配到个人（小组内部分配）"""
    id: Optional[int] = None
    assignment_id: int  # IterationGroupAssignment ID
    person_id: int
    estimated_man_months: float

# ============ 负载模型 ============

class DailyLoad(BaseModel):
    """每日负载"""
    id: Optional[int] = None
    person_id: int
    group_id: int
    load_date: date
    workload: float  # 当日工作量（人月）
    capacity: float  # 该人员日容量
    overload_ratio: float
    risk_level: str  # LOW/MEDIUM/HIGH/CRITICAL

class DailyLoadSummary(BaseModel):
    """小组每日负载汇总"""
    group_id: int
    group_name: str
    load_date: date
    total_workload: float
    total_capacity: float
    overload_ratio: float
    risk_level: str

# ============ API 请求模型 ============

class SkillDimensionCreate(BaseModel):
    name: str
    description: Optional[str] = None

class PersonCreate(BaseModel):
    name: str
    skills: dict  # {dimension_id: star_rating}
    description: Optional[str] = None

class GroupCreate(BaseModel):
    name: str
    leader_id: Optional[int] = None
    member_ids: List[int] = []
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

class IterationGroupAssignmentCreate(BaseModel):
    iteration_id: int
    group_id: int
    estimated_man_months: float

class IterationPersonAssignmentCreate(BaseModel):
    assignment_id: int
    person_id: int
    estimated_man_months: float

class VersionUpdate(BaseModel):
    name: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    estimated_man_months: Optional[float] = None
