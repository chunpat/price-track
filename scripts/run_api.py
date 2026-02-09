import sys
from pathlib import Path
import uvicorn

# 将 src 目录添加到 path，解决 ModuleNotFoundError 问题
ROOT = Path(__file__).resolve().parents[1]
src_dir = ROOT / "src"
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))

from pricetrack.settings import settings

def main():
    print(f"Starting API on {settings.api_host}:{settings.api_port}")
    uvicorn.run(
        "pricetrack.api:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=True
    )

if __name__ == "__main__":
    main()
