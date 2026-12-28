import sqlite3
from pathlib import Path


DATABASE_NAME = Path(__file__).resolve().parent / "restaurants.db"


def get_connection():
    """
    建立 SQLite 連線，並讓查詢結果可以使用欄位名稱存取。
    """
    connection = sqlite3.connect(
        DATABASE_NAME,
        timeout=10
    )
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    """
    建立 restaurants 資料表。
    如果資料表已存在，不會重複建立。
    """
    with get_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS restaurants (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                address TEXT NOT NULL,
                category TEXT NOT NULL,
                rating REAL NOT NULL,
                review TEXT,
                meal_date TEXT NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL
            )
            """
        )


def insert_restaurant(
    name,
    address,
    category,
    rating,
    review,
    meal_date,
    latitude,
    longitude
):
    """
    新增一筆餐廳資料。

    回傳：
        (True, 成功訊息)
        (False, 錯誤訊息)
    """

    # 基本資料驗證
    if not name or not name.strip():
        return False, "餐廳名稱不能空白。"

    if not address or not address.strip():
        return False, "地址不能空白。"

    if not category or not category.strip():
        return False, "餐廳類型不能空白。"

    if latitude is None or longitude is None:
        return False, "缺少有效的緯度或經度，無法儲存餐廳。"

    try:
        latitude = float(latitude)
        longitude = float(longitude)
        rating = float(rating)
    except (TypeError, ValueError):
        return False, "經緯度或評分格式不正確。"

    # 檢查座標範圍
    if not -90 <= latitude <= 90:
        return False, "緯度必須介於 -90 到 90 之間。"

    if not -180 <= longitude <= 180:
        return False, "經度必須介於 -180 到 180 之間。"

    # 檢查評分範圍
    if not 0 <= rating <= 5:
        return False, "評分必須介於 0 到 5 之間。"

    try:
        with get_connection() as connection:
            connection.execute(
                """
                INSERT INTO restaurants (
                    name,
                    address,
                    category,
                    rating,
                    review,
                    meal_date,
                    latitude,
                    longitude
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    name.strip(),
                    address.strip(),
                    category.strip(),
                    rating,
                    review.strip() if review else "",
                    str(meal_date),
                    latitude,
                    longitude
                )
            )

        return True, "餐廳儲存成功！"

    except sqlite3.Error as error:
        return False, f"資料儲存失敗：{error}"


def search_restaurants(name_keyword="", min_rating=0.0):
    """
    根據餐廳名稱與最低評分搜尋餐廳。

    name_keyword:
        餐廳名稱關鍵字，可以是空字串。

    min_rating:
        最低評分。
    """

    try:
        min_rating = float(min_rating)
    except (TypeError, ValueError):
        return []

    try:
        with get_connection() as connection:
            restaurants = connection.execute(
                """
                SELECT
                    id,
                    name,
                    address,
                    category,
                    rating,
                    review,
                    meal_date,
                    latitude,
                    longitude
                FROM restaurants
                WHERE name LIKE ?
                  AND rating >= ?
                ORDER BY meal_date DESC, id DESC
                """,
                (
                    f"%{name_keyword.strip()}%",
                    min_rating
                )
            ).fetchall()

        return restaurants

    except sqlite3.Error:
        return []
