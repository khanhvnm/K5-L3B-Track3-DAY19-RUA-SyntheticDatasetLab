"""Environment cho task Text-to-SQL (xem INTERFACE.md).

K1: tạo 3 DB SQLite cùng schema, khác dữ liệu (main, alt, hidden), sinh tất định từ seed.
K2: reset(seed) / build_prompt(task).
K3: 16 template câu hỏi chia 4 level (1 bảng, JOIN, GROUP BY/HAVING, subquery).

Chạy `python env.py [n]` để tạo DB và kiểm tra nhanh n task đầu.
"""

from __future__ import annotations

import random
import sqlite3
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB_DIR = ROOT / "data" / "db"
DB_MAIN = DB_DIR / "main.sqlite"
DB_ALT = DB_DIR / "alt.sqlite"
DB_HIDDEN = DB_DIR / "hidden.sqlite"  # chỉ verifier dùng (v2), không dùng để chọn task

# Seed dữ liệu cố định cho từng DB. Đổi seed = đổi dữ liệu = phải tạo lại DB.
DATA_SEED_MAIN = 1
DATA_SEED_ALT = 2
DATA_SEED_HIDDEN = 3

# ---------------------------------------------------------------------------
# K1: schema + sinh dữ liệu
# ---------------------------------------------------------------------------

SCHEMA = """\
CREATE TABLE customers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    city TEXT NOT NULL,
    signup_date TEXT NOT NULL          -- YYYY-MM-DD
);
CREATE TABLE products (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    price INTEGER NOT NULL             -- VND
);
CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    order_date TEXT NOT NULL,          -- YYYY-MM-DD
    status TEXT NOT NULL               -- 'completed' | 'cancelled' | 'pending'
);
CREATE TABLE order_items (
    order_id INTEGER NOT NULL REFERENCES orders(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL,
    PRIMARY KEY (order_id, product_id)
);"""

CITIES = ["Hà Nội", "TP Hồ Chí Minh", "Đà Nẵng", "Hải Phòng", "Cần Thơ"]
HO = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Vũ", "Đặng", "Bùi"]
DEM = ["Văn", "Thị", "Minh", "Thu", "Đức", "Ngọc", "Quang", "Hải"]
TEN = ["An", "Bình", "Chi", "Dũng", "Giang", "Hà", "Khánh", "Linh",
       "Nam", "Phương", "Quân", "Thảo", "Trang", "Tuấn", "Việt", "Yến"]
PRODUCTS = {
    "Sách": ["Lập trình Python", "Đắc nhân tâm", "Nhà giả kim", "Cơ sở dữ liệu", "Toán rời rạc"],
    "Điện tử": ["Tai nghe", "Chuột không dây", "Bàn phím cơ", "Sạc dự phòng", "Loa bluetooth"],
    "Thời trang": ["Áo thun", "Quần jean", "Giày thể thao", "Mũ lưỡi trai"],
    "Gia dụng": ["Nồi cơm điện", "Ấm siêu tốc", "Quạt bàn", "Đèn học"],
}
PRICE_RANGE = {"Sách": (50, 300), "Điện tử": (150, 2000), "Thời trang": (100, 800), "Gia dụng": (200, 1500)}
STATUSES = ["completed"] * 7 + ["cancelled"] * 2 + ["pending"]

N_CUSTOMERS = 40
N_ORDERS = 150


def _generate_rows(data_seed: int) -> dict[str, list[tuple]]:
    rng = random.Random(data_seed)

    customers = []
    used_names: set[str] = set()
    for cid in range(1, N_CUSTOMERS + 1):
        while True:  # tên khách không trùng, để câu hỏi "liệt kê tên" không mơ hồ
            name = f"{rng.choice(HO)} {rng.choice(DEM)} {rng.choice(TEN)}"
            if name not in used_names:
                used_names.add(name)
                break
        signup = date(2023, 1, 1) + timedelta(days=rng.randrange(365))
        customers.append((cid, name, rng.choice(CITIES), signup.isoformat()))

    products = []
    pid = 1
    for category, names in PRODUCTS.items():
        lo, hi = PRICE_RANGE[category]
        for pname in names:
            products.append((pid, pname, category, rng.randint(lo, hi) * 1000))
            pid += 1

    orders, items = [], []
    for oid in range(1, N_ORDERS + 1):
        odate = date(2024, 1, 1) + timedelta(days=rng.randrange(366))
        orders.append((oid, rng.randint(1, N_CUSTOMERS), odate.isoformat(), rng.choice(STATUSES)))
        for p in rng.sample(products, rng.randint(1, 3)):
            items.append((oid, p[0], rng.randint(1, 4)))

    return {"customers": customers, "products": products, "orders": orders, "order_items": items}


