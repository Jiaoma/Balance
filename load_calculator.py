"""
人力资源负载均衡系统 - 负载计算引擎

按天计算每个人员的负载，与小组容量对比，超负载标红
"""
import json
from datetime import date, timedelta
from typing import List, Dict
from crud import (
    get_db, get_person_by_id, get_groups, delete_daily_loads,
    get_iteration_group_assignments, get_iteration_person_assignments
)

STAR_MAP = {1: 0.5, 2: 0.8, 3: 1.0, 4: 1.2, 5: 1.5}

def calculate_person_capacity(person_id):
    """计算人员日容量"""
    person = get_person_by_id(person_id)
    if not person:
        return 0.0
    
    skills = person.get("skills", {})
    if not skills:
        return 0.0
    
    star_values = list(skills.values())
    if not star_values:
        return 0.0
    
    avg_star = sum(star_values) / len(star_values)
    nearest_star = min(STAR_MAP.keys(), key=lambda x: abs(x - avg_star))
    monthly_capacity = STAR_MAP[nearest_star]
    daily_capacity = monthly_capacity / 20.0
    return round(daily_capacity, 4)

def calculate_group_daily_capacity(group_id):
    """计算小组日容量"""
    groups = get_groups()
    group = next((g for g in groups if g["id"] == group_id), None)
    
    if not group:
        return 0.0
    
    member_ids = group.get("members", [])
    total_daily = 0.0
    
    for member_id in member_ids:
        total_daily += calculate_person_capacity(member_id)
    
    return round(total_daily, 4)

def get_iteration_person_assignments_by_assignment(assignment_id):
    """获取分配的人员分配"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT pa.*, p.name as person_name
        FROM iteration_person_assignments pa
        JOIN persons p ON pa.person_id = p.id
        WHERE pa.assignment_id = ?
    """, (assignment_id,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def calculate_daily_loads(start_date, end_date):
    """计算指定日期范围内的每日负载"""
    delete_daily_loads()
    
    groups = get_groups()
    
    for group in groups:
        group_id = group["id"]
        member_ids = group.get("members", [])
        
        if not member_ids:
            continue
        
        group_daily_capacity = calculate_group_daily_capacity(group_id)
        
        current = start_date
        while current <= end_date:
            total_group_workload = 0.0
            
            for person_id in member_ids:
                capacity = calculate_person_capacity(person_id)
                workload = 0.0
                
                conn = get_db()
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT DISTINCT iteration_id FROM iteration_group_assignments WHERE group_id = ?
                """, (group_id,))
                iteration_ids = [row[0] for row in cursor.fetchall()]
                conn.close()
                
                for iter_id in iteration_ids:
                    # 获取该迭代对该组的分配
                    conn = get_db()
                    cursor = conn.cursor()
                    cursor.execute("""
                        SELECT * FROM iteration_group_assignments 
                        WHERE iteration_id = ? AND group_id = ?
                    """, (iter_id, group_id))
                    group_assignments = [dict(row) for row in cursor.fetchall()]
                    conn.close()
                    
                    for ga in group_assignments:
                        # 获取该组内该人的分配
                        person_assigns = get_iteration_person_assignments_by_assignment(ga["id"])
                        person_assign = next((pa for pa in person_assigns if pa["person_id"] == person_id), None)
                        
                        if not person_assign:
                            continue
                        
                        estimated_mm = person_assign["estimated_man_months"]
                        
                        # 获取迭代信息
                        conn = get_db()
                        cursor = conn.cursor()
                        cursor.execute("SELECT * FROM iterations WHERE id = ?", (iter_id,))
                        iter_row = cursor.fetchone()
                        conn.close()
                        
                        if not iter_row:
                            continue
                        
                        iter_data = dict(iter_row)
                        iter_start = date.fromisoformat(str(iter_data["start_date"]))
                        iter_end = date.fromisoformat(str(iter_data["end_date"]))
                        
                        if current < iter_start or current > iter_end:
                            continue
                        
                        total_days = (iter_end - iter_start).days + 1
                        if total_days <= 0:
                            continue
                        
                        overlap_days = 1  # 按天计算
                        day_ratio = overlap_days / total_days
                        daily_workload = estimated_mm * day_ratio
                        
                        # 最后一天 ×1.5
                        if current >= iter_end:
                            daily_workload *= 1.5
                        
                        workload += daily_workload
                
                overload_ratio = workload / capacity if capacity > 0 else 0
                
                if overload_ratio >= 1.5:
                    risk_level = "CRITICAL"
                elif overload_ratio >= 1.2:
                    risk_level = "HIGH"
                elif overload_ratio >= 1.0:
                    risk_level = "MEDIUM"
                else:
                    risk_level = "LOW"
                
                if workload > 0 or capacity > 0:
                    save_daily_load(person_id, group_id, current, workload, capacity, overload_ratio, risk_level)
                
                total_group_workload += workload
            
            group_overload = total_group_workload / group_daily_capacity if group_daily_capacity > 0 else 0
            
            if group_overload >= 1.5:
                group_risk = "CRITICAL"
            elif group_overload >= 1.2:
                group_risk = "HIGH"
            elif group_overload >= 1.0:
                group_risk = "MEDIUM"
            else:
                group_risk = "LOW"
            
            if total_group_workload > 0 or group_daily_capacity > 0:
                save_daily_load_summary(group_id, current, total_group_workload, group_daily_capacity, group_overload, group_risk)
            
            current += timedelta(days=1)
    
    print(f"✅ 负载计算完成 ({start_date} ~ {end_date})")

def save_daily_load(person_id, group_id, load_date, workload, capacity, overload_ratio, risk_level):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO daily_loads (person_id, group_id, load_date, workload, capacity, overload_ratio, risk_level)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (person_id, group_id, str(load_date), workload, capacity, overload_ratio, risk_level))
    conn.commit()
    conn.close()

def save_daily_load_summary(group_id, load_date, total_workload, total_capacity, overload_ratio, risk_level):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO daily_load_summaries (group_id, load_date, total_workload, total_capacity, overload_ratio, risk_level)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (group_id, str(load_date), total_workload, total_capacity, overload_ratio, risk_level))
    conn.commit()
    conn.close()

def recalculate_all():
    """重新计算所有负载"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT MIN(start_date), MAX(end_date) FROM (
            SELECT start_date, end_date FROM iterations
            UNION ALL
            SELECT start_date, end_date FROM versions
        )
    """)
    result = cursor.fetchone()
    conn.close()
    
    if not result or not result[0]:
        print("没有找到版本/迭代数据")
        return
    
    start_date = date.fromisoformat(result[0])
    end_date = date.fromisoformat(result[1])
    
    calculate_daily_loads(start_date, end_date)

def get_person_daily_loads(person_id, start_date, end_date):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM daily_loads
        WHERE person_id = ? AND load_date >= ? AND load_date <= ?
        ORDER BY load_date
    """, (person_id, start_date, end_date))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_group_daily_loads(group_id, start_date, end_date):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM daily_load_summaries
        WHERE group_id = ? AND load_date >= ? AND load_date <= ?
        ORDER BY load_date
    """, (group_id, start_date, end_date))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_all_groups_daily_loads(start_date, end_date):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT dls.*, g.name as group_name
        FROM daily_load_summaries dls
        JOIN groups g ON dls.group_id = g.id
        WHERE dls.load_date >= ? AND dls.load_date <= ?
        ORDER BY dls.load_date, dls.group_id
    """, (start_date, end_date))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]
