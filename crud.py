"""
人力资源负载均衡系统 - 数据库操作
"""
import sqlite3
from datetime import date, timedelta
from typing import List, Optional
import json

DB_PATH = "workload.db"

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """初始化数据库"""
    conn = get_db()
    cursor = conn.cursor()
    
    # 能力维度表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS skill_dimensions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT
        )
    """)
    
    # 人员表 (skills 用 TEXT 存储 JSON)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS persons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            skills TEXT,
            description TEXT
        )
    """)
    
    # 小组表 (members 用 TEXT 存储 JSON)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS groups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            leader_id INTEGER,
            members TEXT,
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
            is_split_iterations INTEGER DEFAULT 0,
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
    
    # 迭代-小组分配表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS iteration_group_assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            iteration_id INTEGER NOT NULL,
            group_id INTEGER NOT NULL,
            estimated_man_months REAL NOT NULL,
            FOREIGN KEY (iteration_id) REFERENCES iterations(id),
            FOREIGN KEY (group_id) REFERENCES groups(id)
        )
    """)
    
    # 迭代-人员分配表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS iteration_person_assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            assignment_id INTEGER NOT NULL,
            person_id INTEGER NOT NULL,
            estimated_man_months REAL NOT NULL,
            FOREIGN KEY (assignment_id) REFERENCES iteration_group_assignments(id),
            FOREIGN KEY (person_id) REFERENCES persons(id)
        )
    """)
    
    # 每日负载表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS daily_loads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            person_id INTEGER NOT NULL,
            group_id INTEGER NOT NULL,
            load_date TEXT NOT NULL,
            workload REAL NOT NULL,
            capacity REAL NOT NULL,
            overload_ratio REAL NOT NULL,
            risk_level TEXT NOT NULL,
            FOREIGN KEY (person_id) REFERENCES persons(id),
            FOREIGN KEY (group_id) REFERENCES groups(id)
        )
    """)
    
    # 小组每日负载汇总表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS daily_load_summaries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            load_date TEXT NOT NULL,
            total_workload REAL NOT NULL,
            total_capacity REAL NOT NULL,
            overload_ratio REAL NOT NULL,
            risk_level TEXT NOT NULL,
            FOREIGN KEY (group_id) REFERENCES groups(id)
        )
    """)
    
    conn.commit()
    conn.close()
    print(f"✅ 数据库初始化完成: {DB_PATH}")

# ============ 能力维度操作 ============

def create_skill_dimension(data):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO skill_dimensions (name, description) VALUES (?, ?)",
                   (data["name"], data.get("description")))
    conn.commit()
    dim_id = cursor.lastrowid
    conn.close()
    return dim_id

def get_skill_dimensions():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM skill_dimensions ORDER BY id")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

# ============ 人员操作 ============

def create_person(data):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO persons (name, skills, description) VALUES (?, ?, ?)",
                   (data["name"], json.dumps(data.get("skills", {})), data.get("description")))
    conn.commit()
    person_id = cursor.lastrowid
    conn.close()
    return person_id

def get_persons():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM persons ORDER BY id")
    rows = cursor.fetchall()
    conn.close()
    result = []
    for row in rows:
        d = dict(row)
        try:
            d["skills"] = json.loads(d.get("skills", "{}") or "{}")
        except:
            d["skills"] = {}
        result.append(d)
    return result

def get_person_by_id(person_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM persons WHERE id = ?", (person_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        d = dict(row)
        try:
            d["skills"] = json.loads(d.get("skills", "{}") or "{}")
        except:
            d["skills"] = {}
        return d
    return None

def update_person(person_id, data):
    conn = get_db()
    cursor = conn.cursor()
    fields = []
    values = []
    for f in ["name", "skills", "description"]:
        if f in data:
            if f == "skills":
                fields.append("skills = ?")
                values.append(json.dumps(data[f]))
            else:
                fields.append(f"{f} = ?")
                values.append(data[f])
    if not fields:
        return False
    values.append(person_id)
    cursor.execute(f"UPDATE persons SET {', '.join(fields)} WHERE id = ?", values)
    conn.commit()
    conn.close()
    return cursor.rowcount > 0

# ============ 小组操作 ============

def create_group(data):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO groups (name, leader_id, members, description) VALUES (?, ?, ?, ?)",
                   (data["name"], data.get("leader_id"), json.dumps(data.get("member_ids", [])), data.get("description")))
    conn.commit()
    group_id = cursor.lastrowid
    conn.close()
    return group_id

def get_groups():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM groups ORDER BY id")
    rows = cursor.fetchall()
    conn.close()
    result = []
    for row in rows:
        d = dict(row)
        try:
            d["members"] = json.loads(d.get("members", "[]") or "[]")
        except:
            d["members"] = []
        result.append(d)
    return result

def update_group(group_id, data):
    conn = get_db()
    cursor = conn.cursor()
    fields = []
    values = []
    for f in ["name", "leader_id", "members", "description"]:
        if f in data:
            if f == "members":
                fields.append("members = ?")
                values.append(json.dumps(data[f]))
            else:
                fields.append(f"{f} = ?")
                values.append(data[f])
    if not fields:
        return False
    values.append(group_id)
    cursor.execute(f"UPDATE groups SET {', '.join(fields)} WHERE id = ?", values)
    conn.commit()
    conn.close()
    return cursor.rowcount > 0

