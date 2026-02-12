"""
负载计算算法
"""
import math
from datetime import date, timedelta
from typing import List, Dict, Tuple
from crud import get_db, delete_weekly_loads

WEEKS_PER_MONTH = 4

def get_week_start(d: date) -> date:
    """获取某日期所在周的周一"""
    return d - timedelta(days=d.weekday())

def calculate_team_capacity(member_count: int, week_start: date = None) -> float:
    """计算团队周容量"""
    return member_count * WEEKS_PER_MONTH

def get_version_by_id(version_id: int) -> dict:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM versions WHERE id = ?", (version_id,))
    version = dict(cursor.fetchone())
    conn.close()
    return version

def get_iteration_team_assignments(iteration_id: int) -> List[dict]:
    """获取迭代的团队分配"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT ta.*, t.member_count
        FROM iteration_team_assignments ta
        JOIN teams t ON ta.team_id = t.id
        WHERE ta.iteration_id = ?
    """, (iteration_id,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def calculate_iteration_workload_for_team(
    iteration: dict,
    assignment: dict,
    week_start: date
) -> float:
    """
    计算某团队在某迭代某周的工作量
    
    有分配时：使用分配的预估人月 × 时间比例
    无分配时：按总工作量平均分配
    """
    iter_start = date.fromisoformat(str(iteration["start_date"]))
    iter_end = date.fromisoformat(str(iteration["end_date"]))
    week_end = week_start + timedelta(days=6)
    
    # 检查是否重叠
    if iter_end < week_start or iter_start > week_end:
        return 0
    
    total_days = (iter_end - iter_start).days + 1
    overlap_start = max(iter_start, week_start)
    overlap_end = min(iter_end, week_end)
    overlap_days = (overlap_end - overlap_start).days + 1
    week_ratio = overlap_days / total_days
    
    # 使用分配的预估人月
    workload = assignment["estimated_man_months"] * week_ratio
    
    # 最后一周 ×1.5 繁忙系数
    if week_end >= iter_end:
        workload *= 1.5
    
    return workload

def calculate_team_week_load(team_id: int, week_start: date) -> dict:
    """计算某团队在某周的总负载"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM teams WHERE id = ?", (team_id,))
    team = dict(cursor.fetchone())
    conn.close()
    
    member_count = team["member_count"]
    capacity = calculate_team_capacity(member_count, week_start)
    total_workload = 0.0
    
    conn = get_db()
    cursor = conn.cursor()
    
    # 获取所有版本
    cursor.execute("SELECT * FROM versions")
    versions = [dict(row) for row in cursor.fetchall()]
    
    for version in versions:
        v_start = date.fromisoformat(str(version["start_date"]))
        v_end = date.fromisoformat(str(version["end_date"]))
        week_end = week_start + timedelta(days=6)
        
        if v_end < week_start or v_start > week_end:
            continue
        
        if version["is_split_iterations"]:
            # 有迭代划分
            cursor.execute("SELECT * FROM iterations WHERE version_id = ?", (version["id"],))
            iterations = [dict(row) for row in cursor.fetchall()]
            
            for iteration in iterations:
                # 获取该团队在此迭代的分配
                assignments = get_iteration_team_assignments(iteration["id"])
                team_assignment = next((a for a in assignments if a["team_id"] == team_id), None)
                
                if team_assignment:
                    # 有分配，使用分配的工作量
                    workload = calculate_iteration_workload_for_team(iteration, team_assignment, week_start)
                    total_workload += workload
                else:
                    # 无分配，跳过（因为无法确定该团队的工作量）
                    pass
        else:
            # 无迭代划分的工作量平均分配给所有团队
            cursor.execute("SELECT id FROM teams")
            all_teams = [row[0] for row in cursor.fetchall()]
            
            if team_id in all_teams:
                # 按团队数平均分配
                workload_per_team = version["estimated_man_months"] / len(all_teams)
                total_days = (v_end - v_start).days + 1
                overlap_start = max(v_start, week_start)
                overlap_end = min(v_end, week_end)
                overlap_days = (overlap_end - overlap_start).days + 1
                week_ratio = overlap_days / total_days
                
                workload = workload_per_team * week_ratio
                if week_end >= v_end:
                    workload *= 1.5
                total_workload += workload
    
    conn.close()
    
    overload_ratio = total_workload / capacity if capacity > 0 else 0
    
    if overload_ratio >= 1.5:
        risk_level = "CRITICAL"
    elif overload_ratio >= 1.2:
        risk_level = "HIGH"
    elif overload_ratio >= 1.0:
        risk_level = "MEDIUM"
    else:
        risk_level = "LOW"
    
    return {
        "team_id": team_id,
        "week_start": week_start,
        "total_workload": round(total_workload, 2),
        "capacity": capacity,
        "overload_ratio": round(overload_ratio, 2),
        "risk_level": risk_level
    }

def calculate_all_loads():
    """计算并缓存所有团队的负载"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT MIN(start_date) as min_date, MAX(end_date) as max_date FROM (
            SELECT start_date, end_date FROM versions
            UNION ALL
            SELECT start_date, end_date FROM iterations
        )
    """)
    result = cursor.fetchone()
    conn.close()
    
    if not result or not result["min_date"]:
        print("没有找到版本/迭代数据")
        return
    
    min_date = date.fromisoformat(result["min_date"])
    max_date = date.fromisoformat(result["max_date"])
    
    delete_weekly_loads()
    
    current = get_week_start(min_date)
    end_week = get_week_start(max_date)
    
    while current <= end_week:
        week_loads = get_all_teams_week_load(current)
        
        conn = get_db()
        cursor = conn.cursor()
        for load in week_loads:
            cursor.execute("""
                INSERT INTO weekly_loads (team_id, week_start, total_workload, capacity, overload_ratio, risk_level)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                load["team_id"], str(load["week_start"]),
                load["total_workload"], load["capacity"],
                load["overload_ratio"], load["risk_level"]
            ))
        conn.commit()
        conn.close()
        
        current += timedelta(weeks=1)
    
    print(f"✅ 负载计算完成")

def get_all_teams_week_load(week_start: date) -> List[dict]:
    """获取所有团队在某周的负载"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM teams")
    team_ids = [row[0] for row in cursor.fetchall()]
    conn.close()
    
    results = []
    for team_id in team_ids:
        load = calculate_team_week_load(team_id, week_start)
        results.append(load)
    return results
