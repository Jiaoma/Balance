"""
数据库操作
"""
import sqlite3
from datetime import date, timedelta
from typing import List, Optional
from models import Team, Project, Version, Iteration, WeeklyLoad

DB_PATH = "workload.db"

def get_db():
    """获取数据库连接"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """初始化数据库"""
    conn = get_db()
    cursor = conn.cursor()
    
    # 团队表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS teams (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            member_count INTEGER NOT NULL,
            description TEXT
        )
    """)
    
    # 项目表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT
        )
    """)
    
    # 版本表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS versions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL,
            estimated_man_months REAL NOT NULL,
            is_split_iterations BOOLEAN DEFAULT FALSE,
            FOREIGN KEY (project_id) REFERENCES projects(id)
        )
    """)
    
    # 迭代表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS iterations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            version_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL,
            workload_percentage INTEGER NOT NULL,
            FOREIGN KEY (version_id) REFERENCES versions(id)
        )
    """)
    
    # 迭代-团队分配表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS iteration_team_assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            iteration_id INTEGER NOT NULL,
            team_id INTEGER NOT NULL,
            estimated_man_months REAL NOT NULL,
            FOREIGN KEY (iteration_id) REFERENCES iterations(id),
            FOREIGN KEY (team_id) REFERENCES teams(id)
        )
    """)
    
    # 每周负载表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS weekly_loads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            team_id INTEGER NOT NULL,
            week_start TEXT NOT NULL,
            total_workload REAL NOT NULL,
            capacity REAL NOT NULL,
            overload_ratio REAL NOT NULL,
            risk_level TEXT NOT NULL,
            FOREIGN KEY (team_id) REFERENCES teams(id)
        )
    """)
    
    conn.commit()
    conn.close()
    print(f"✅ 数据库初始化完成: {DB_PATH}")

# ============ 团队操作 ============

def create_team(data: dict) -> int:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO teams (name, member_count, description)
        VALUES (?, ?, ?)
    """, (data["name"], data["member_count"], data.get("description")))
    conn.commit()
    team_id = cursor.lastrowid
    conn.close()
    return team_id

def get_teams() -> List[dict]:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM teams ORDER BY id")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def update_team(team_id: int, data: dict) -> bool:
    conn = get_db()
    cursor = conn.cursor()
    fields = ["name", "member_count", "description"]
    set_clause = ", ".join([f"{f} = ?" for f in fields if f in data])
    if not set_clause:
        return False
    values = [data[f] for f in fields if f in data] + [team_id]
    cursor.execute(f"UPDATE teams SET {set_clause} WHERE id = ?", values)
    conn.commit()
    conn.close()
    return cursor.rowcount > 0

# ============ 项目操作 ============

def create_project(data: dict) -> int:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO projects (name, description)
        VALUES (?, ?)
    """, (data["name"], data.get("description")))
    conn.commit()
    project_id = cursor.lastrowid
    conn.close()
    return project_id

def get_projects() -> List[dict]:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM projects ORDER BY id")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

# ============ 版本操作 ============

def create_version(data: dict) -> int:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO versions (project_id, name, start_date, end_date, estimated_man_months, is_split_iterations)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        data["project_id"], data["name"], 
        str(data["start_date"]), str(data["end_date"]),
        data["estimated_man_months"], data.get("is_split_iterations", False)
    ))
    conn.commit()
    version_id = cursor.lastrowid
    conn.close()
    return version_id

def get_versions(project_id: int = None) -> List[dict]:
    conn = get_db()
    cursor = conn.cursor()
    if project_id:
        cursor.execute("SELECT * FROM versions WHERE project_id = ? ORDER BY start_date", (project_id,))
    else:
        cursor.execute("SELECT * FROM versions ORDER BY start_date")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def update_version(version_id: int, data: dict) -> bool:
    conn = get_db()
    cursor = conn.cursor()
    fields = ["name", "start_date", "end_date", "estimated_man_months", "is_split_iterations"]
    set_clause = ", ".join([f"{f} = ?" for f in fields if f in data])
    if not set_clause:
        return False
    values = []
    for f in fields:
        if f in data:
            if f in ["start_date", "end_date"]:
                values.append(str(data[f]))
            else:
                values.append(data[f])
    values.append(version_id)
    cursor.execute(f"UPDATE versions SET {set_clause} WHERE id = ?", values)
    conn.commit()
    conn.close()
    return cursor.rowcount > 0

# ============ 迭代操作 ============

def create_iteration(data: dict) -> int:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO iterations (version_id, name, start_date, end_date, workload_percentage)
        VALUES (?, ?, ?, ?, ?)
    """, (
        data["version_id"], data["name"],
        str(data["start_date"]), str(data["end_date"]),
        data["workload_percentage"]
    ))
    conn.commit()
    iteration_id = cursor.lastrowid
    conn.close()
    return iteration_id

def get_iterations(version_id: int) -> List[dict]:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM iterations WHERE version_id = ? ORDER BY start_date", (version_id,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_iteration_by_id(iteration_id: int) -> dict:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM iterations WHERE id = ?", (iteration_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

# ============ 迭代-团队分配操作 ============

def create_iteration_team_assignment(data: dict) -> int:
    """创建迭代-团队分配"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO iteration_team_assignments (iteration_id, team_id, estimated_man_months)
        VALUES (?, ?, ?)
    """, (
        data["iteration_id"], data["team_id"], data["estimated_man_months"]
    ))
    conn.commit()
    assignment_id = cursor.lastrowid
    conn.close()
    return assignment_id

def get_iteration_team_assignments(iteration_id: int) -> List[dict]:
    """获取某迭代的团队分配"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT ta.*, t.name as team_name, t.member_count
        FROM iteration_team_assignments ta
        JOIN teams t ON ta.team_id = t.id
        WHERE ta.iteration_id = ?
    """, (iteration_id,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def delete_iteration_team_assignment(assignment_id: int) -> bool:
    """删除分配"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM iteration_team_assignments WHERE id = ?", (assignment_id,))
    conn.commit()
    conn.close()
    return cursor.rowcount > 0

# ============ 负载查询 ============

def get_overloaded_weeks() -> List[dict]:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT wl.*, t.name as team_name
        FROM weekly_loads wl
        JOIN teams t ON wl.team_id = t.id
        WHERE wl.risk_level IN ('HIGH', 'CRITICAL')
        ORDER BY wl.week_start, wl.overload_ratio DESC
    """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def delete_weekly_loads(team_id: int = None, week_start: date = None):
    """清除负载缓存"""
    conn = get_db()
    cursor = conn.cursor()
    if team_id and week_start:
        cursor.execute("DELETE FROM weekly_loads WHERE team_id = ? AND week_start = ?", (team_id, str(week_start)))
    elif team_id:
        cursor.execute("DELETE FROM weekly_loads WHERE team_id = ?", (team_id,))
    elif week_start:
        cursor.execute("DELETE FROM weekly_loads WHERE week_start = ?", (str(week_start)))
    else:
        cursor.execute("DELETE FROM weekly_loads")
    conn.commit()
    conn.close()

def get_loads_by_week_range(team_id: int, start_week: str, end_week: str) -> List[dict]:
    """获取某团队某周范围的负载历史"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM weekly_loads 
        WHERE team_id = ? AND week_start >= ? AND week_start <= ?
        ORDER BY week_start
    """, (team_id, start_week, end_week))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]
