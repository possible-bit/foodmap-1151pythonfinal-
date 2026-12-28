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
if "location" not in st.session_state:
    st.session_state.location = None


# -------------------------
# 地址轉換成緯度、經度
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
# 顯示定位結果
# -------------------------
def show_geocode_result(result):
    """
    根據地址定位結果顯示訊息。
    """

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


# -------------------------
# 頁面標題
# -------------------------
st.title("🍽️ 新增餐廳")
st.write("輸入餐廳資料，確認地址後即可儲存。")


# -------------------------
# 返回美食地圖
# -------------------------
if st.button("← 返回我的美食地圖"):
    st.switch_page("app.py")


# -------------------------
# 餐廳表單
# -------------------------
with st.form("restaurant_form"):

    restaurant_name = st.text_input(
        "餐廳名稱",
        placeholder="例如：中央食堂"
    )

    address = st.text_input(
        "地址",
        placeholder="例如：桃園市中壢區中大路 300 號"
    )

    category = st.selectbox(
        "餐廳類型",
        [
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
            "其他"
        ]
    )

    rating = st.slider(
        "星級評分",
        min_value=0.0,
        max_value=5.0,
        value=4.0,
        step=0.5
    )

    review = st.text_area(
        "用餐心得",
        placeholder="請輸入你的用餐心得，這個欄位可以不填。",
        height=150
    )

    meal_date = st.date_input(
        "用餐日期"
    )

    st.caption("請先確認地址，再儲存餐廳。")

    confirm_address = st.form_submit_button(
        "確認地址"
    )

    save_restaurant = st.form_submit_button(
        "儲存餐廳"
    )


# -------------------------
# 按下「確認地址」
# -------------------------
if confirm_address:

    if address.strip() == "":
        st.session_state.location = None
        st.warning("請先輸入地址。")

    else:
        result = geocode_address(address)
        show_geocode_result(result)


# -------------------------
# 顯示定位結果與地圖預覽
# -------------------------
if st.session_state.location is not None:

    location = st.session_state.location

    latitude = location["latitude"]
    longitude = location["longitude"]
    display_address = location["address"]

    st.subheader("定位結果")

    st.write("緯度：", latitude)
    st.write("經度：", longitude)
    st.write("服務找到的地址：", display_address)

    st.subheader("地圖預覽")

    map_object = folium.Map(
        location=[latitude, longitude],
        zoom_start=16,
        control_scale=True
    )

    folium.Marker(
        location=[latitude, longitude],
        popup=folium.Popup(
            display_address,
            max_width=300
        ),
        tooltip="餐廳位置"
    ).add_to(map_object)

    st_folium(
        map_object,
        width=700,
        height=450,
        returned_objects=[]
    )


# -------------------------
# 按下「儲存餐廳」
# -------------------------
if save_restaurant:

    # 儲存前必須完成地址定位
    if st.session_state.location is None:
        st.error("請先按下「確認地址」，完成地址定位。")

    elif restaurant_name.strip() == "":
        st.error("請輸入餐廳名稱。")

    else:
        location = st.session_state.location

        success, message = insert_restaurant(
            name=restaurant_name,
            address=address,
            category=category,
            rating=rating,
            review=review,
            meal_date=meal_date,
            latitude=location["latitude"],
            longitude=location["longitude"]
        )

        if success:
            st.success(message)

            st.write("已儲存的餐廳：", restaurant_name)
            st.write("地址：", address)
            st.write("類型：", category)
            st.write("評分：", rating)
            st.write("用餐日期：", meal_date)

            # 清除定位資料，避免下一次誤用上一筆座標
            st.session_state.location = None

        else:
            st.error(message)
