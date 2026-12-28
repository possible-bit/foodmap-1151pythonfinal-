import html

import streamlit as st
import folium

from streamlit_folium import st_folium

from database import init_db, search_restaurants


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
# 新增餐廳按鈕樣式
# -------------------------
st.markdown(
    """
    <style>
    div.stButton > button[kind="primary"] {
        background-color: #FF4B4B;
        color: white;
        border-radius: 50%;
        width: 60px;
        height: 60px;
        font-size: 28px;
        border: none;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
        padding: 0;
    }

    div.stButton > button[kind="primary"]:hover {
        background-color: #FF3333;
        box-shadow: 0 6px 16px rgba(0, 0, 0, 0.4);
        transform: scale(1.05);
    }
    </style>
    """,
    unsafe_allow_html=True
)


# -------------------------
# 頁面標題
# -------------------------
st.title("🗺️ 我的美食地圖")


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
# 從 SQLite 搜尋餐廳
# -------------------------
restaurants = search_restaurants(
    name_keyword=restaurant_keyword,
    min_rating=min_rating
)


# -------------------------
# 結果數量與新增按鈕
# -------------------------
result_col, add_col = st.columns([6, 1])

with result_col:
    if len(restaurants) == 0:
        st.info("目前沒有符合搜尋條件的餐廳。")
    else:
        st.write(f"找到 {len(restaurants)} 間餐廳")

with add_col:
    if st.button(
        "➕",
        type="primary",
        key="add_btn"
    ):
        st.switch_page("pages/addrestaurant.py")


# -------------------------
# 計算地圖中心
# -------------------------
if len(restaurants) == 0:
    map_latitude = 24.9675
    map_longitude = 121.1950
    zoom_level = 13

else:
    map_latitude = sum(
        restaurant["latitude"]
        for restaurant in restaurants
    ) / len(restaurants)

    map_longitude = sum(
        restaurant["longitude"]
        for restaurant in restaurants
    ) / len(restaurants)

    zoom_level = 14


# -------------------------
# 建立地圖
# -------------------------
map_object = folium.Map(
    location=[
        map_latitude,
        map_longitude
    ],
    zoom_start=zoom_level,
    control_scale=True
)


# -------------------------
# 建立 Marker
# -------------------------
for restaurant in restaurants:
    name = html.escape(str(restaurant["name"]))
    address = html.escape(
        str(restaurant["address"] or "未提供")
    )
    category = html.escape(
        str(restaurant["category"] or "未分類")
    )
    rating = restaurant["rating"]
    review = html.escape(
        str(restaurant["review"] or "尚未填寫心得")
    )
    meal_date = html.escape(
        str(restaurant["meal_date"] or "未提供")
    )

    popup_html = f"""
        <div style="width: 240px;">
            <h4>🍽️ {name}</h4>
            <p>⭐ 評分：{rating} / 5</p>
            <p>類型：{category}</p>
            <p>用餐日期：{meal_date}</p>
            <p>地址：{address}</p>
            <hr>
            <p>心得：{review}</p>
        </div>
    """

    folium.Marker(
        location=[
            restaurant["latitude"],
            restaurant["longitude"]
        ],
        tooltip=f"{name}｜⭐ {rating}",
        popup=folium.Popup(
            popup_html,
            max_width=320
        ),
        icon=folium.Icon(
            color="red",
            icon="cutlery",
            prefix="fa"
        )
    ).add_to(map_object)


# -------------------------
# 顯示地圖
# -------------------------
st_folium(
    map_object,
    width=700,
    height=600,
    returned_objects=[]
)
