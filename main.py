"""PyCharm / 命令行启动入口。

用法：
    python main.py                 # 不自动重载，适合 PyCharm 调试/断点
    python main.py --reload        # 修改代码后自动重载
    python main.py --port 8001     # 指定端口

生产环境仍建议使用：
    uvicorn app.main:app --host 0.0.0.0 --port 8000
"""

import argparse
import os

import uvicorn


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="启动 FlowDesk FastAPI 服务")
    parser.add_argument("--host", default=os.getenv("APP_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("APP_PORT", "8000")))
    parser.add_argument(
        "--reload",
        action="store_true",
        help="监听 app/ 目录并自动重载；PyCharm 调试时不要开启",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    uvicorn.run(
        "app.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        reload_dirs=["app"] if args.reload else None,
        log_level="info",
    )


if __name__ == "__main__":
    main()
