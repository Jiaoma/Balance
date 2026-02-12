"""
人力资源负载均衡系统 - FastAPI 后端
"""
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from datetime import date, timedelta
from typing import List, Optional
import sys

from models import TeamCreate, ProjectCreate, VersionCreate, IterationCreate, VersionUpdate, IterationTeamAssignmentCreate
from crud import (
    init_db, get_db, get_teams, create_team, update_team,
    get_projects, create_project,
    get_versions, create_version, update_version,
    get_iterations, create_iteration, get_iteration_by_id,
    create_iteration_team_assignment, get_iteration_team_assignments, delete_iteration_team_assignment,
    get_overloaded_weeks, get_loads_by_week_range
)
from load_calculator import calculate_all_loads, calculate_team_week_load, get_week_start
from chroma_store import init_chroma, seed_sample_data, search_similar_cases

app = FastAPI(title="HR负载均衡系统", version="1.0.1")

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
    try:
        init_chroma()
        seed_sample_data()
    except Exception as e:
        print(f"⚠️ 向量数据库初始化跳过: {e}")
    print("🚀 系统启动完成")

@app.get("/")
async def index():
    return FileResponse("static/index.html")

# ============ 团队 API ============

@app.get("/api/teams")
async def list_teams():
    return get_teams()

@app.post("/api/teams")
async def add_team(data: TeamCreate):
    team_id = create_team(data.model_dump())
    return {"id": team_id, "message": "团队创建成功"}

@app.put("/api/teams/{team_id}")
async def modify_team(team_id: int, data: TeamCreate):
    if update_team(team_id, data.model_dump()):
        return {"message": "团队更新成功"}
    raise HTTPException(status_code=404, detail="团队不存在")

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
    calculate_all_loads()
    return {"id": version_id, "message": "版本创建成功"}

@app.put("/api/versions/{version_id}")
async def modify_version(version_id: int, data: VersionUpdate):
    if update_version(version_id, data.model_dump(exclude_none=True)):
        calculate_all_loads()
        return {"message": "版本更新成功"}
    raise HTTPException(status_code=404, detail="版本不存在")

# ============ 迭代 API ============

@app.get("/api/iterations/{version_id}")
async def list_iterations(version_id: int):
    return get_iterations(version_id)

@app.post("/api/iterations")
async def add_iteration(data: IterationCreate):
    iteration_id = create_iteration(data.model_dump())
    calculate_all_loads()
    return {"id": iteration_id, "message": "迭代创建成功"}

# ============ 迭代-团队分配 API ============

@app.get("/api/iterations/{iteration_id}/assignments")
async def list_iteration_assignments(iteration_id: int):
    """获取某迭代的团队分配"""
    return get_iteration_team_assignments(iteration_id)

@app.post("/api/iterations/assignments")
async def create_iteration_assignment(data: IterationTeamAssignmentCreate):
    """创建迭代-团队分配"""
    assignment_id = create_iteration_team_assignment(data.model_dump())
    calculate_all_loads()
    return {"id": assignment_id, "message": "分配创建成功"}

@app.delete("/api/iterations/assignments/{assignment_id}")
async def remove_iteration_assignment(assignment_id: int):
    """删除迭代-团队分配"""
    if delete_iteration_team_assignment(assignment_id):
        calculate_all_loads()
        return {"message": "分配删除成功"}
    raise HTTPException(status_code=404, detail="分配不存在")

# ============ 负载 API ============

@app.get("/api/loads")
async def get_loads(week_start: str = None):
    """获取所有团队在某周的负载"""
    if week_start:
        week = date.fromisoformat(week_start)
    else:
        week = get_week_start(date.today())
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM teams")
    teams = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    results = []
    for team in teams:
        load = calculate_team_week_load(team["id"], week)
        load["team_name"] = team["name"]
        results.append(load)
    
    return {"week_start": str(week), "loads": results}

@app.get("/api/loads/overloaded")
async def get_overloaded():
    """获取所有超载的团队/周"""
    return get_overloaded_weeks()

@app.get("/api/loads/history")
async def get_loads_history(team_id: int, weeks: int = 12):
    """获取某团队近N周的负载历史"""
    # 先获取数据库中有数据的最大周范围
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("SELECT MIN(week_start), MAX(week_start) FROM weekly_loads WHERE team_id = ?", (team_id,))
    result = cursor.fetchone()
    
    if not result or not result[0]:
        conn.close()
        # 没有数据，返回空
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM teams WHERE id = ?", (team_id,))
        team = cursor.fetchone()
        conn.close()
        return {"team_id": team_id, "team_name": team["name"] if team else "Unknown", "weeks": weeks, "loads": []}
    
    min_week = date.fromisoformat(result[0])
    max_week = date.fromisoformat(result[1])
    
    # 查询有数据的周范围
    loads = get_loads_by_week_range(team_id, str(min_week), str(max_week))
    
    cursor.execute("SELECT name FROM teams WHERE id = ?", (team_id,))
    team_name = cursor.fetchone()["name"]
    conn.close()
    
    return {
        "team_id": team_id,
        "team_name": team_name,
        "weeks": weeks,
        "data_range": f"{min_week} ~ {max_week}",
        "loads": loads
    }

