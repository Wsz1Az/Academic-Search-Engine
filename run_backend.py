"""
从项目根目录启动后端
"""
import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        'backend.main:app',
        host="127.0.0.1",
        port=8000,
        reload=False,  # reload=True 时多进程可能导致请求路由异常，返回空结果
    )
