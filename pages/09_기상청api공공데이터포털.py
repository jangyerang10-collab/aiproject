
import streamlit as st
import requests
import math
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from geopy.geocoders import Nominatim

# -----------------------------------
# 1. 기본 설정
# -----------------------------------
st.set_page_config(
    page_title="오늘의 날씨",
    page_icon="🌤️",
    layout="wide"
)

st.title("🌤️ 오늘의 날씨")
st.caption("기상청 단기예보 조회서비스")

# -----------------------------------
# 2. API 키 불러오기
# -----------------------------------
def get_api_key():
    # 지원하는 Secrets 이름
    possible_keys = ["kma-api", "KMA_API_KEY"]

    for key in possible_keys:
        if key in st.secrets:
            value = st.secrets[key]

            # Secrets에 딕셔너리 형태로 저장한 경우
            if isinstance(value, dict):
                if "key" in value:
                    return value["key"]

            return value

    return None


API_KEY = get_api_key()

if not API_KEY:
    st.error(
        "기상청 API 키를 찾을 수 없습니다.\n\n"
        "Streamlit Cloud의 Settings → Secrets에서 "
        "kma-api 항목을 확인해주세요."
    )
    st.stop()

# -----------------------------------
# 3. 지역 선택
# -----------------------------------
st.subheader("📍 지역 선택")

col1, col2, col3 = st.columns(3)

with col1:
    province = st.text_input(
        "시·도",
        placeholder="서울특별시"
    )

with col2:
    city = st.text_input(
        "시·군·구",
        placeholder="강남구"
    )

with col3:
    town = st.text_input(
        "읍·면·동",
        placeholder="역삼동"
    )

# -----------------------------------
# 4. 주소 → 위도, 경도
# -----------------------------------
@st.cache_data(ttl=86400)
def get_coordinates(address):
    geolocator = Nominatim(
        user_agent="weather_app_streamlit"
    )

    location = geolocator.geocode(
        address,
        country_codes="kr",
        timeout=15
    )

    if location:
        return location.latitude, location.longitude

    return None


# -----------------------------------
# 5. 위경도 → 기상청 격자
# -----------------------------------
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


# -----------------------------------
# 6. 기상청 API 요청
# -----------------------------------
def get_forecast(nx, ny):
    now = datetime.now(ZoneInfo("Asia/Seoul"))

    # 기상청 단기예보 발표 시각
    base_hours = [2, 5, 8, 11, 14, 17, 20, 23]

    base_date = now.strftime("%Y%m%d")

    available_hours = [
        hour for hour in base_hours
        if hour <= now.hour
    ]

    if available_hours:
        base_hour = max(available_hours)
    else:
        yesterday = now - timedelta(days=1)
        base_date = yesterday.strftime("%Y%m%d")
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
        timeout=30
    )

    response.raise_for_status()

    data = response.json()

    header = data.get("response", {}).get("header", {})

    if header.get("resultCode") != "00":
        raise ValueError(
            header.get("resultMsg", "기상청 API 오류")
        )

    items = (
        data["response"]["body"]["items"]["item"]
    )

    return items


# -----------------------------------
# 7. 예보 데이터 정리
# -----------------------------------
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


# -----------------------------------
# 8. 날씨 아이콘
# -----------------------------------
def get_weather_icon(pty, sky):
    if pty == "1":
        return "🌧️ 비"
    elif pty == "2":
        return "🌨️ 비/눈"
    elif pty == "3":
        return "❄️ 눈"
    elif pty == "4":
        return "🌦️ 소나기"

    if sky == "1":
        return "☀️ 맑음"
    elif sky == "3":
        return "⛅ 구름 많음"
    elif sky == "4":
        return "☁️ 흐림"

    return "🌤️"


# -----------------------------------
# 9. 날씨 조회
# -----------------------------------
if st.button("날씨 조회", type="primary"):

    if not province or not city or not town:
        st.warning("지역을 모두 입력해주세요.")

    else:
        address = f"{province} {city} {town}"

        try:
            with st.spinner("날씨 정보를 불러오는 중입니다..."):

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

        except requests.exceptions.Timeout:
            st.error("기상청 서버 응답 시간이 초과되었습니다.")

        except requests.exceptions.RequestException:
            st.error(
                "기상청 API 연결에 실패했습니다. "
                "API 키와 서비스 신청 상태를 확인해주세요."
            )

        except Exception as e:
            st.error(f"오류가 발생했습니다: {e}")


# -----------------------------------
# 10. 날씨 결과 표시
# -----------------------------------
if "forecast" in st.session_state:

    forecast = st.session_state["forecast"]
    address = st.session_state["address"]

    now = datetime.now(ZoneInfo("Asia/Seoul"))
    today = now.strftime("%Y%m%d")

    st.subheader(f"📍 {address}")

    # 오늘 예보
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
            f"""
            <div style="text-align:center;
                        padding:20px;
                        background-color:#eaf4ff;
                        border-radius:15px;">
                <h2 style="color:#333;">
                    {now.strftime('%Y년 %m월 %d일')}
                </h2>
                <h1 style="font-size:70px;color:#222;">
                    {temp}℃
                </h1>
                <h3 style="color:#444;">
                    {get_weather_icon(
                        closest.get("PTY", "0"),
                        closest.get("SKY", "1")
                    )}
                </h3>
            </div>
            """,
            unsafe_allow_html=True
        )

        temps = [
            float(item["TMP"])
            for item in today_items
            if item.get("TMP") not in [None, "-"]
        ]

        if temps:
            col1, col2 = st.columns(2)

            col1.metric(
                "오늘 최고기온",
                f"{max(temps):.1f}℃"
            )

            col2.metric(
                "오늘 최저기온",
                f"{min(temps):.1f}℃"
            )

    st.divider()

    # 오늘부터 3일 뒤까지
    st.subheader("📅 4일간의 날씨 예보")

    periods = [
        ("아침", 6),
        ("정오", 12),
        ("저녁", 18)
    ]

    for day_offset in range(4):

        target_date = (
            now.date() + timedelta(days=day_offset)
        )

        date_str = target_date.strftime("%Y%m%d")

        day_items = [
            item for item in forecast.values()
            if item["date"] == date_str
        ]

        day_names = ["오늘", "내일", "모레", "글피"]

        st.markdown(
            f"### {target_date.strftime('%m월 %d일')} "
            f"({day_names[day_offset]})"
        )

        if not day_items:
            st.info("해당 날짜의 예보 데이터가 없습니다.")
            continue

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

                st.write(get_weather_icon(pty, sky))

                st.write(f"강수확률: {pop}%")

        st.divider()