def calculate_group_combat_power(group_id):
    STAR_MAP = {1: 0.5, 2: 0.8, 3: 1.0, 4: 1.2, 5: 1.5}
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT members FROM groups WHERE id = ?", (group_id,))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        return 0.0
    
    try:
        member_ids = json.loads(row[0] or "[]")
    except:
        member_ids = []
    
    total_power = 0.0
    for member_id in member_ids:
        person = get_person_by_id(member_id)
        if person:
            skills = person.get("skills", {})
            if skills:
                star_values = list(skills.values())
                if star_values:
                    avg_star = sum(star_values) / len(star_values)
                    nearest_star = min(STAR_MAP.keys(), key=lambda x: abs(x - avg_star))
                    total_power += STAR_MAP[nearest_star]
    
    return round(total_power, 2)

# ============ 项目操作 ============

def create_project(data):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO projects (name, description) VALUES (?, ?)",
                   (data["name"], data.get("description")))
    conn.commit()
    project_id = cursor.lastrowid
    conn.close()
    return project_id

def get_projects():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM projects ORDER BY id")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

# ============ 版本操作 ============

def create_version(data):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO versions (project_id, name, start_date, end_date, estimated_man_months, is_split_iterations)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (data["project_id"], data["name"], str(data["start_date"]), str(data["end_date"]),
          data["estimated_man_months"], 1 if data.get("is_split_iterations", False) else 0))
    conn.commit()
    version_id = cursor.lastrowid
    conn.close()
    return version_id

def get_versions(project_id=None):
    conn = get_db()
    cursor = conn.cursor()
    if project_id:
        cursor.execute("SELECT * FROM versions WHERE project_id = ? ORDER BY start_date", (project_id,))
    else:
        cursor.execute("SELECT * FROM versions ORDER BY start_date")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def update_version(version_id, data):
    conn = get_db()
    cursor = conn.cursor()
    fields = []
    values = []
    for f in ["name", "start_date", "end_date", "estimated_man_months", "is_split_iterations"]:
        if f in data:
            if f in ["start_date", "end_date"]:
                fields.append(f"{f} = ?")
                values.append(str(data[f]))
            elif f == "is_split_iterations":
                fields.append(f"{f} = ?")
                values.append(1 if data[f] else 0)
            else:
                fields.append(f"{f} = ?")
                values.append(data[f])
    if not fields:
        return False
    values.append(version_id)
    cursor.execute(f"UPDATE versions SET {', '.join(fields)} WHERE id = ?", values)
    conn.commit()
    conn.close()
    return cursor.rowcount > 0

# ============ 迭代操作 ============

def create_iteration(data):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO iterations (version_id, name, start_date, end_date, workload_percentage)
        VALUES (?, ?, ?, ?, ?)
    """, (data["version_id"], data["name"], str(data["start_date"]), str(data["end_date"]), data["workload_percentage"]))
    conn.commit()
    iteration_id = cursor.lastrowid
    conn.close()
    return iteration_id

def get_iterations(version_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM iterations WHERE version_id = ? ORDER BY start_date", (version_id,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

# ============ 分配操作 ============

def create_iteration_group_assignment(data):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO iteration_group_assignments (iteration_id, group_id, estimated_man_months)
        VALUES (?, ?, ?)
    """, (data["iteration_id"], data["group_id"], data["estimated_man_months"]))
    conn.commit()
    assignment_id = cursor.lastrowid
    conn.close()
    return assignment_id

def get_iteration_group_assignments(iteration_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT ga.*, g.name as group_name
        FROM iteration_group_assignments ga
        JOIN groups g ON ga.group_id = g.id
        WHERE ga.iteration_id = ?
    """, (iteration_id,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def create_iteration_person_assignment(data):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO iteration_person_assignments (assignment_id, person_id, estimated_man_months)
        VALUES (?, ?, ?)
    """, (data["assignment_id"], data["person_id"], data["estimated_man_months"]))
    conn.commit()
    assignment_id = cursor.lastrowid
    conn.close()
    return assignment_id

def get_iteration_person_assignments(assignment_id):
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

# ============ 负载查询 ============

def get_overloaded_days():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT dls.*, g.name as group_name
        FROM daily_load_summaries dls
        JOIN groups g ON dls.group_id = g.id
        WHERE dls.risk_level IN ('HIGH', 'CRITICAL')
        ORDER BY dls.load_date, dls.overload_ratio DESC
    """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_daily_loads_by_group(group_id, start_date, end_date):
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

def delete_daily_loads(group_id=None, start_date=None):
    conn = get_db()
    cursor = conn.cursor()
    if group_id and start_date:
        cursor.execute("DELETE FROM daily_loads WHERE group_id = ? AND load_date = ?", (group_id, start_date))
        cursor.execute("DELETE FROM daily_load_summaries WHERE group_id = ? AND load_date = ?", (group_id, start_date))
    elif group_id:
        cursor.execute("DELETE FROM daily_loads WHERE group_id = ?", (group_id,))
        cursor.execute("DELETE FROM daily_load_summaries WHERE group_id = ?", (group_id,))
    elif start_date:
        cursor.execute("DELETE FROM daily_loads WHERE load_date = ?", (start_date,))
        cursor.execute("DELETE FROM daily_load_summaries WHERE load_date = ?", (start_date,))
    else:
        cursor.execute("DELETE FROM daily_loads")
        cursor.execute("DELETE FROM daily_load_summaries")
    conn.commit()
    conn.close()

def clear_all_data():
    conn = get_db()
    cursor = conn.cursor()
    tables = [
        'daily_load_summaries', 'daily_loads',
        'iteration_person_assignments', 'iteration_group_assignments',
        'iterations', 'versions', 'projects', 'groups', 'persons', 'skill_dimensions'
    ]
    for table in tables:
        cursor.execute(f"DELETE FROM {table}")
    conn.commit()
    conn.close()
