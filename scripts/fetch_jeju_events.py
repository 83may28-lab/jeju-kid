import os
import json
import urllib.request
import urllib.parse
from datetime import datetime

API_KEY = os.environ.get("TOUR_API_KEY", "").strip()
OUTPUT_FILE = "events.json"

AREA_DINING = {
    "제주시": {
        "spot7": "연동 우진해장국 또는 올래국수",
        "food7": "고사리육개장(순한맛 요청) / 고기국수",
        "spot2": "노형동 가족식당 또는 아라동 키즈친화 한식당",
        "food2": "아기 계란찜, 맑은 곰탕국밥, 아기의자 구비",
    },
    "애월/한림": {
        "spot7": "애월 해안도로 돈까스·파스타 맛집",
        "food7": "흑돼지 수제돈까스, 해물크림파스타",
        "spot2": "곽지·협재 인근 좌식/아기의자 완비 한식당",
        "food2": "전복죽, 순두부찌개(안매운맛), 구운 생선",
    },
    "구좌/성산": {
        "spot7": "세화·성산 해녀의부엌 인근 향토식당",
        "food7": "보말칼국수, 한치덮밥(순한맛)",
        "spot2": "성산일출봉 인근 전복죽 전문점",
        "food2": "전복내장죽(순한맛), 계란말이",
    },
    "서귀포/중문": {
        "spot7": "중문·안덕 흑돼지돈까스 & 국수 전문점",
        "food7": "치즈흑돼지돈까스, 멸치국수",
        "spot2": "중문관광단지 내 가족형 한식·죽 전문점",
        "food2": "소고기야채죽, 아기 된장국 정식",
    },
    "남원/표선": {
        "spot7": "표선·남원 해물칼국수 & 감귤디저트 카페",
        "food7": "보말칼국수, 감귤착즙주스",
        "spot2": "표선해비치 인근 아기동반 한식당",
        "food2": "맑은 갈비탕, 흰쌀밥, 계란찜",
    },
}


def classify_area(addr: str) -> str:
    if any(k in addr for k in ["애월", "한림", "한경"]):
        return "애월/한림"
    if any(k in addr for k in ["구좌", "성산", "조천", "우도"]):
        return "구좌/성산"
    if any(k in addr for k in ["남원", "표선", "성읍"]):
        return "남원/표선"
    if any(k in addr for k in ["서귀포", "중문", "안덕", "대정"]):
        return "서귀포/중문"
    return "제주시"


def classify_category(title: str) -> tuple[str, bool]:
    indoor_keywords = ["박물관", "미술관", "전시", "과학", "키즈", "실내", "아쿠아", "공연", "팝업", "체험관"]
    is_indoor = any(k in title for k in indoor_keywords)
    if any(k in title for k in ["전시", "미술", "박물관", "갤러리", "팝업", "아트"]):
        return "전시/박물관", True
    if any(k in title for k in ["과학", "체험", "만들기", "우주", "항공", "로봇"]):
        return "체험/과학", is_indoor
    return "자연/축제", is_indoor


def format_date(raw: str) -> str:
    raw = str(raw or "").strip()
    if len(raw) == 8 and raw.isdigit():
        return f"{raw[:4]}-{raw[4:6]}-{raw[6:8]}"
    return raw


def normalize_service_key(key: str) -> str:
    # 이미 %가 포함된 인코딩 키면 그대로 쓰고, 아니면 URL 인코딩
    if "%" in key:
        return key
    return urllib.parse.quote(key, safe="")


def fetch_from_endpoint(service_name: str, encoded_key: str, today_str: str) -> list:
    url = (
        f"https://apis.data.go.kr/B551011/{service_name}/searchFestival1"
        f"?serviceKey={encoded_key}&numOfRows=60&pageNo=1&MobileOS=ETC&MobileApp=JejuKids"
        f"&_type=json&listYN=Y&arrange=A&areaCode=39&eventStartDate={today_str}"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw_text = resp.read().decode("utf-8", errors="replace")
        data = json.loads(raw_text)

    items = (
        data.get("response", {})
        .get("body", {})
        .get("items", {})
        .get("item", [])
    )
    if isinstance(items, dict):
        items = [items]

    results = []
    for idx, item in enumerate(items):
        title = (item.get("title") or "").strip()
        addr = (item.get("addr1") or "제주특별자치도").strip()
        start_dt = format_date(item.get("eventstartdate"))
        end_dt = format_date(item.get("eventenddate"))
        if not title or not start_dt or not end_dt:
            continue

        area = classify_area(addr)
        category, is_indoor = classify_category(title)
        dining = AREA_DINING[area]

        results.append({
            "id": f"api-{item.get('contentid', idx)}",
            "title": title,
            "subtitle": f"{area}에서 열리는 기간 한정 제주 축제·기획 행사",
            "category": category,
            "indoor": is_indoor,
            "area": area,
            "startDate": start_dt,
            "endDate": end_dt,
            "hours": "10:00 - 18:00 (현장 일정 확인)",
            "closedDays": [],
            "price": "무료 또는 현장 예매",
            "isFree": "무료" in title,
            "address": addr,
            "isSeasonal": True,
            "dining": dining,
            "source": f"한국관광공사 {service_name} 자동수집",
        })
    return results


def fetch_tour_api() -> list:
    if not API_KEY:
        print("TOUR_API_KEY가 비어 있어 기본 데이터만 유지합니다.")
        return []

    encoded_key = normalize_service_key(API_KEY)
    today_str = datetime.now().strftime("%Y%m%d")

    for svc in ["KorService1", "KorService2"]:
        try:
            items = fetch_from_endpoint(svc, encoded_key, today_str)
            print(f"{svc} 조회 성공: {len(items)}건")
            return items
        except Exception as e:
            print(f"{svc} 호출 실패: {e}")

    return []


def main():
    fetched = fetch_tour_api()
    payload = {
        "updatedAt": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "count": len(fetched),
        "events": fetched,
    }
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"events.json 저장 완료: {len(fetched)}건")


if __name__ == "__main__":
    main()
