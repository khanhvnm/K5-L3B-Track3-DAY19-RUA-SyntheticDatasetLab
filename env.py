"""Environment cho task Text-to-SQL (xem INTERFACE.md).

K1: tạo 2 DB SQLite cùng schema, khác dữ liệu (main, alt), sinh tất định từ seed.
K2: reset(seed) / build_prompt(task). Bản khung: 3 câu hỏi hardcode, K3 sẽ thay bằng template.

Chạy `python env.py` để tạo DB và kiểm tra nhanh các task.
"""

from __future__ import annotations

import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB_DIR = ROOT / "data" / "db"
DB_MAIN = DB_DIR / "main.sqlite"
DB_ALT = DB_DIR / "alt.sqlite"

# Seed dữ liệu cố định cho từng DB. Đổi seed = đổi dữ liệu = phải tạo lại DB.
DATA_SEED_MAIN = 1
DATA_SEED_ALT = 2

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
    """Tạo DB main/alt nếu chưa có. DB không commit vào git, ai chạy cũng ra cùng dữ liệu."""
    for path, seed in ((DB_MAIN, DATA_SEED_MAIN), (DB_ALT, DATA_SEED_ALT)):
        if force or not path.exists():
            build_db(path, seed)


# ---------------------------------------------------------------------------
# K2: reset / build_prompt (bản khung, K3 thay TASKS bằng template theo level)
# ---------------------------------------------------------------------------

TASKS = [
    {
        "level": 1,
        "question": "Liệt kê tên các khách hàng ở Hà Nội.",
        "ref_sql": "SELECT name FROM customers WHERE city = 'Hà Nội'",
    },
    {
        "level": 2,
        "question": "Những khách hàng nào đã từng mua sản phẩm thuộc loại 'Sách'? "
                    "Liệt kê tên, mỗi người một lần.",
        "ref_sql": (
            "SELECT DISTINCT c.name FROM customers c "
            "JOIN orders o ON o.customer_id = c.id "
            "JOIN order_items oi ON oi.order_id = o.id "
            "JOIN products p ON p.id = oi.product_id "
            "WHERE p.category = 'Sách'"
        ),
    },
    {
        "level": 3,
        "question": "Với mỗi thành phố, có bao nhiêu đơn hàng đã hoàn thành (status 'completed')? "
                    "Trả về tên thành phố và số đơn.",
        "ref_sql": (
            "SELECT c.city, COUNT(*) FROM orders o "
            "JOIN customers c ON c.id = o.customer_id "
            "WHERE o.status = 'completed' GROUP BY c.city"
        ),
    },
]


def reset(seed: int) -> dict:
    """Cùng seed thì luôn ra cùng task."""
    ensure_dbs()
    rng = random.Random(seed)
    base = TASKS[rng.randrange(len(TASKS))]
    return {
        "task_id": f"s{seed:04d}",
        "seed": seed,
        "level": base["level"],
        "question": base["question"],
        "schema": SCHEMA,
        "ref_sql": base["ref_sql"],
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
# Kiểm tra nhanh: python env.py
# ---------------------------------------------------------------------------

def _run(db: Path, sql: str) -> list[tuple]:
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        return con.execute(sql).fetchall()
    finally:
        con.close()


if __name__ == "__main__":
    ensure_dbs(force=True)
    for db in (DB_MAIN, DB_ALT):
        counts = {t: _run(db, f"SELECT COUNT(*) FROM {t}")[0][0]
                  for t in ("customers", "products", "orders", "order_items")}
        print(f"{db.name}: {counts}")

    print()
    for i, base in enumerate(TASKS):
        main_rows = _run(DB_MAIN, base["ref_sql"])
        alt_rows = _run(DB_ALT, base["ref_sql"])
        differs = sorted(main_rows) != sorted(alt_rows)
        print(f"task {i} (level {base['level']}): main={len(main_rows)} dòng, "
              f"alt={len(alt_rows)} dòng, main≠alt: {differs}")

    t1, t2 = reset(7), reset(7)
    assert t1 == t2, "reset không tất định"
    print("\nreset(7) == reset(7): OK")
    print("\n--- build_prompt(reset(7)) ---")
    print(build_prompt(t1))
