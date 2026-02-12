"""
向量数据库操作 - 存储历史项目经验
"""
import chromadb
from chromadb.config import Settings

CHROMA_PATH = "chroma_data"

def get_chroma_client():
    """获取 ChromaDB 客户端"""
    return chromadb.PersistentClient(path=CHROMA_PATH)

def init_chroma():
    """初始化向量数据库"""
    client = get_chroma_client()
    
    # 创建或获取集合
    collection = client.get_or_create_collection(
        name="project_experiences",
        metadata={"description": "历史项目经验与风险案例"}
    )
    
    print(f"✅ 向量数据库初始化完成: {CHROMA_PATH}")
    return collection

def add_experience(
    team_id: int,
    project_name: str,
    description: str,
    risk_level: str,
    lessons_learned: str
):
    """
    添加历史项目经验
    
    Args:
        team_id: 团队ID
        project_name: 项目名称
        description: 项目描述
        risk_level: 风险等级 (LOW/MEDIUM/HIGH/CRITICAL)
        lessons_learned: 学到的经验教训
    """
    client = get_chroma_client()
    collection = client.get_or_create_collection("project_experiences")
    
    # 组合文档内容
    document = f"""
    项目: {project_name}
    团队: {team_id}
    风险等级: {risk_level}
    描述: {description}
    经验教训: {lessons_learned}
    """
    
    collection.add(
        documents=[document],
        metadatas={
            "team_id": team_id,
            "project_name": project_name,
            "risk_level": risk_level
        },
        ids=[f"exp_{team_id}_{project_name}"]
    )

def search_similar_cases(
    query: str,
    team_id: int = None,
    risk_level: str = None,
    n_results: int = 5
) -> list:
    """
    搜索相似案例
    
    Args:
        query: 搜索查询
        team_id: 筛选特定团队
        risk_level: 筛选风险等级
        n_results: 返回数量
    
    Returns:
        相似案例列表
    """
    client = get_chroma_client()
    collection = client.get_or_create_collection("project_experiences")
    
    # 构建过滤条件
    where_filter = {}
    if team_id:
        where_filter["team_id"] = team_id
    if risk_level:
        where_filter["risk_level"] = risk_level
    
    results = collection.query(
        query_texts=[query],
        where=where_filter if where_filter else None,
        n_results=n_results
    )
    
    return results

def get_risk_patterns() -> dict:
    """
    获取所有高风险案例的模式分析
    
    Returns:
        按风险等级分类的案例统计
    """
    client = get_chroma_client()
    collection = client.get_or_create_collection("project_experiences")
    
    all_data = collection.get()
    
    patterns = {
        "HIGH": [],
        "CRITICAL": []
    }
    
    for i, doc in enumerate(all_data["documents"]):
        risk = all_data["metadatas"][i]["risk_level"]
        if risk in patterns:
            patterns[risk].append({
                "document": doc.strip()[:200],
                "project": all_data["metadatas"][i]["project_name"]
            })
    
    return patterns

def seed_sample_data():
    """添加示例数据"""
    examples = [
        {
            "team_id": 1,
            "project_name": "ERP系统v2.0",
            "description": "大型企业资源规划系统升级，团队6人",
            "risk_level": "HIGH",
            "lessons_learned": "需求变更频繁导致最后两周超载150%，建议增加20%时间缓冲"
        },
        {
            "team_id": 2,
            "project_name": "移动APP发布",
            "description": "iOS和Android双平台同步发布",
            "risk_level": "CRITICAL",
            "lessons_learned": "测试周期不足导致发布前一周团队通宵，建议至少2周测试期"
        }
    ]
    
    for ex in examples:
        add_experience(
            team_id=ex["team_id"],
            project_name=ex["project_name"],
            description=ex["description"],
            risk_level=ex["risk_level"],
            lessons_learned=ex["lessons_learned"]
        )
    
    print(f"✅ 已添加 {len(examples)} 条示例经验数据")
