"""
人力资源负载均衡系统 - FastAPI 后端

功能：
- 人员管理（多维能力1-5星）
- 小组管理（组长、组员、战斗力计算）
- 版本迭代管理
- 任务分配（到组、到人）
- 每日负载计算（超负载标红）
- 负载趋势图（单组/多组）
"""
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from datetime import date, timedelta
from typing import List, Optional
import json

from models import *
from crud import (
    init_db, get_db,
    get_skill_dimensions, create_skill_dimension,
    get_persons, get_person_by_id, create_person, update_person,
    get_groups, create_group, update_group, calculate_group_combat_power,
    get_projects, create_project,
    get_versions, create_version, update_version,
    get_iterations, create_iteration,
    create_iteration_group_assignment, get_iteration_group_assignments,
    create_iteration_person_assignment, get_iteration_person_assignments,
    get_overloaded_days, get_daily_loads_by_group, get_all_groups_daily_loads,
    clear_all_data, get_groups
)
from load_calculator import (
    calculate_daily_loads, recalculate_all, 
    get_person_daily_loads, get_group_daily_loads, get_all_groups_daily_loads as calc_all_groups,
    calculate_group_daily_capacity, calculate_person_capacity
)

app = FastAPI(title="HR负载均衡系统", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="static"), name="static")

@app.on_event("startup")
async def startup():
    init_db()
    print("🚀 系统启动完成 (v2.0)")

@app.get("/")
async def index():
    return FileResponse("static/index.html")

# ============ 首页统计 ============

@app.get("/api/stats")
async def get_stats():
    """获取首页统计"""
    persons = get_persons()
    groups = get_groups()
    projects = get_projects()
    versions = get_versions()
    overloaded = get_overloaded_days()
    
    total_capacity = sum(calculate_group_daily_capacity(g["id"]) for g in groups)
    
    return {
        "person_count": len(persons),
        "group_count": len(groups),
        "project_count": len(projects),
        "version_count": len(versions),
        "overloaded_count": len(overloaded),
        "total_daily_capacity": round(total_capacity, 2)
    }

# ============ 能力维度 API ============

@app.get("/api/skill-dimensions")
async def list_skill_dimensions():
    return get_skill_dimensions()

@app.post("/api/skill-dimensions")
async def add_skill_dimension(data: SkillDimensionCreate):
    dim_id = create_skill_dimension(data.model_dump())
    return {"id": dim_id, "message": "能力维度创建成功"}

# ============ 人员 API ============

@app.get("/api/persons")
async def list_persons():
    return get_persons()

@app.post("/api/persons")
async def add_person(data: PersonCreate):
    person_id = create_person(data.model_dump())
    return {"id": person_id, "message": "人员创建成功"}

@app.put("/api/persons/{person_id}")
async def update_person_info(person_id: int, data: PersonCreate):
    if update_person(person_id, data.model_dump()):
        return {"message": "人员更新成功"}
    raise HTTPException(status_code=404, detail="人员不存在")

@app.get("/api/persons/{person_id}/capacity")
async def get_person_capacity(person_id: int):
    """获取人员日容量"""
    capacity = calculate_person_capacity(person_id)
    return {"person_id": person_id, "daily_capacity": capacity}

@app.get("/api/persons/{person_id}/loads")
async def get_person_loads(person_id: int, start_date: str, end_date: str):
    """获取人员负载历史"""
    loads = get_person_daily_loads(person_id, start_date, end_date)
    return loads

# ============ 小组 API ============

@app.get("/api/groups")
async def list_groups():
    groups = get_groups()
    # 计算每个小组的战斗力
    for g in groups:
        g["combat_power"] = calculate_group_daily_capacity(g["id"])
    return groups

@app.post("/api/groups")
async def add_group(data: GroupCreate):
    group_id = create_group(data.model_dump())
    return {"id": group_id, "message": "小组创建成功"}

@app.put("/api/groups/{group_id}")
async def update_group_info(group_id: int, data: GroupCreate):
    if update_group(group_id, data.model_dump()):
        return {"message": "小组更新成功"}
    raise HTTPException(status_code=404, detail="小组不存在")

@app.get("/api/groups/{group_id}/capacity")
async def get_group_capacity(group_id: int):
    """获取小组日容量"""
    capacity = calculate_group_daily_capacity(group_id)
    return {"group_id": group_id, "daily_capacity": capacity}

@app.get("/api/groups/{group_id}/loads")
async def get_group_loads(group_id: int, start_date: str, end_date: str):
    """获取小组负载历史"""
    loads = get_group_daily_loads(group_id, start_date, end_date)
    return loads

# ============ 项目 API ============

@app.get("/api/projects")
async def list_projects():
    return get_projects()

@app.post("/api/projects")
async def add_project(data: ProjectCreate):
    project_id = create_project(data.model_dump())
    return {"id": project_id, "message": "项目创建成功"}

