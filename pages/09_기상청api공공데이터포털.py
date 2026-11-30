
import streamlit as st
import requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from geopy.geocoders import Nominatim
import math

# -------------------------
# 1. 기본 설정
# -------------------------
st.set_page_config(
    page_title="오늘의 날씨",
    page_icon="🌤️",
    layout="wide"
)

st.title("🌤️ 오늘의 날씨")
st.caption("기상청 단기예보 조회서비스를 활용한 날씨 앱")

# -------------------------
# 2. API 키 설정
# -------------------------
# API 키 설정
if "kma-api" not in st.secrets:
    st.error(
        "Secrets에 kma-api 항목이 없습니다. "
        "Streamlit Cloud 설정을 확인해주세요."
    )
    st.stop()

API_KEY = st.secrets["kma-api"]

# -------------------------
# 3. 지역 입력
# -------------------------
st.subheader("📍 지역 선택")

col1, col2, col3 = st.columns(3)

with col1:
    province = st.text_input(
        "시·도",
        placeholder="예: 서울특별시"
    )

with col2:
    city = st.text_input(
        "시·군·구",
        placeholder="예: 강남구"
    )

with col3:
    town = st.text_input(
        "읍·면·동",
        placeholder="예: 역삼동"
    )

# -------------------------
# 4. 주소를 위경도로 변환
# -------------------------
@st.cache_data(ttl=86400)
def get_coordinates(address):
    geolocator = Nominatim(
        user_agent="streamlit_weather_app"
    )

    location = geolocator.geocode(
        address,
        country_codes="kr",
        timeout=15
    )

    if location:
        return location.latitude, location.longitude

    return None


# -------------------------
# 5. 위경도를 기상청 격자로 변환
# -------------------------
def convert_to_grid(lat, lon):
    RE = 6371.00877
    GRID = 5.0
    SLAT1 = 30.0
    SLAT2 = 60.0
    OLON = 126.0
    OLAT = 38.0
    XO = 43
    YO = 136

    DEGRAD = math.pi / 180.0

    re = RE / GRID
    slat1 = SLAT1 * DEGRAD
    slat2 = SLAT2 * DEGRAD
    olon = OLON * DEGRAD
    olat = OLAT * DEGRAD

    sn = math.log(
        math.cos(slat1) / math.cos(slat2)
    ) / math.log(
        math.tan(math.pi / 4 + slat2 / 2)
        / math.tan(math.pi / 4 + slat1 / 2)
    )

    sf = (
        math.tan(math.pi / 4 + slat1 / 2) ** sn
        * math.cos(slat1) / sn
    )

    ro = (
        re * sf
        / math.tan(math.pi / 4 + olat / 2) ** sn
    )

    ra = (
        re * sf
        / math.tan(math.pi / 4 + lat * DEGRAD / 2) ** sn
    )

    theta = lon * DEGRAD - olon
    theta = (theta + math.pi) % (2 * math.pi) - math.pi
    theta *= sn

    x = ra * math.sin(theta) + XO
    y = ro - ra * math.cos(theta) + YO

    return round(x), round(y)


# -------------------------
# 6. 기상청 단기예보 API
# -------------------------
def get_forecast(nx, ny):
    now = datetime.now(ZoneInfo("Asia/Seoul"))

    # 단기예보 발표 시각
    # 02, 05, 08, 11, 14, 17, 20, 23시
    base_hours = [2, 5, 8, 11, 14, 17, 20, 23]

    base_date = now.strftime("%Y%m%d")

    available_hours = [
        h for h in base_hours
        if h <= now.hour
    ]

    if available_hours:
        base_hour = max(available_hours)
    else:
        base_date = (
            now - timedelta(days=1)
        ).strftime("%Y%m%d")
        base_hour = 23

    base_time = f"{base_hour:02d}00"

    url = (
        "https://apis.data.go.kr/1360000/"
        "VilageFcstInfoService_2.0/getVilageFcst"
    )

    params = {
        "serviceKey": API_KEY,
        "pageNo": 1,
        "numOfRows": 1000,
        "dataType": "JSON",
        "base_date": base_date,
        "base_time": base_time,
        "nx": nx,
        "ny": ny
    }

    response = requests.get(
        url,
        params=params,
        timeout=20
    )

    response.raise_for_status()

    data = response.json()

    header = data.get("response", {}).get("header", {})

    if header.get("resultCode") != "00":
        raise ValueError(
            header.get("resultMsg", "API 오류")
        )

    items = (
        data["response"]["body"]["items"]["item"]
    )

    return items