@app.post("/api/loads/recalculate")
async def recalculate():
    """手动重新计算所有负载"""
    calculate_all_loads()
    return {"message": "负载重新计算完成"}

# ============ 风险分析 API ============

@app.get("/api/risk-analysis")
async def risk_analysis(query: str, team_id: Optional[int] = None):
    """基于历史经验进行风险分析"""
    results = search_similar_cases(query, team_id=team_id)
    
    if not results["ids"] or not results["ids"][0]:
        return {"message": "未找到相似案例", "similar_cases": []}
    
    cases = []
    for i, (doc, meta) in enumerate(zip(results["documents"][0], results["metadatas"][0])):
        cases.append({
            "project": meta["project_name"],
            "risk_level": meta["risk_level"],
            "details": doc.strip()
        })
    
    return {"similar_cases": cases}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

# ============ 数据管理 API ============

@app.post("/api/admin/clear-all")
async def clear_all_data():
    """清空所有数据（团队、项目、版本、迭代、分配、负载）"""
    conn = get_db()
    cursor = conn.cursor()
    
    # 按依赖顺序删除表数据
    tables = ['weekly_loads', 'iteration_team_assignments', 'iterations', 'versions', 'projects', 'teams']
    for table in tables:
        cursor.execute(f"DELETE FROM {table}")
    
    conn.commit()
    conn.close()
    
    return {"message": "所有数据已清空"}

@app.post("/api/admin/seed-demo")
async def seed_demo_data():
    """添加演示数据"""
    from crud import (
        create_team, create_project, create_version, create_iteration,
        create_iteration_team_assignment
    )
    from load_calculator import calculate_all_loads
    from datetime import date
    
    # 团队
    team1 = create_team({'name': '前端团队', 'member_count': 5, 'description': '负责前端开发'})
    team2 = create_team({'name': '后端团队', 'member_count': 6, 'description': '负责后端开发'})
    team3 = create_team({'name': '测试团队', 'member_count': 4, 'description': '负责测试工作'})
    team4 = create_team({'name': '运维团队', 'member_count': 5, 'description': '负责运维工作'})
    
    # 项目
    proj1 = create_project({'name': 'ERP系统升级', 'description': '企业ERP系统v2.0升级'})
    proj2 = create_project({'name': '移动APP开发', 'description': '客户移动端应用'})
    
    # 版本 v1
    v1 = create_version({
        'project_id': proj1, 'name': 'v2.0-迭代1',
        'start_date': '2026-03-01', 'end_date': '2026-03-31',
        'estimated_man_months': 20, 'is_split_iterations': True
    })
    
    # 迭代
    i1 = create_iteration({'version_id': v1, 'name': '需求设计', 'start_date': '2026-03-01', 'end_date': '2026-03-15', 'workload_percentage': 30})
    i2 = create_iteration({'version_id': v1, 'name': '开发实现', 'start_date': '2026-03-16', 'end_date': '2026-03-28', 'workload_percentage': 50})
    i3 = create_iteration({'version_id': v1, 'name': '测试修复', 'start_date': '2026-03-29', 'end_date': '2026-03-31', 'workload_percentage': 20})
    
    # 分配
    create_iteration_team_assignment({'iteration_id': i1, 'team_id': team1, 'estimated_man_months': 2})
    create_iteration_team_assignment({'iteration_id': i1, 'team_id': team2, 'estimated_man_months': 3})
    create_iteration_team_assignment({'iteration_id': i2, 'team_id': team1, 'estimated_man_months': 5})
    create_iteration_team_assignment({'iteration_id': i2, 'team_id': team2, 'estimated_man_months': 4})
    create_iteration_team_assignment({'iteration_id': i2, 'team_id': team3, 'estimated_man_months': 1})
    create_iteration_team_assignment({'iteration_id': i3, 'team_id': team3, 'estimated_man_months': 2})
    create_iteration_team_assignment({'iteration_id': i3, 'team_id': team1, 'estimated_man_months': 1})
    create_iteration_team_assignment({'iteration_id': i3, 'team_id': team2, 'estimated_man_months': 1})
    
    # 版本 v2
    v2 = create_version({
        'project_id': proj2, 'name': 'v1.0发布',
        'start_date': '2026-04-01', 'end_date': '2026-04-30',
        'estimated_man_months': 15, 'is_split_iterations': False
    })
    
    calculate_all_loads()
    
    return {"message": "演示数据已添加"}