# ============ 版本 API ============

@app.get("/api/versions")
async def list_versions(project_id: Optional[int] = None):
    return get_versions(project_id)

@app.post("/api/versions")
async def add_version(data: VersionCreate):
    version_id = create_version(data.model_dump())
    recalculate_all()
    return {"id": version_id, "message": "版本创建成功"}

@app.put("/api/versions/{version_id}")
async def update_version_info(version_id: int, data: VersionUpdate):
    if update_version(version_id, data.model_dump(exclude_none=True)):
        recalculate_all()
        return {"message": "版本更新成功"}
    raise HTTPException(status_code=404, detail="版本不存在")

# ============ 迭代 API ============

@app.get("/api/iterations/{version_id}")
async def list_iterations(version_id: int):
    return get_iterations(version_id)

@app.post("/api/iterations")
async def add_iteration(data: IterationCreate):
    iteration_id = create_iteration(data.model_dump())
    recalculate_all()
    return {"id": iteration_id, "message": "迭代创建成功"}

# ============ 分配 API ============

@app.get("/api/iterations/{iteration_id}/group-assignments")
async def list_group_assignments(iteration_id: int):
    """获取迭代的小组分配"""
    return get_iteration_group_assignments(iteration_id)

@app.post("/api/iterations/group-assignments")
async def add_group_assignment(data: IterationGroupAssignmentCreate):
    """分配迭代到小组"""
    assignment_id = create_iteration_group_assignment(data.model_dump())
    recalculate_all()
    return {"id": assignment_id, "message": "分配成功"}

@app.get("/api/group-assignments/{assignment_id}/person-assignments")
async def list_person_assignments(assignment_id: int):
    """获取小组分配的人员分配"""
    return get_iteration_person_assignments(assignment_id)

@app.post("/api/group-assignments/person-assignments")
async def add_person_assignment(data: IterationPersonAssignmentCreate):
    """分配任务到个人（小组内部分配）"""
    assignment_id = create_iteration_person_assignment(data.model_dump())
    recalculate_all()
    return {"id": assignment_id, "message": "个人分配成功"}

# ============ 负载 API ============

@app.get("/api/loads/daily")
async def get_daily_loads(group_id: Optional[int] = None, start_date: str = None, end_date: str = None):
    """获取日负载数据"""
    if start_date is None:
        today = date.today()
        start_date = (today - timedelta(days=30)).isoformat()
    if end_date is None:
        end_date = date.today().isoformat()
    
    if group_id:
        loads = get_group_daily_loads(group_id, start_date, end_date)
    else:
        loads = get_all_groups_daily_loads(start_date, end_date)
    return loads

@app.get("/api/loads/overloaded")
async def get_overloaded():
    """获取所有超负载天"""
    return get_overloaded_days()

@app.post("/api/loads/recalculate")
async def recalculate():
    """重新计算所有负载"""
    recalculate_all()
    return {"message": "负载重新计算完成"}

# ============ 趋势图 API ============

@app.get("/api/trend/single")
async def get_single_group_trend(group_id: int, weeks: int = 12):
    """获取单组趋势"""
    end_date = date.today()
    start_date = end_date - timedelta(weeks=weeks)
    
    loads = get_group_daily_loads(group_id, start_date.isoformat(), end_date.isoformat())
    
    # 按周汇总
    weekly_data = {}
    for l in loads:
        week_start = date.fromisoformat(l["load_date"]) - timedelta(days=date.fromisoformat(l["load_date"]).weekday())
        ws = week_start.isoformat()
        if ws not in weekly_data:
            weekly_data[ws] = {"week": ws, "total_workload": 0, "total_capacity": 0, "max_overload": 0}
        weekly_data[ws]["total_workload"] += l["total_workload"]
        weekly_data[ws]["total_capacity"] += l["total_capacity"]
        weekly_data[ws]["max_overload"] = max(weekly_data[ws]["max_overload"], l["overload_ratio"])
    
    return {
        "group_id": group_id,
        "weeks": weeks,
        "data": list(weekly_data.values())
    }

