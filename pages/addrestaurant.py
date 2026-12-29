import html
from datetime import date

import requests
import streamlit as st
import folium

from streamlit_folium import st_folium

from geopy.geocoders import Nominatim
from geopy.exc import GeocoderTimedOut, GeocoderServiceError

from database import init_db, insert_restaurant


# -------------------------
# Streamlit 頁面設定
# -------------------------
st.set_page_config(
    page_title="新增餐廳",
    page_icon="🍽️",
    layout="centered"
)


# -------------------------
# 初始化資料庫
# -------------------------
init_db()


# -------------------------
# 初始化 session_state
# -------------------------
default_session_state = {
    "add_restaurant_step": 1,
    "location": None,
    "restaurant_name": "",
    "address": "",

    # Google Places 搜尋資料
    "google_places": [],
    "google_rating": 0.0,
    "google_maps_url": "",
    "place_id": "",

    "saved_successfully": False,
    "saved_message": ""
}

for key, value in default_session_state.items():
    if key not in st.session_state:
        st.session_state[key] = value


# -------------------------
# 頁面樣式
# -------------------------
st.markdown(
    """
    <style>
    .page-title {
        font-size: 32px;
        font-weight: 700;
        margin-bottom: 4px;
    }

    .page-description {
        color: #666666;
        margin-bottom: 20px;
    }

    .step-title {
        font-size: 23px;
        font-weight: 700;
        margin-top: 12px;
        margin-bottom: 16px;
    }

    .location-card,
    .place-card {
        background-color: #F7F7F5;
        border: 1px solid #E5E5E5;
        border-radius: 12px;
        padding: 16px;
        margin: 12px 0 18px 0;
        line-height: 1.8;
    }

    .success-card {
        background-color: #EAF7EE;
        border: 1px solid #8CCF9B;
        border-radius: 12px;
        padding: 18px;
        margin: 18px 0;
    }

    div.stButton > button {
        min-height: 42px;
        border-radius: 10px;
        font-weight: 600;
    }

    div.stButton > button[kind="primary"] {
        background-color: #E9683E;
        color: white;
        border: none;
    }

    div.stButton > button[kind="primary"]:hover {
        background-color: #D95730;
        color: white;
    }
    </style>
    """,
    unsafe_allow_html=True
)


# =====================================================
# Google Places API
# =====================================================
def search_google_places(query):
    """
    使用 Google Places API 搜尋餐廳。

    回傳：
        list：搜尋結果
        None：找不到 API Key
        "request_error"：網路請求錯誤
        "api_error"：Google API 回傳錯誤
    """

    try:
        api_key = st.secrets["GOOGLE_MAPS_API_KEY"]
    except KeyError:
        return None

    url = "https://places.googleapis.com/v1/places:searchText"

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": (
            "places.id,"
            "places.displayName,"
            "places.formattedAddress,"
            "places.location,"
            "places.rating,"
            "places.googleMapsUri"
        )
    }

    request_body = {
        "textQuery": query,
        "languageCode": "zh-TW",
        "regionCode": "TW",
        "maxResultCount": 5
    }

    try:
        response = requests.post(
            url,
            headers=headers,
            json=request_body,
            timeout=10
        )

        response.raise_for_status()

        response_data = response.json()

        if "error" in response_data:
            return "api_error"

        return response_data.get("places", [])

    except requests.exceptions.RequestException:
        return "request_error"


def get_place_name(place):
    """取得 Google Places 的餐廳名稱。"""

    return (
        place.get("displayName", {})
        .get("text", "")
        .strip()
    )


def get_place_address(place):
    """取得 Google Places 的地址。"""

    return place.get(
        "formattedAddress",
        ""
    ).strip()


def get_place_rating(place):
    """取得 Google Places 的評分。"""

    rating = place.get("rating", 0.0)

    try:
        return float(rating)
    except (TypeError, ValueError):
        return 0.0


def get_place_location(place):
    """取得 Google Places 的緯度與經度。"""

    location = place.get("location", {})

    latitude = location.get("latitude")
    longitude = location.get("longitude")

    if latitude is None or longitude is None:
        return None

    try:
        return {
            "latitude": float(latitude),
            "longitude": float(longitude)
        }
    except (TypeError, ValueError):
        return None


def get_place_id(place):
    """取得 Google Place ID。"""

    return place.get("id", "")


