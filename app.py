import html
from datetime import date

import streamlit as st
import folium

from streamlit_folium import st_folium

from geopy.geocoders import Nominatim
from geopy.exc import GeocoderTimedOut, GeocoderServiceError

from database import (
    init_db,
    search_restaurants,
    update_restaurant,
    delete_restaurant
)


# -------------------------
# Streamlit 頁面設定
# -------------------------
st.set_page_config(
    page_title="我的美食地圖",
    page_icon="🗺️",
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
    "editing_restaurant_id": None,
    "delete_restaurant_id": None,
    "view_mode": "地圖＋清單",
    "map_target_restaurant_id": None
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
    /* -------------------------
       頁面標題
    ------------------------- */
    h1 {
        margin-bottom: 0.25rem;
    }

    /* -------------------------
       一般按鈕
    ------------------------- */
    div.stButton > button {
        border-radius: 10px;
        min-height: 40px;
        font-weight: 600;
    }

    /* -------------------------
       主要按鈕
    ------------------------- */
    div.stButton > button[kind="primary"] {
        background-color: #E9683E;
        color: white;
        border: none;
    }

    div.stButton > button[kind="primary"]:hover {
        background-color: #D95730;
        color: white;
    }

    /* -------------------------
       餐廳卡片
    ------------------------- */
    .restaurant-card {
        border: 1px solid #E4E4E4;
        border-radius: 16px;
        padding: 16px;
        margin: 0 0 10px 0;
        background-color: #FFFFFF;
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
    }

    .restaurant-card-header {
        display: flex;
        justify-content: space-between;
        align-items: flex-start;
        gap: 16px;
        margin-bottom: 6px;
    }

    .restaurant-name {
        color: #222222;
        font-size: 20px;
        font-weight: 700;
        line-height: 1.4;
    }

    .restaurant-rating {
        color: #C88618;
        font-size: 17px;
        font-weight: 700;
        white-space: nowrap;
    }

    .restaurant-category {
        color: #777777;
        font-size: 15px;
        margin-bottom: 6px;
    }

    .restaurant-review {
        color: #333333;
        font-size: 15px;
        line-height: 1.6;
        margin-bottom: 9px;
    }

    .restaurant-empty-review {
        color: #999999;
        font-size: 14px;
        font-style: italic;
        line-height: 1.6;
        margin-bottom: 9px;
    }

    .restaurant-address,
    .restaurant-date {
        color: #666666;
        font-size: 14px;
        line-height: 1.6;
        margin-top: 3px;
    }

    /* -------------------------
       編輯表單外框
    ------------------------- */
    .edit-box {
        border: 1px solid #E4E4E4;
        border-radius: 14px;
        padding: 16px;
        margin-bottom: 12px;
        background-color: #FAFAF9;
    }

    /* -------------------------
       刪除確認
    ------------------------- */
    .delete-box {
        border: 1px solid #F1C27D;
        border-radius: 12px;
        padding: 12px;
        margin: 8px 0 12px 0;
        background-color: #FFF8EA;
        color: #6B4F1D;
    }
    </style>
    """,
    unsafe_allow_html=True
)


# -------------------------
# 地址定位
# -------------------------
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


# -------------------------
# 評分樣式
# -------------------------
def get_rating_style(rating):
    """
    根據評分回傳標記顏色與文字。
    """

    if rating >= 4.0:
        return {
            "color": "#E4572E",
            "category": "非常推薦"
        }

    if rating >= 3.0:
        return {
            "color": "#E9952F",
            "category": "值得考慮"
        }

    return {
        "color": "#D8B52F",
        "category": "普通或不推薦"
    }


# -------------------------
# 建立評分水滴標記
# -------------------------
def create_rating_marker(rating):
    """
    建立中央顯示評分的水滴形標記。
    """

    rating_style = get_rating_style(rating)

    marker_color = rating_style["color"]
    rating_text = f"{rating:.1f}"

    marker_html = f"""
    <div style="
        width: 48px;
        height: 58px;
        position: relative;
    ">
        <div style="
            width: 44px;
            height: 44px;
            background-color: {marker_color};
            border-radius: 50% 50% 50% 0;
            transform: rotate(-45deg);
            position: absolute;
            top: 0;
            left: 2px;
            box-shadow: 0 2px 5px rgba(0, 0, 0, 0.25);
        ">
            <div style="
                width: 44px;
                height: 44px;
                display: flex;
                align-items: center;
                justify-content: center;
                color: white;
                font-size: 14px;
                font-weight: bold;
                transform: rotate(45deg);
            ">
                {rating_text}
            </div>
        </div>
    </div>
    """

    return folium.DivIcon(
        html=marker_html,
        icon_size=(48, 58),
        icon_anchor=(24, 58),
        class_name="rating-marker"
    )


# -------------------------
# 建立餐廳地圖
# -------------------------
def create_restaurant_map(restaurants):
    """
    建立餐廳地圖。
    """

    if len(restaurants) == 0:
        return folium.Map(
            location=[
                24.9675,
                121.1950
            ],
            zoom_start=13,
            control_scale=True
        )

    map_object = folium.Map(
        location=[
            restaurants[0]["latitude"],
            restaurants[0]["longitude"]
        ],
        zoom_start=14,
        control_scale=True
    )

    marker_locations = []

    for restaurant in restaurants:
        try:
            rating = float(restaurant["rating"])
        except (TypeError, ValueError):
            rating = 0.0

        rating_style = get_rating_style(rating)

        name = html.escape(
            str(restaurant["name"] or "未命名餐廳")
        )

        address = html.escape(
            str(restaurant["address"] or "未提供")
        )

        category = html.escape(
            str(restaurant["category"] or "未分類")
        )

        review = html.escape(
            str(restaurant["review"] or "尚未填寫心得")
        )

        meal_date = html.escape(
            str(restaurant["meal_date"] or "未提供")
        )

        rating_text = f"{rating:.1f}"

        popup_html = f"""
        <div style="width: 240px;">
            <h4>🍽️ {name}</h4>
            <p>⭐ 評分：{rating_text} / 5</p>
            <p>分類：{rating_style["category"]}</p>
            <p>料理類型：{category}</p>
            <p>用餐日期：{meal_date}</p>
            <p>地址：{address}</p>
            <hr>
            <p>心得：{review}</p>
        </div>
        """

        latitude = restaurant["latitude"]
        longitude = restaurant["longitude"]

        marker_locations.append(
            [
                latitude,
                longitude
            ]
        )

        folium.Marker(
            location=[
                latitude,
                longitude
            ],
            tooltip=(
                f"{name}｜⭐ {rating_text}｜"
                f"{rating_style['category']}"
            ),
            popup=folium.Popup(
                popup_html,
                max_width=320
            ),
            icon=create_rating_marker(rating)
        ).add_to(map_object)

    if len(marker_locations) > 0:
        map_object.fit_bounds(
            marker_locations,
            padding=(30, 30)
        )

    return map_object


# -------------------------
# 顯示編輯表單
# -------------------------
def display_edit_form(restaurant):
    """
    顯示單筆餐廳編輯表單。
    """

    restaurant_id = restaurant["id"]

    st.markdown(
        '<div class="edit-box">',
        unsafe_allow_html=True
    )

    st.markdown("### 編輯餐廳")

    with st.form(
        f"edit_restaurant_form_{restaurant_id}"
    ):
        edit_name = st.text_input(
            "餐廳名稱",
            value=restaurant["name"]
        )

        edit_address = st.text_input(
            "地址",
            value=restaurant["address"]
        )

        category_options = [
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
        ]

        original_category = restaurant["category"]

        if original_category not in category_options:
            category_options.append(original_category)

        category_index = category_options.index(
            original_category
        )

        edit_category = st.selectbox(
            "料理類型",
            options=category_options,
            index=category_index
        )

        try:
            original_rating = float(
                restaurant["rating"]
            )
        except (TypeError, ValueError):
            original_rating = 0.0

        edit_rating = st.slider(
            "星級評分",
            min_value=0.0,
            max_value=5.0,
            value=original_rating,
            step=0.5
        )

        try:
            original_date = date.fromisoformat(
                str(restaurant["meal_date"])
            )
        except (TypeError, ValueError):
            original_date = date.today()

        edit_meal_date = st.date_input(
            "用餐日期",
            value=original_date
        )

        edit_review = st.text_area(
            "用餐心得",
            value=restaurant["review"] or "",
            height=120
        )

        update_col, cancel_col = st.columns(2)

        with update_col:
            update_button = st.form_submit_button(
                "儲存修改",
                type="primary",
                use_container_width=True
            )

        with cancel_col:
            cancel_button = st.form_submit_button(
                "取消",
                use_container_width=True
            )

    st.markdown(
        "</div>",
        unsafe_allow_html=True
    )

    if cancel_button:
        st.session_state.editing_restaurant_id = None
        st.rerun()

    if update_button:

        if not edit_name.strip():
            st.error("餐廳名稱不能空白。")
            return

        if not edit_address.strip():
            st.error("地址不能空白。")
            return

        latitude = restaurant["latitude"]
        longitude = restaurant["longitude"]

        address_changed = (
            edit_address.strip()
            != restaurant["address"].strip()
        )

        if address_changed:
            with st.spinner("正在重新確認地址……"):
                location_result = geocode_address(
                    edit_address
                )

            if location_result is None:
                st.error(
                    "查無修改後的地址，請重新確認。"
                )
                return

            if location_result == "timeout":
                st.error(
                    "地理編碼服務逾時，請稍後再試。"
                )
                return

            if location_result == "service_error":
                st.error(
                    "地理編碼服務發生錯誤，請稍後再試。"
                )
                return

            latitude = location_result["latitude"]
            longitude = location_result["longitude"]

        success, message = update_restaurant(
            restaurant_id=restaurant_id,
            name=edit_name,
            address=edit_address,
            category=edit_category,
            rating=edit_rating,
            review=edit_review,
            meal_date=edit_meal_date,
            latitude=latitude,
            longitude=longitude
        )

        if success:
            st.success(message)
            st.session_state.editing_restaurant_id = None
            st.rerun()

        else:
            st.error(message)


# -------------------------
# 顯示餐廳卡片
# -------------------------
def display_restaurant_card(restaurant):
    """
    顯示單筆餐廳卡片。

    卡片直接顯示所有餐廳資訊：
    - 餐廳名稱
    - 評分
    - 料理類型
    - 用餐心得
    - 地址
    - 用餐日期
    """

    restaurant_id = restaurant["id"]

    try:
        rating = float(restaurant["rating"])
    except (TypeError, ValueError):
        rating = 0.0

    name = html.escape(
        str(restaurant["name"] or "未命名餐廳")
    )

    category = html.escape(
        str(restaurant["category"] or "未分類")
    )

    address = html.escape(
        str(restaurant["address"] or "未提供")
    )

    review_value = (
        str(restaurant["review"]).strip()
        if restaurant["review"]
        else ""
    )

    review = html.escape(review_value)

    meal_date = html.escape(
        str(restaurant["meal_date"] or "未提供")
    )

    if review:
        review_html = f"""
        <div class="restaurant-review">
            {review}
        </div>
        """
    else:
        review_html = """
        <div class="restaurant-empty-review">
            尚未填寫用餐心得
        </div>
        """

    # 注意：
    # 這裡用單一 f-string 放入完整 HTML，
    # 不會讓 <div> 標籤被拆成一般文字。
    card_html = f"""
    <div class="restaurant-card">
        <div class="restaurant-card-header">
            <div class="restaurant-name">
                {name}
            </div>

            <div class="restaurant-rating">
                ★ {rating:.1f}
            </div>
        </div>

        <div class="restaurant-category">
            {category}
        </div>

        {review_html}

        <div class="restaurant-address">
            📍 {address}
        </div>

        <div class="restaurant-date">
            📅 用餐日期：{meal_date}
        </div>
    </div>
    """

    st.markdown(
        card_html,
        unsafe_allow_html=True
    )

    # -------------------------
    # 卡片功能按鈕
    # -------------------------
    location_col, edit_col, delete_col = st.columns(
        [1.5, 1, 1]
    )

    with location_col:
        if st.button(
            "⌖ 地圖位置",
            key=f"location_{restaurant_id}",
            use_container_width=True
        ):
            st.session_state.map_target_restaurant_id = (
                restaurant_id
            )
            st.session_state.view_mode = "地圖"
            st.rerun()

    with edit_col:
        if st.button(
            "編輯",
            key=f"edit_{restaurant_id}",
            use_container_width=True
        ):
            st.session_state.editing_restaurant_id = (
                restaurant_id
            )
            st.rerun()

    with delete_col:
        if st.button(
            "刪除",
            key=f"delete_{restaurant_id}",
            use_container_width=True
        ):
            st.session_state.delete_restaurant_id = (
                restaurant_id
            )
            st.rerun()

    # -------------------------
    # 刪除確認區塊
    # -------------------------
    if (
        st.session_state.delete_restaurant_id
        == restaurant_id
    ):
        st.markdown(
            f"""
            <div class="delete-box">
                確定要刪除「{name}」嗎？此操作無法復原。
            </div>
            """,
            unsafe_allow_html=True
        )

        confirm_col, cancel_col = st.columns(2)

        with confirm_col:
            if st.button(
                "確定刪除",
                type="primary",
                key=f"confirm_delete_{restaurant_id}",
                use_container_width=True
            ):
                success, message = delete_restaurant(
                    restaurant_id
                )

                if success:
                    st.success(message)
                    st.session_state.delete_restaurant_id = None
                    st.rerun()
                else:
                    st.error(message)

        with cancel_col:
            if st.button(
                "取消刪除",
                key=f"cancel_delete_{restaurant_id}",
                use_container_width=True
            ):
                st.session_state.delete_restaurant_id = None
                st.rerun()

    st.divider()


# -------------------------
# 頁面標題與新增餐廳按鈕
# -------------------------
title_col, add_col = st.columns([5, 1])

with title_col:
    st.title("🗺️ 我的美食地圖")

with add_col:
    if st.button(
        "＋ 新增餐廳",
        type="primary",
        use_container_width=True,
        key="add_restaurant_button"
    ):
        st.switch_page("pages/addrestaurant.py")


# -------------------------
# 搜尋區
# -------------------------
st.subheader("搜尋餐廳")

search_col, rating_col = st.columns([2, 1])

with search_col:
    restaurant_keyword = st.text_input(
        "搜尋餐廳",
        placeholder="輸入餐廳名稱",
        label_visibility="collapsed"
    )

with rating_col:
    min_rating = st.selectbox(
        "最低評分",
        options=[
            0.0,
            1.0,
            2.0,
            3.0,
            4.0,
            4.5,
            5.0
        ],
        index=0,
        format_func=lambda value: (
            "所有評分"
            if value == 0.0
            else f"{value:.1f} 顆星以上"
        ),
        label_visibility="collapsed"
    )


# -------------------------
# 取得搜尋結果
# -------------------------
restaurants = search_restaurants(
    name_keyword=restaurant_keyword,
    min_rating=min_rating
)


# -------------------------
# 顯示結果數量與顯示方式
# -------------------------
result_col, view_col = st.columns([2, 1])

with result_col:
    if len(restaurants) == 0:
        st.info("目前沒有符合搜尋條件的餐廳。")
    else:
        st.write(
            f"找到 {len(restaurants)} 間餐廳"
        )

with view_col:
    view_options = [
        "地圖",
        "清單",
        "地圖＋清單"
    ]

    if st.session_state.view_mode not in view_options:
        st.session_state.view_mode = "地圖＋清單"

    selected_index = view_options.index(
        st.session_state.view_mode
    )

    view_mode = st.radio(
        "顯示方式",
        options=view_options,
        index=selected_index,
        horizontal=True,
        label_visibility="collapsed"
    )

    st.session_state.view_mode = view_mode


# -------------------------
# 顯示地圖
# -------------------------
if view_mode in [
    "地圖",
    "地圖＋清單"
]:
    st.subheader("餐廳地圖")

    map_object = create_restaurant_map(
        restaurants
    )

    st_folium(
        map_object,
        width=700,
        height=600,
        returned_objects=[]
    )


# -------------------------
# 顯示餐廳清單
# -------------------------
if view_mode in [
    "清單",
    "地圖＋清單"
]:
    st.subheader("餐廳清單")

    if len(restaurants) == 0:
        st.info("目前沒有餐廳可以顯示。")

    else:
        for restaurant in restaurants:
            restaurant_id = restaurant["id"]

            if (
                st.session_state.editing_restaurant_id
                == restaurant_id
            ):
                display_edit_form(restaurant)
            else:
                display_restaurant_card(restaurant)