@app.get("/api/trend/all")
async def get_all_groups_trend(weeks: int = 12):
    """获取所有组趋势（多组一起显示）"""
    # 获取有数据的实际范围
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT MIN(load_date), MAX(load_date) FROM daily_load_summaries")
    result = cursor.fetchone()
    conn.close()
    
    if result and result[0]:
        start_date = date.fromisoformat(result[0])
        end_date = date.fromisoformat(result[1])
    else:
        end_date = date.today()
        start_date = end_date - timedelta(weeks=weeks)
    
    loads = calc_all_groups(start_date.isoformat(), end_date.isoformat())
    
    # 按组和周汇总
    groups = {}
    for l in loads:
        group_id = l["group_id"]
        week_start = date.fromisoformat(l["load_date"]) - timedelta(days=date.fromisoformat(l["load_date"]).weekday())
        ws = week_start.isoformat()
        
        if group_id not in groups:
            groups[group_id] = {
                "group_id": group_id,
                "group_name": l.get("group_name", f"Group {group_id}"),
                "weeks": {}
            }
        
        if ws not in groups[group_id]["weeks"]:
            groups[group_id]["weeks"][ws] = {"week": ws, "workload": 0, "capacity": 0, "overload": 0}
        groups[group_id]["weeks"][ws]["workload"] += l["total_workload"]
        groups[group_id]["weeks"][ws]["capacity"] += l["total_capacity"]
        groups[group_id]["weeks"][ws]["overload"] = max(groups[group_id]["weeks"][ws]["overload"], l["overload_ratio"])
    
    return {
        "weeks": weeks,
        "groups": [
            {
                "group_id": g["group_id"],
                "group_name": g["group_name"],
                "data": list(g["weeks"].values())
            }
            for g in groups.values()
        ]
    }

# ============ 数据管理 ============

@app.post("/api/admin/clear-all")
async def clear_all():
    """清空所有数据"""
    clear_all_data()
    return {"message": "所有数据已清空"}

@app.post("/api/admin/seed-demo")
async def seed_demo():
    """添加演示数据"""
    clear_all_data()
    
    # 1. 添加能力维度
    dim_ids = {}
    for name in ["后端开发", "前端开发", "测试", "运维", "项目管理"]:
        dim_id = create_skill_dimension({"name": name})
        dim_ids[name] = dim_id
    
    # 2. 添加人员
    persons = [
        {"name": "张伟", "skills": {dim_ids["后端开发"]: 5, dim_ids["项目管理"]: 3}},
        {"name": "李娜", "skills": {dim_ids["前端开发"]: 4, dim_ids["后端开发"]: 2}},
        {"name": "王芳", "skills": {dim_ids["测试"]: 5, dim_ids["前端开发"]: 2}},
        {"name": "刘强", "skills": {dim_ids["后端开发"]: 4, dim_ids["运维"]: 3}},
        {"name": "陈静", "skills": {dim_ids["前端开发"]: 5, dim_ids["测试"]: 3}},
        {"name": "赵磊", "skills": {dim_ids["后端开发"]: 3, dim_ids["测试"]: 4}},
        {"name": "黄艳", "skills": {dim_ids["项目管理"]: 4, dim_ids["前端开发"]: 2}},
        {"name": "周杰", "skills": {dim_ids["运维"]: 5, dim_ids["后端开发"]: 2}},
    ]
    
    person_ids = []
    for p in persons:
        pid = create_person(p)
        person_ids.append(pid)
    
    # 3. 添加小组
    groups_data = [
        {"name": "后端组", "leader_id": person_ids[0], "member_ids": [person_ids[0], person_ids[3], person_ids[5]]},
        {"name": "前端组", "leader_id": person_ids[1], "member_ids": [person_ids[1], person_ids[4], person_ids[6]]},
        {"name": "测试组", "leader_id": person_ids[2], "member_ids": [person_ids[2], person_ids[7]]},
    ]
    
    group_ids = []
    for g in groups_data:
        gid = create_group(g)
        group_ids.append(gid)
    
    # 4. 添加项目
    proj_id = create_project({"name": "电商平台重构", "description": "核心电商系统技术升级"})
    
    # 5. 添加版本
    v1 = create_version({
        "project_id": proj_id, "name": "v2.0-基础架构",
        "start_date": "2026-03-01", "end_date": "2026-03-31",
        "estimated_man_months": 15, "is_split_iterations": True
    })
    
    # 6. 添加迭代
    i1 = create_iteration({
        "version_id": v1, "name": "需求分析",
        "start_date": "2026-03-01", "end_date": "2026-03-10",
        "workload_percentage": 20
    })
    i2 = create_iteration({
        "version_id": v1, "name": "核心开发",
        "start_date": "2026-03-11", "end_date": "2026-03-25",
        "workload_percentage": 60
    })
    i3 = create_iteration({
        "version_id": v1, "name": "测试修复",
        "start_date": "2026-03-26", "end_date": "2026-03-31",
        "workload_percentage": 20
    })
    
    # 7. 分配到组
    create_iteration_group_assignment({
        "iteration_id": i1, "group_id": group_ids[0], "estimated_man_months": 3
    })
    create_iteration_group_assignment({
        "iteration_id": i2, "group_id": group_ids[0], "estimated_man_months": 5
    })
    create_iteration_group_assignment({
        "iteration_id": i2, "group_id": group_ids[1], "estimated_man_months": 4
    })
    create_iteration_group_assignment({
        "iteration_id": i3, "group_id": group_ids[2], "estimated_man_months": 3
    })
    
    # 8. 计算负载
    recalculate_all()
    
    return {"message": "演示数据已添加"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