def get_google_maps_url(place):
    """取得 Google 地圖網址。"""

    return place.get("googleMapsUri", "")


# =====================================================
# Nominatim 地址定位
# =====================================================
def geocode_address(address):
    """
    將地址轉換成緯度與經度。

    回傳：
        None：查無地址
        "timeout"：服務逾時
        "service_error"：服務錯誤
        dict：定位成功
    """

    geolocator = Nominatim(
        user_agent="food-map-mvp"
    )

    try:
        location = geolocator.geocode(
            address.strip(),
            exactly_one=True,
            timeout=10
        )

        if location is None:
            return None

        return {
            "latitude": float(location.latitude),
            "longitude": float(location.longitude),
            "display_name": location.address
        }

    except GeocoderTimedOut:
        return "timeout"

    except GeocoderServiceError:
        return "service_error"


def show_geocode_result(result):
    """根據地址定位結果顯示訊息。"""

    if result is None:
        st.session_state.location = None
        st.error("查無此地址，請確認地址後重新輸入。")

    elif result == "timeout":
        st.session_state.location = None
        st.error("地理編碼服務逾時，請稍後再試。")

    elif result == "service_error":
        st.session_state.location = None
        st.error("地理編碼服務發生錯誤，請稍後再試。")

    else:
        st.session_state.location = {
            "latitude": result["latitude"],
            "longitude": result["longitude"],
            "address": result["display_name"]
        }

        st.success("地址定位成功！")


# =====================================================
# 清除流程
# =====================================================
def reset_add_restaurant_flow():
    """清除目前表單與定位資料。"""

    st.session_state.add_restaurant_step = 1
    st.session_state.location = None
    st.session_state.restaurant_name = ""
    st.session_state.address = ""

    st.session_state.google_places = []
    st.session_state.google_rating = 0.0
    st.session_state.google_maps_url = ""
    st.session_state.place_id = ""

    st.session_state.saved_successfully = False
    st.session_state.saved_message = ""

    keys_to_delete = [
        "restaurant_name_input",
        "address_input",
        "google_search_keyword",
        "selected_place_index",
        "category_input",
        "rating_input",
        "review_input",
        "meal_date_input"
    ]

    for key in keys_to_delete:
        if key in st.session_state:
            del st.session_state[key]


# =====================================================
# 地圖預覽
# =====================================================
def display_location_preview():
    """顯示已定位的地址與地圖。"""

    if st.session_state.location is None:
        return

    location = st.session_state.location

    latitude = location["latitude"]
    longitude = location["longitude"]
    display_address = location["address"]

    st.subheader("位置預覽")

    st.markdown(
        f"""
        <div class="location-card">
            <strong>餐廳名稱：</strong>
            {html.escape(st.session_state.restaurant_name)}
            <br>
            <strong>輸入地址：</strong>
            {html.escape(st.session_state.address)}
            <br>
            <strong>定位地址：</strong>
            {html.escape(display_address)}
        </div>
        """,
        unsafe_allow_html=True
    )

    if st.session_state.google_maps_url:
        st.link_button(
            "在 Google 地圖查看",
            st.session_state.google_maps_url
        )

    map_object = folium.Map(
        location=[
            latitude,
            longitude
        ],
        zoom_start=16,
        control_scale=True
    )

    folium.Marker(
        location=[
            latitude,
            longitude
        ],
        popup=folium.Popup(
            html.escape(display_address),
            max_width=320
        ),
        tooltip="餐廳位置",
        icon=folium.Icon(
            color="red",
            icon="cutlery",
            prefix="fa"
        )
    ).add_to(map_object)

    st_folium(
        map_object,
        width=700,
        height=400,
        returned_objects=[]
    )


