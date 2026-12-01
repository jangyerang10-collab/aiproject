import streamlit as st
from openai import OpenAI

# 페이지 기본 설정
st.set_page_config(
    page_title="교육 소감문 작성 도우미",
    page_icon="✍️",
    layout="centered"
)

st.title("✍️ 교육 소감문 작성 도우미")
st.markdown("교육명과 목표 글자 수를 입력하고, 소감문에 녹여낼 핵심 단어를 **5개~15개** 선택해 주세요.")

# OpenAI 클라이언트 초기화 (Streamlit Secrets의 'gpt' 키 사용)
try:
    api_key = st.secrets["gpt"]
    client = OpenAI(api_key=api_key)
except KeyError:
    st.error("⚠️ Streamlit Secrets에 'gpt' 키가 설정되어 있지 않습니다. 설정에서 API 키를 추가해 주세요.")
    st.stop()

# 4개 카테고리별 30개 단어 데이터
WORD_CATEGORIES = {
    "1. 감동과 긍정적인 감정 표현": [
        "벅차다", "뭉클하다", "뿌듯하다", "설레다", "경이롭다", "생생하다"
    ],
    "2. 깨달음과 배움의 깊이": [
        "통찰", "전환점", "시야", "관점", "울림", "자양분", "일깨우다", "재발견"
    ],
    "3. 성찰과 태도의 변화": [
        "되돌아보다", "성찰", "성숙", "극복", "인내", "몰입", "협력", "소통"
    ],
    "4. 미래를 향한 다짐과 포부": [
        "도약", "원동력", "밑거름", "지평", "발판", "실천", "정진", "기여"
    ]
}

# 1. 기본 정보 입력 영역
st.subheader("1. 교육 정보 및 글자 수 입력")
col1, col2 = st.columns([2, 1])

with col1:
    edu_name = st.text_input(
        "어떤 교육에 대한 소감문인가요?",
        placeholder="예: 신입사원 역량 강화 워크숍, 리더십 아카데미 등"
    )

with col2:
    char_count = st.number_input(
        "목표 글자 수 (공백 포함)",
        min_value=100,
        max_value=5000,
        value=800,
        step=100
    )

# 2. 단어 선택 영역 (5개 ~ 15개)
st.subheader("2. 소감문에 포함할 단어 선택 (5개 ~ 15개)")
selected_words = []

for category, words in WORD_CATEGORIES.items():
    st.markdown(f"**{category}**")
    # st.pills 또는 체크박스를 활용해 깔끔하게 단어만 배치
    cols = st.columns(4)
    for idx, word in enumerate(words):
        with cols[idx % 4]:
            if st.checkbox(word, key=f"word_{word}"):
                selected_words.append(word)

# 현재 선택된 단어 개수 안내
num_selected = len(selected_words)
if num_selected < 5:
    st.warning(f"현재 **{num_selected}개** 선택되었습니다. 최소 **5개** 이상 선택해 주세요.")
elif num_selected > 15:
    st.error(f"현재 **{num_selected}개** 선택되었습니다. 최대 **15개**까지만 선택할 수 있습니다.")
else:
    st.success(f"현재 **{num_selected}개** 선택되었습니다. (선택 가능 범위: 5~15개)")

# 3. 선택적 간단한 소감 입력 영역
st.subheader("3. 간단한 메모 또는 핵심 소감 (선택 사항)")
user_note = st.text_area(
    "특별히 기억에 남는 내용이나 강조하고 싶은 경험이 있다면 자유롭게 적어주세요.",
    placeholder="예: 조별 활동에서 팀원들과 의견을 조율하며 소통의 중요성을 크게 느꼈음.",
    height=100
)

st.divider()

# 4. 소감문 생성 버튼 및 결과 출력
if st.button("✨ 소감문 생성하기", type="primary", use_container_width=True):
    if not edu_name.strip():
        st.error("교육명을 입력해 주세요.")
    elif num_selected < 5 or num_selected > 15:
        st.error("단어는 최소 5개에서 최대 15개까지 선택해야 합니다.")
    else:
        with st.spinner("선택하신 단어들을 자연스럽게 엮어 소감문을 작성하고 있습니다..."):
            words_str = ", ".join(selected_words)
            note_prompt = f"\n- 사용자의 추가 메모/핵심 경험: {user_note.strip()}" if user_note.strip() else ""

            system_prompt = (
                "당신은 깊이 있는 통찰과 자연스러운 문장력을 갖춘 에세이 작가입니다. "
                "사용자가 제공한 교육명과 핵심 단어들을 활용하여 진정성 있는 교육 소감문을 작성합니다."
            )

            user_prompt = f"""
다음 조건에 맞추어 교육 소감문을 작성해 주세요.

[작성 조건]
1. 교육명: {edu_name.strip()}
2. 목표 분량: 공백 포함 약 {char_count}자 내외 (목표 글자 수에 최대한 가깝게 작성할 것)
3. 필수 포함 단어 ({num_selected}개): {words_str}
   - 위 단어들을 모두 빠짐없이 본문에 자연스럽게 녹여낼 것 (동사/형용사/명사형은 문맥에 맞게 자연스럽게 활용 가능).
4. 문체: '~했다', '~이다', '~느꼈다'와 같은 담백하고 차분한 에세이·일기 문체(평어체)로 일관되게 작성할 것.
5. 구성: 제목 없이 바로 본문으로 시작하며, 서론(교육 참여 계기 및 첫인상) - 본론(배운 점과 성찰) - 결론(앞으로의 다짐)의 흐름이 자연스럽게 이어지도록 문단을 나눌 것.{note_prompt}
"""

            try:
                response = client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=0.7
                )

                result_text = response.choices[0].message.content.strip()

                st.subheader("📝 완성된 소감문")
                st.text_area(
                    label="생성 결과 (우측 상단 복사 버튼 또는 전체 선택 후 복사하여 사용하세요)",
                    value=result_text,
                    height=350
                )
                st.caption(f"생성된 글자 수: 공백 포함 **{len(result_text)}자** / 공백 제외 **{len(result_text.replace(' ', '').replace(chr(10), ''))}자**")

            except Exception as e:
                st.error(f"소감문 생성 중 오류가 발생했습니다: {e}")
