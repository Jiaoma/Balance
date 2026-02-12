#!/bin/bash
echo "========================================"
echo "  人力资源负载均衡系统 - 启动脚本"
echo "========================================"

# 检查 Python 环境
if ! command -v python3 &> /dev/null; then
    echo "❌ 错误: 未找到 python3"
    exit 1
fi

# 安装依赖
echo ""
echo "[1/4] 安装依赖（如果失败请手动安装）..."
echo "   pip3 install fastapi uvicorn pydantic python-dateutil chromadb httpx overrides"
echo ""
pip3 install fastapi uvicorn pydantic python-dateutil chromadb httpx overrides || echo "⚠️ 部分依赖安装失败，请手动处理"

# 初始化
echo ""
echo "[2/4] 初始化数据库..."
python3 -c "
from crud import init_db
from chroma_store import init_chroma, seed_sample_data
init_db()
init_chroma()
seed_sample_data()
"

# 启动
echo ""
echo "[3/4] 启动服务..."
echo "   访问地址: http://localhost:8000"
echo ""
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