# =====================================================
# 儲存成功頁面
# =====================================================
def display_success_page():
    """顯示儲存成功頁面。"""

    st.markdown(
        '<div class="page-title">🍽️ 新增餐廳</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        """
        <div class="success-card">
            <h3>✅ 餐廳已成功儲存！</h3>
            <p>你可以返回美食地圖，或繼續新增下一間餐廳。</p>
        </div>
        """,
        unsafe_allow_html=True
    )

    success_col, continue_col = st.columns(2)

    with success_col:
        if st.button(
            "返回美食地圖",
            type="primary",
            use_container_width=True,
            key="back_to_map_after_save"
        ):
            st.switch_page("app.py")

    with continue_col:
        if st.button(
            "繼續新增",
            use_container_width=True,
            key="continue_add_after_save"
        ):
            reset_add_restaurant_flow()
            st.rerun()


# =====================================================
# 儲存成功後停止後續畫面
# =====================================================
if st.session_state.saved_successfully:
    display_success_page()
    st.stop()


# =====================================================
# 頁面標題
# =====================================================
st.markdown(
    '<div class="page-title">🍽️ 新增餐廳</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="page-description">依照兩個步驟完成餐廳新增。</div>',
    unsafe_allow_html=True
)


# =====================================================
# 返回美食地圖
# =====================================================
if st.button(
    "← 返回我的美食地圖",
    key="back_to_map_top"
):
    st.switch_page("app.py")


# =====================================================
# 第一步：確認餐廳位置
# =====================================================
if st.session_state.add_restaurant_step == 1:

    st.markdown(
        '<div class="step-title">1. 確認餐廳位置</div>',
        unsafe_allow_html=True
    )

    # -------------------------------------------------
    # Google Places 搜尋
    # -------------------------------------------------
    st.markdown("### 使用 Google 地圖搜尋")

    google_search_keyword = st.text_input(
        "輸入餐廳名稱或地址",
        placeholder="例如：中央食堂 中央大學",
        key="google_search_keyword"
    )

    search_google_button = st.button(
        "搜尋 Google 地圖",
        type="primary",
        use_container_width=True,
        key="search_google_button"
    )

    if search_google_button:

        if not google_search_keyword.strip():
            st.warning("請先輸入餐廳名稱或地址。")

        else:
            with st.spinner("正在搜尋 Google 地圖……"):
                places = search_google_places(
                    google_search_keyword.strip()
                )

            if places is None:
                st.error(
                    "找不到 Google API Key，請確認 "
                    ".streamlit/secrets.toml 設定。"
                )

            elif places == "request_error":
                st.error(
                    "Google 地圖搜尋連線失敗，請稍後再試。"
                )

            elif places == "api_error":
                st.error(
                    "Google Places API 回傳錯誤，請確認 API 是否啟用。"
                )

            elif not places:
                st.warning(
                    "找不到符合的餐廳，請嘗試加入區域或地址。"
                )

            else:
                st.session_state.google_places = places
                st.success(
                    f"找到 {len(places)} 筆搜尋結果。"
                )

    # -------------------------------------------------
    # 顯示搜尋結果
    # -------------------------------------------------
    places = st.session_state.google_places

    if places:

        st.markdown("#### 請選擇餐廳")

        selected_index = st.selectbox(
            "搜尋結果",
            options=list(range(len(places))),
            format_func=lambda index: (
                f"{get_place_name(places[index])}｜"
                f"{get_place_address(places[index])}"
            ),
            key="selected_place_index"
        )

        selected_place = places[selected_index]

        selected_name = get_place_name(selected_place)
        selected_address = get_place_address(selected_place)
        selected_rating = get_place_rating(selected_place)
        selected_location = get_place_location(selected_place)

        st.markdown(
            f"""
            <div class="place-card">
                <strong>餐廳名稱：</strong>
                {html.escape(selected_name or "未提供")}
                <br>
                <strong>地址：</strong>
                {html.escape(selected_address or "未提供")}
                <br>
                <strong>Google 評分：</strong>
                {
                    selected_rating
                    if selected_rating > 0
                    else "尚無評分"
                }
            </div>
            """,
            unsafe_allow_html=True
        )

        if st.button(
            "將這間餐廳帶入表單",
            type="primary",
            use_container_width=True,
            key="use_selected_place_button"
        ):

            if not selected_name:
                st.error("這筆搜尋結果沒有餐廳名稱。")

            elif not selected_address:
                st.error("這筆搜尋結果沒有地址。")

            elif selected_location is None:
                st.error(
                    "這筆搜尋結果沒有提供座標，請選擇其他餐廳。"
                )

            else:
                st.session_state.restaurant_name = selected_name
                st.session_state.address = selected_address
                st.session_state.google_rating = selected_rating
                st.session_state.place_id = get_place_id(
                    selected_place
                )
                st.session_state.google_maps_url = (
                    get_google_maps_url(selected_place)
                )

                st.session_state.location = {
                    "latitude": selected_location["latitude"],
                    "longitude": selected_location["longitude"],
                    "address": selected_address
                }

                st.session_state.add_restaurant_step = 2
                st.rerun()

    st.divider()

    # -------------------------------------------------
    # 手動輸入地址
    # -------------------------------------------------
    st.markdown("### 或手動輸入餐廳資料")

    restaurant_name = st.text_input(
        "餐廳名稱",
        value=st.session_state.restaurant_name,
        placeholder="例如：中央食堂",
        key="restaurant_name_input"
    )

    address = st.text_input(
        "餐廳地址",
        value=st.session_state.address,
        placeholder="例如：桃園市中壢區中大路 300 號",
        key="address_input"
    )

    confirm_col, clear_col = st.columns(2)

    with confirm_col:
        confirm_address = st.button(
            "確認地址",
            type="primary",
            use_container_width=True,
            key="confirm_address_button"
        )

    with clear_col:
        clear_location = st.button(
            "清除定位",
            use_container_width=True,
            key="clear_location_button"
        )

    if clear_location:
        st.session_state.location = None
        st.session_state.restaurant_name = (
            restaurant_name.strip()
        )
        st.session_state.address = address.strip()
        st.rerun()

    if confirm_address:

        st.session_state.restaurant_name = (
            restaurant_name.strip()
        )
        st.session_state.address = address.strip()

        if not restaurant_name.strip():
            st.error("請先輸入餐廳名稱。")

        elif not address.strip():
            st.error("請先輸入餐廳地址。")

        else:
            with st.spinner("正在確認餐廳位置……"):
                result = geocode_address(address)

            show_geocode_result(result)

            if st.session_state.location is not None:
                st.session_state.add_restaurant_step = 2
                st.rerun()

    if st.session_state.location is not None:
        display_location_preview()


# =====================================================
# 第二步：填寫餐廳詳細資料
# =====================================================
elif st.session_state.add_restaurant_step == 2:

    st.markdown(
        '<div class="step-title">1. 確認餐廳位置</div>',
        unsafe_allow_html=True
    )

    display_location_preview()

    st.markdown(
        '<div class="step-title">2. 填寫餐廳資料</div>',
        unsafe_allow_html=True
    )

    st.caption(
        "地址已確認，請繼續填寫餐廳詳細資料。"
    )

    category = st.selectbox(
        "料理類型",
        options=[
            "台式料理",
            "中式料理",
            "日式料理",
            "韓式料理",
            "美式料理",
            "義式料理",
            "火鍋",
            "燒肉",
            "咖啡廳",
            "甜點",
            "早午餐",
            "飲料",
            "其他"
        ],
        index=0,
        key="category_input"
    )

    default_rating = st.session_state.google_rating

    if default_rating <= 0:
        default_rating = 4.0

    default_rating = min(
        max(default_rating, 0.0),
        5.0
    )

    rating = st.slider(
        "星級評分",
        min_value=0.0,
        max_value=5.0,
        value=float(default_rating),
        step=0.5,
        key="rating_input"
    )

    meal_date = st.date_input(
        "用餐日期",
        value=date.today(),
        key="meal_date_input"
    )

    review = st.text_area(
        "用餐心得（選填）",
        placeholder="請輸入你的用餐心得，這個欄位可以不填。",
        height=150,
        key="review_input"
    )

    save_col, back_col = st.columns(2)

    with save_col:
        save_restaurant = st.button(
            "儲存餐廳",
            type="primary",
            use_container_width=True,
            key="save_restaurant_button"
        )

    with back_col:
        back_to_location = st.button(
            "返回修改地址",
            use_container_width=True,
            key="back_to_location_button"
        )

    if back_to_location:
        st.session_state.add_restaurant_step = 1
        st.rerun()

    if save_restaurant:

        if st.session_state.location is None:
            st.error(
                "尚未完成地址定位，請返回第一步確認地址。"
            )

        elif not st.session_state.restaurant_name.strip():
            st.error("餐廳名稱不能空白。")

        elif not st.session_state.address.strip():
            st.error("地址不能空白。")

        else:
            location = st.session_state.location

            success, message = insert_restaurant(
                name=st.session_state.restaurant_name,
                address=st.session_state.address,
                category=category,
                rating=rating,
                review=review,
                meal_date=meal_date,
                latitude=location["latitude"],
                longitude=location["longitude"]
            )

            if success:
                st.session_state.saved_successfully = True
                st.session_state.saved_message = message
                st.rerun()

            else:
                st.error(message)
