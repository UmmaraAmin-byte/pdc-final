"""Selenium tests that use the shop through a real browser."""
from uuid import uuid4

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait


def fill(page, **fields):
    for field_id, value in fields.items():
        box = page.find_element(By.ID, field_id.replace("_", "-"))
        box.clear()
        box.send_keys(str(value))


def submit(page, button_id, notice_id):
    """Click a button and return the text of the message that appears."""
    old_page = page.find_element(By.TAG_NAME, "html")
    page.find_element(By.ID, button_id).click()
    WebDriverWait(page, 15).until(EC.staleness_of(old_page))
    return WebDriverWait(page, 15).until(EC.visibility_of_element_located((By.ID, notice_id))).text


def table(page, table_id):
    return page.find_element(By.ID, table_id).text


def register_user(page):
    name = f"User-{uuid4().hex[:6]}"
    fill(page, user_name=name, user_email=f"{name}@test.com")
    assert submit(page, "add-user", "message") == "User registered"
    return name


def add_product(page, price=500, stock=5):
    name = f"Item-{uuid4().hex[:6]}"
    fill(page, product_name=name, product_price=price, product_stock=stock)
    assert submit(page, "add-product", "message") == "Product added"
    return name


def order(page, user, product, quantity, notice_id):
    Select(page.find_element(By.ID, "order-user")).select_by_visible_text(user)
    Select(page.find_element(By.ID, "order-product")).select_by_visible_text(product)
    fill(page, order_quantity=quantity)
    return submit(page, "add-order", notice_id)


def test_home_page_loads(page):
    assert page.title == "PDC Shop"
    headings = [h.text for h in page.find_elements(By.TAG_NAME, "h2")]
    assert headings == ["Users", "Products", "Orders"]


def test_register_user(page):
    name = register_user(page)
    assert name in table(page, "users-table")


def test_duplicate_email_shows_error(page):
    name = register_user(page)
    fill(page, user_name="Copy", user_email=f"{name}@test.com")
    assert submit(page, "add-user", "error") == "Email already registered"


def test_add_product(page):
    name = add_product(page)
    assert name in table(page, "products-table")


def test_complete_order_workflow(page):
    """Uses all four services: the order must also reduce the product stock."""
    user = register_user(page)
    product = add_product(page, price=500, stock=5)
    assert order(page, user, product, 2, "message") == "Order placed"
    assert f"{user} {product} 2 1000.0" in table(page, "orders-table")
    assert f"{product} 500.0 3" in table(page, "products-table")


def test_order_above_stock_is_rejected(page):
    user = register_user(page)
    product = add_product(page, stock=1)
    assert order(page, user, product, 5, "error") == "Not enough stock"
    assert user not in table(page, "orders-table")
