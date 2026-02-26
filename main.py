from fastapi import FastAPI, HTTPException, Depends
from fastapi.responses import RedirectResponse, FileResponse
from pydantic import HttpUrl
from sqlalchemy import Column, Integer, String, ForeignKey, update
from sqlalchemy.orm import Session
from sqlalchemy.ext.declarative import declarative_base
from utils import encode
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
from sqlalchemy.exc import OperationalError
import time

# 1. DB 설정
SQLALCHEMY_DATABASE_URL = "mysql+pymysql://root:@db/url_shortener_db"
engine = create_engine(SQLALCHEMY_DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# 2. 모델 정의 (이미지 전략 반영)
class URLMapping(Base):
    __tablename__ = "url_mappings"
    id = Column(Integer, primary_key=True, index=True)
    long_url = Column(String(2048), nullable=False)
    short_url = Column(String(10), index=True) # 조회 최적화용

class Analytics(Base):
    __tablename__ = "analytics"
    id = Column(Integer, primary_key=True, index=True)
    url_id = Column(Integer, ForeignKey("url_mappings.id"))
    click_count = Column(Integer, default=0)

# 테이블 생성
for _ in range(30):
    try:
        Base.metadata.create_all(bind=engine)
        break
    except OperationalError:
        # Wait for MySQL container initialization on startup.
        time.sleep(1)
else:
    raise RuntimeError("Database is not ready after waiting 30 seconds.")

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # 모든 출처 허용 (테스트용)
    allow_credentials=True,
    allow_methods=["*"], # 모든 HTTP 메서드 허용
    allow_headers=["*"], # 모든 헤더 허용
)

BASE_DIR = Path(__file__).resolve().parent

# 3. DB 세션 획득 함수 (Dependency)
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

import redis
import json

# Redis 연결 설정
# decode_responses=True를 해야 바이트가 아닌 문자열로 바로 읽어옵니다.
rd = redis.Redis(host='redis', port=6379, db=0, decode_responses=True)

# 4. API 엔드포인트
@app.get("/")
def index():
    return FileResponse(BASE_DIR / "index.html")

@app.post("/shorten")
def shorten_url(url: HttpUrl, db: Session = Depends(get_db)): # db 주입 추가
    # URL 저장
    new_url = URLMapping(long_url=str(url))
    db.add(new_url)
    db.commit()
    db.refresh(new_url)
    
    # ID 인코딩 후 업데이트
    short_id = encode(new_url.id)
    new_url.short_url = short_id
    
    # Analytics 레코드 생성 (쓰기 경로 분리)
    new_stats = Analytics(url_id=new_url.id, click_count=0)
    db.add(new_stats)
    db.commit()
    
    return {"short_url": f"http://localhost:8000/{short_id}"}

@app.get("/{short_id}")
def redirect_to_long(short_id: str, db: Session = Depends(get_db)):
    # [Step 1] Redis에서 먼저 찾기 (성능 100배 향상 포인트!)
    cached_url = rd.get(short_id)
    if cached_url:
        print("⚡ Redis Cache Hit!")
        # 클릭 수는 백그라운드에서 나중에 올려도 되지만, 일단 로직은 유지합니다.
        return RedirectResponse(url=cached_url, status_code=302)

    # [Step 2] Redis에 없으면 MySQL 조회 (Cache Miss)
    print("🐌 MySQL DB Lookup...")
    url_item = db.query(URLMapping).filter(URLMapping.short_url == short_id).first()
    
    if not url_item:
        raise HTTPException(status_code=404, detail="URL not found")

    # [Step 3] 찾은 데이터를 Redis에 저장 (다음번엔 빠르게!)
    # ex=3600은 1시간 동안만 캐싱하겠다는 뜻입니다 (메모리 관리용).
    rd.set(short_id, url_item.long_url, ex=3600)

    # [Step 4] Analytics 업데이트
    db.execute(
        update(Analytics)
        .where(Analytics.url_id == url_item.id)
        .values(click_count=Analytics.click_count + 1)
    )
    db.commit()

    return RedirectResponse(url=url_item.long_url, status_code=302)