def build_db(path: Path, data_seed: int) -> None:
    """Tạo (ghi đè) một DB từ seed dữ liệu."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    rows = _generate_rows(data_seed)
    con = sqlite3.connect(path)
    try:
        con.executescript(SCHEMA)
        for table, data in rows.items():
            marks = ",".join("?" * len(data[0]))
            con.executemany(f"INSERT INTO {table} VALUES ({marks})", data)
        con.commit()
    finally:
        con.close()


def ensure_dbs(force: bool = False) -> None:
    """Tạo DB main/alt/hidden nếu chưa có. DB không commit vào git, ai chạy cũng ra cùng dữ liệu."""
    for path, seed in ((DB_MAIN, DATA_SEED_MAIN), (DB_ALT, DATA_SEED_ALT), (DB_HIDDEN, DATA_SEED_HIDDEN)):
        if force or not path.exists():
            build_db(path, seed)


# ---------------------------------------------------------------------------
# K3: template câu hỏi theo level
#   1: một bảng · 2: JOIN · 3: GROUP BY/HAVING · 4: subquery
# Mỗi template nhận rng, trả (question, ref_sql). Câu hỏi luôn nói rõ cột cần trả
# và thứ tự cột, vì verifier so kết quả theo thứ tự cột.
# ---------------------------------------------------------------------------

STATUS_VI = {"completed": "đã hoàn thành", "cancelled": "đã huỷ", "pending": "đang chờ"}
JOIN_ALL = (
    "FROM customers c "
    "JOIN orders o ON o.customer_id = c.id "
    "JOIN order_items oi ON oi.order_id = o.id "
    "JOIN products p ON p.id = oi.product_id "
)


def _month(rng: random.Random) -> int:
    return rng.randint(1, 12)


def _status(rng: random.Random) -> str:
    return rng.choice(list(STATUS_VI))


# --- level 1: một bảng -------------------------------------------------------

def l1_customers_in_city(rng):
    city = rng.choice(CITIES)
    return (f"Liệt kê tên các khách hàng ở {city}. Trả về 1 cột: tên khách hàng.",
            f"SELECT name FROM customers WHERE city = '{city}'")


def l1_products_price(rng):
    cat = rng.choice(list(PRODUCTS))
    lo, hi = PRICE_RANGE[cat]
    price = rng.randint(lo, hi) // 50 * 50 * 1000
    return (f"Liệt kê tên các sản phẩm loại '{cat}' có giá lớn hơn {price} đồng. "
            "Trả về 1 cột: tên sản phẩm.",
            f"SELECT name FROM products WHERE category = '{cat}' AND price > {price}")


def l1_count_orders_month(rng):
    s, m = _status(rng), _month(rng)
    return (f"Có bao nhiêu đơn hàng ở trạng thái '{s}' ({STATUS_VI[s]}) được đặt trong tháng {m} năm 2024? "
            "Trả về 1 cột: số đơn.",
            f"SELECT COUNT(*) FROM orders WHERE status = '{s}' "
            f"AND strftime('%Y-%m', order_date) = '2024-{m:02d}'")


def l1_signup_month(rng):
    m = _month(rng)
    return (f"Liệt kê tên các khách hàng đăng ký trong tháng {m} năm 2023. Trả về 1 cột: tên khách hàng.",
            f"SELECT name FROM customers WHERE strftime('%Y-%m', signup_date) = '2023-{m:02d}'")


# --- level 2: JOIN -----------------------------------------------------------

def l2_customers_bought_category(rng):
    cat = rng.choice(list(PRODUCTS))
    return (f"Những khách hàng nào đã từng mua sản phẩm loại '{cat}' (tính mọi trạng thái đơn)? "
            "Trả về 1 cột: tên khách hàng, mỗi người một lần.",
            f"SELECT DISTINCT c.name {JOIN_ALL}WHERE p.category = '{cat}'")


def l2_count_orders_city(rng):
    city, s = rng.choice(CITIES), _status(rng)
    return (f"Khách hàng ở {city} có tổng cộng bao nhiêu đơn hàng ở trạng thái '{s}'? "
            "Trả về 1 cột: số đơn.",
            f"SELECT COUNT(*) FROM orders o JOIN customers c ON c.id = o.customer_id "
            f"WHERE c.city = '{city}' AND o.status = '{s}'")


def l2_products_city_month(rng):
    city, m = rng.choice(CITIES), _month(rng)
    return (f"Những sản phẩm nào được khách ở {city} đặt mua trong tháng {m} năm 2024 "
            "(tính mọi trạng thái đơn)? Trả về 1 cột: tên sản phẩm, mỗi sản phẩm một lần.",
            f"SELECT DISTINCT p.name {JOIN_ALL}"
            f"WHERE c.city = '{city}' AND strftime('%Y-%m', o.order_date) = '2024-{m:02d}'")


def l2_quantity_category_month(rng):
    cat, m = rng.choice(list(PRODUCTS)), _month(rng)
    return (f"Tổng số lượng sản phẩm loại '{cat}' đã bán trong các đơn 'completed' của tháng {m} năm 2024 "
            "là bao nhiêu? Trả về 1 cột: tổng số lượng.",
            f"SELECT SUM(oi.quantity) FROM orders o "
            f"JOIN order_items oi ON oi.order_id = o.id JOIN products p ON p.id = oi.product_id "
            f"WHERE p.category = '{cat}' AND o.status = 'completed' "
            f"AND strftime('%Y-%m', o.order_date) = '2024-{m:02d}'")


# --- level 3: GROUP BY / HAVING ---------------------------------------------

def l3_orders_per_city(rng):
    s = _status(rng)
    return (f"Với mỗi thành phố, khách ở đó có bao nhiêu đơn hàng ở trạng thái '{s}'? "
            "Chỉ liệt kê thành phố có ít nhất một đơn như vậy. "
            "Trả về 2 cột theo thứ tự: tên thành phố, số đơn.",
            f"SELECT c.city, COUNT(*) FROM orders o JOIN customers c ON c.id = o.customer_id "
            f"WHERE o.status = '{s}' GROUP BY c.city")


def l3_quantity_per_category_quarter(rng):
    q = rng.randint(1, 4)
    m1, m2 = 3 * q - 2, 3 * q
    return (f"Với mỗi loại sản phẩm, tổng số lượng bán ra trong các đơn 'completed' của quý {q} năm 2024 "
            f"(tháng {m1} đến tháng {m2}) là bao nhiêu? Chỉ liệt kê loại có bán được. "
            "Trả về 2 cột theo thứ tự: loại sản phẩm, tổng số lượng.",
            f"SELECT p.category, SUM(oi.quantity) FROM orders o "
            f"JOIN order_items oi ON oi.order_id = o.id JOIN products p ON p.id = oi.product_id "
            f"WHERE o.status = 'completed' "
            f"AND o.order_date BETWEEN '2024-{m1:02d}-01' AND '2024-{m2:02d}-31' "
            f"GROUP BY p.category")


def l3_customers_min_orders(rng):
    n = rng.randint(3, 5)
    return (f"Liệt kê tên các khách hàng có ít nhất {n} đơn hàng ở trạng thái 'completed'. "
            "Trả về 1 cột: tên khách hàng.",
            f"SELECT c.name FROM customers c JOIN orders o ON o.customer_id = c.id "
            f"WHERE o.status = 'completed' GROUP BY c.id HAVING COUNT(*) >= {n}")


def l3_spending_city(rng):
    city = rng.choice(CITIES)
    return (f"Với mỗi khách hàng ở {city} có đơn 'completed', tổng số tiền đã chi là bao nhiêu? "
            "Số tiền của một dòng trong đơn = quantity × price; chỉ tính đơn 'completed'. "
            "Trả về 2 cột theo thứ tự: tên khách hàng, tổng tiền.",
            f"SELECT c.name, SUM(oi.quantity * p.price) {JOIN_ALL}"
            f"WHERE c.city = '{city}' AND o.status = 'completed' GROUP BY c.id")


# --- level 4: subquery -------------------------------------------------------

def _quarter(rng: random.Random) -> tuple[int, str, str]:
    q = rng.randint(1, 4)
    return q, f"2024-{3 * q - 2:02d}-01", f"2024-{3 * q:02d}-31"


def l4_products_never_city(rng):
    city = rng.choice(CITIES)
    q, d1, d2 = _quarter(rng)
    return (f"Những sản phẩm nào không được khách ở {city} đặt mua trong quý {q} năm 2024 "
            f"(tháng {3 * q - 2} đến tháng {3 * q}, tính mọi trạng thái đơn)? Trả về 1 cột: tên sản phẩm.",
            f"SELECT name FROM products WHERE id NOT IN ("
            f"SELECT oi.product_id FROM order_items oi JOIN orders o ON o.id = oi.order_id "
            f"JOIN customers c ON c.id = o.customer_id "
            f"WHERE c.city = '{city}' AND o.order_date BETWEEN '{d1}' AND '{d2}')")


def l4_customers_no_completed(rng):
    city = rng.choice(CITIES)
    q, d1, d2 = _quarter(rng)
    return (f"Liệt kê tên các khách hàng ở {city} không có đơn 'completed' nào trong quý {q} năm 2024 "
            f"(tháng {3 * q - 2} đến tháng {3 * q}; kể cả khách không đặt đơn nào). "
            "Trả về 1 cột: tên khách hàng.",
            f"SELECT name FROM customers WHERE city = '{city}' AND id NOT IN ("
            f"SELECT customer_id FROM orders WHERE status = 'completed' "
            f"AND order_date BETWEEN '{d1}' AND '{d2}')")


def l4_most_expensive(rng):
    cat = rng.choice(list(PRODUCTS))
    return (f"Sản phẩm nào có giá cao nhất trong loại '{cat}'? Nếu nhiều sản phẩm cùng giá cao nhất thì liệt kê hết. "
            "Trả về 2 cột theo thứ tự: tên sản phẩm, giá.",
            f"SELECT name, price FROM products WHERE category = '{cat}' "
            f"AND price = (SELECT MAX(price) FROM products WHERE category = '{cat}')")


def l4_above_avg_spending(rng):
    s = rng.choice(["completed", "pending"])
    return (f"Liệt kê tên các khách hàng có tổng chi tiêu trong các đơn '{s}' lớn hơn mức trung bình "
            f"của tất cả khách có ít nhất một đơn '{s}'. "
            "Chi tiêu của một dòng trong đơn = quantity × price. Trả về 1 cột: tên khách hàng.",
            f"WITH spend AS (SELECT c.id, c.name, SUM(oi.quantity * p.price) AS total {JOIN_ALL}"
            f"WHERE o.status = '{s}' GROUP BY c.id) "
            f"SELECT name FROM spend WHERE total > (SELECT AVG(total) FROM spend)")


TEMPLATES = {
    1: [l1_customers_in_city, l1_products_price, l1_count_orders_month, l1_signup_month],
    2: [l2_customers_bought_category, l2_count_orders_city, l2_products_city_month,
        l2_quantity_category_month],
    3: [l3_orders_per_city, l3_quantity_per_category_quarter, l3_customers_min_orders,
        l3_spending_city],
    4: [l4_products_never_city, l4_customers_no_completed, l4_most_expensive,
        l4_above_avg_spending],
}
MAX_RESAMPLE = 50


def _run(db: Path, sql: str) -> list[tuple]:
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        return con.execute(sql).fetchall()
    finally:
        con.close()


def _is_good_task(ref_sql: str) -> bool:
    """Task chỉ hợp lệ khi đáp án không rỗng (không toàn NULL) trên cả 2 DB, và khác nhau
    giữa main và alt. Nếu giống nhau thì DB alt không bắt được đáp án hardcode."""
    main, alt = _run(DB_MAIN, ref_sql), _run(DB_ALT, ref_sql)
    for rows in (main, alt):
        if not rows or all(v is None for row in rows for v in row):
            return False
    return Counter(main) != Counter(alt)


def reset(seed: int) -> dict:
    """Cùng seed thì luôn ra cùng task. Level = seed % 4 + 1 để các level chia đều."""
    ensure_dbs()
    level = seed % 4 + 1
    rng = random.Random(seed)
    for _ in range(MAX_RESAMPLE):
        question, ref_sql = rng.choice(TEMPLATES[level])(rng)
        if _is_good_task(ref_sql):
            break
    else:
        raise RuntimeError(f"seed {seed}: không sinh được task hợp lệ sau {MAX_RESAMPLE} lần")
    return {
        "task_id": f"s{seed:04d}",
        "seed": seed,
        "level": level,
        "question": question,
        "schema": SCHEMA,
        "ref_sql": ref_sql,
    }


def build_prompt(task: dict) -> str:
    return (
        "Bạn là trợ lý viết SQL cho SQLite.\n\n"
        f"Schema:\n{task['schema']}\n\n"
        f"Giá trị city có trong dữ liệu: {', '.join(CITIES)}.\n"
        f"Giá trị category có trong dữ liệu: {', '.join(PRODUCTS)}.\n\n"
        f"Câu hỏi: {task['question']}\n\n"
        "Chỉ trả về MỘT câu lệnh SELECT trong khối ```sql ... ```, không giải thích."
    )


# ---------------------------------------------------------------------------
# Kiểm tra nhanh: python env.py [số_task]
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys

    n = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    ensure_dbs(force=True)
    for db in (DB_MAIN, DB_ALT):
        counts = {t: _run(db, f"SELECT COUNT(*) FROM {t}")[0][0]
                  for t in ("customers", "products", "orders", "order_items")}
        print(f"{db.name}: {counts}")

    tasks = [reset(s) for s in range(n)]
    assert all(reset(s) == tasks[s] for s in range(0, n, 7)), "reset không tất định"
    print(f"\n{n} task, reset tất định: OK")
    print("số task theo level:", dict(sorted(Counter(t["level"] for t in tasks).items())))
    print("số câu hỏi khác nhau:", len({t["question"] for t in tasks}))

    print("\n--- build_prompt(reset(7)) ---")
    print(build_prompt(tasks[7]))
