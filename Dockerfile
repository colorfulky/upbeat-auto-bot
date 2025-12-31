# 1. 베이스 이미지: 파이썬 3.9 버전을 기반으로 합니다. (가볍고 안정적)
FROM python:3.9-slim

# 2. 작업 폴더 설정: 컨테이너 내부의 /app 폴더에서 작업합니다.
WORKDIR /app

# 3. 파일 복사: 내 프로젝트의 requirements.txt를 컨테이너 안으로 복사합니다.
COPY requirements.txt .

# 4. 라이브러리 설치: 복사한 목록대로 필요한 도구들을 설치합니다.
RUN pip install --no-cache-dir -r requirements.txt

# 5. 전체 코드 복사: 나머지 모든 소스 코드를 컨테이너 안으로 복사합니다.
COPY . .

# 6. 실행 명령: 컨테이너가 켜지면 main.py를 실행하라고 명령합니다.
CMD ["python", "main.py"]
