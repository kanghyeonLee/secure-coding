# Tiny Second-hand Shopping Platform

Django 기반의 소규모 중고거래 플랫폼입니다. 사용자는 회원가입/로그인 후 상품을 등록하고, 상품을 검색하거나 찜하고, 구매 요청을 보낼 수 있습니다. 상품 수정, 삭제, 거래 상태 변경은 상품 작성자만 수행할 수 있도록 권한을 검증합니다.

## 주요 기능

- 회원가입, 로그인, 로그아웃
- 상품 목록, 검색, 상세 조회
- 상품 등록, 수정, 삭제
- 거래 상태 변경: 판매중, 예약중, 판매완료
- 찜, 찜 취소
- 구매 요청, 구매 요청 취소, 마이페이지 구매 요청 조회
- 마이페이지에서 등록 상품, 찜한 상품, 내가 보낸 구매 요청, 내 상품에 들어온 구매 요청 조회
- Django admin을 통한 사용자 및 상품 관리

## 보안 적용 사항

- Django 기본 password hasher를 사용한 비밀번호 해시 저장
- Django session 기반 인증
- 상품 작성자 기반 수정/삭제/상태변경 권한 검증
- 본인 상품 구매 요청 차단 및 판매완료 상품 구매 요청 차단
- 동일 사용자의 동일 상품 중복 구매 요청 방지
- 상품 삭제 전 브라우저 확인창 표시
- Django CSRF middleware와 `{% csrf_token %}` 적용
- Django ORM 기반 조회로 SQL Injection 위험 감소
- Django template auto escaping 기반 XSS 방어
- 상품 이미지 필수 업로드 및 확장자, MIME 타입, 파일 크기 제한

## 개발 환경

- Python 3.12
- Django 6.0.7
- SQLite
- Pillow

## 설치 및 실행

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_data
python manage.py runserver
```

브라우저에서 아래 주소로 접속합니다.

```txt
http://127.0.0.1:8000/
```

## 환경변수

로컬 개발 환경은 기본값만으로 실행할 수 있습니다. 운영 환경에서는 아래 값을 반드시 별도로 지정합니다.

| 환경변수 | 기본값 | 설명 |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | 개발용 기본값 | 운영 환경에서는 긴 랜덤 문자열로 변경해야 합니다. |
| `DJANGO_DEBUG` | `true` | 운영 환경에서는 `false`로 설정해야 합니다. |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | 허용할 호스트를 쉼표로 구분해 지정합니다. |
| `DJANGO_DB_PATH` | `db.sqlite3` | SQLite DB 파일 경로를 지정합니다. Docker 환경에서는 `/app/data/db.sqlite3`을 사용합니다. |

## 관리자 계정 생성

```bash
.venv/bin/python manage.py createsuperuser
```

관리자 페이지:

```txt
http://127.0.0.1:8000/admin/
```

## 테스트 실행

```bash
.venv/bin/python manage.py test
```

## Docker로 실행

Docker를 사용할 경우 로컬 Python 가상환경 없이 실행할 수 있습니다.

```bash
docker compose up --build
```

`docker-compose.yml`은 컨테이너 시작 시 migration과 `seed_data`를 실행합니다. SQLite DB와 업로드 이미지는 Docker volume에 저장됩니다.

## 샘플 데이터

아래 명령은 기본 카테고리, 샘플 판매자 계정, 샘플 상품, 샘플 이미지를 생성합니다. 여러 번 실행해도 같은 상품이 중복 생성되지 않습니다.

```bash
.venv/bin/python manage.py seed_data
```

샘플 판매자 계정:

```txt
seller1 / SecurePass123!
seller2 / SecurePass123!
seller3 / SecurePass123!
```

샘플 상품 이미지는 Wikimedia Commons의 자유 라이선스 이미지를 사용했다. 상세 출처는 [docs/image-sources.md](docs/image-sources.md)에 정리되어 있다.

## 배포 주의사항

본 프로젝트는 과제 제출과 로컬 실행을 목표로 한 개발용 설정을 기본값으로 제공한다. 실제 운영 배포 시에는 `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=false`, `DJANGO_ALLOWED_HOSTS`를 환경에 맞게 지정하고 HTTPS, 보안 쿠키, HSTS 설정을 추가로 적용해야 한다.

## 프로젝트 구조

```txt
accounts/      회원가입 및 인증 관련 기능
products/      상품, 카테고리, 찜, 구매 요청, 검색, 권한 검증 기능
templates/     서버 렌더링 HTML 템플릿
tiny_market/   Django 프로젝트 설정
docs/          보고서 보조 문서 및 이미지 출처
```