# -------------------------
# 7. 날씨 데이터 정리
# -------------------------
def organize_forecast(items):
    result = {}

    for item in items:
        date = item["fcstDate"]
        time = item["fcstTime"]
        category = item["category"]
        value = item["fcstValue"]

        key = date + time

        if key not in result:
            result[key] = {
                "date": date,
                "time": time
            }

        result[key][category] = value

    return result


# -------------------------
# 8. 날씨 표시
# -------------------------
def weather_icon(value):
    if value == "1":
        return "🌧️"
    elif value == "2":
        return "🌧️"
    elif value == "3":
        return "🌨️"
    elif value == "4":
        return "🌦️"
    elif value == "5":
        return "🌧️"
    elif value == "6":
        return "🌨️"
    elif value == "7":
        return "🌨️"

    return "☀️"


# -------------------------
# 9. 검색 버튼
# -------------------------
if st.button("날씨 조회", type="primary"):

    if not province or not city or not town:
        st.warning("모든 지역을 입력해주세요.")

    else:
        address = f"{province} {city} {town}"

        with st.spinner("날씨 정보를 불러오는 중입니다..."):

            try:
                coordinates = get_coordinates(address)

                if not coordinates:
                    st.error(
                        "지역을 찾을 수 없습니다. "
                        "주소를 다시 확인해주세요."
                    )
                    st.stop()

                lat, lon = coordinates
                nx, ny = convert_to_grid(lat, lon)

                items = get_forecast(nx, ny)
                forecast = organize_forecast(items)

                st.session_state["forecast"] = forecast
                st.session_state["address"] = address

            except Exception as e:
                st.error(f"날씨 정보를 불러오지 못했습니다: {e}")


# -------------------------
# 10. 결과 출력
# -------------------------
if "forecast" in st.session_state:

    forecast = st.session_state["forecast"]
    address = st.session_state["address"]

    st.subheader(f"📍 {address}")

    now = datetime.now(ZoneInfo("Asia/Seoul"))

    today = now.strftime("%Y%m%d")

    today_items = [
        item for item in forecast.values()
        if item["date"] == today
    ]

    if today_items:
        closest = min(
            today_items,
            key=lambda item: abs(
                int(item["time"][:2]) - now.hour
            )
        )

        temp = closest.get("TMP", "-")

        st.markdown(
            f"<h1 style='text-align:center;"
            f"font-size:70px'>{temp}℃</h1>",
            unsafe_allow_html=True
        )

        st.markdown(
            f"<h3 style='text-align:center'>"
            f"{now.strftime('%Y년 %m월 %d일')}</h3>",
            unsafe_allow_html=True
        )

    st.divider()

    st.subheader("📅 날짜별 예보")

    for day_offset in range(4):

        target_date = (
            now.date() + timedelta(days=day_offset)
        )

        date_str = target_date.strftime("%Y%m%d")

        day_items = [
            item for item in forecast.values()
            if item["date"] == date_str
        ]

        if not day_items:
            st.info(
                f"{target_date.strftime('%m월 %d일')} "
                "예보 데이터가 없습니다."
            )
            continue

        st.markdown(
            f"### {target_date.strftime('%m월 %d일')} "
            f"({['오늘', '내일', '모레', '글피'][day_offset]})"
        )

        periods = [
            ("아침", 6),
            ("정오", 12),
            ("저녁", 18)
        ]

        cols = st.columns(3)

        for col, (period_name, target_hour) in zip(
            cols, periods
        ):

            closest = min(
                day_items,
                key=lambda item: abs(
                    int(item["time"][:2]) - target_hour
                )
            )

            temp = closest.get("TMP", "-")
            sky = closest.get("SKY", "1")
            pty = closest.get("PTY", "0")
            pop = closest.get("POP", "-")

            with col:
                st.metric(
                    label=period_name,
                    value=f"{temp}℃"
                )

                st.write(weather_icon(pty if pty != "0" else sky))

                st.write(f"강수확률: {pop}%")

        st.divider()
