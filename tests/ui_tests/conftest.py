import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.firefox.options import Options as FirefoxOptions
from ui_tests.page_object import MainePage


def pytest_addoption(parser):
    parser.addoption(
        "--browser",
        action="store",
        default="chrome",
        choices=("chrome", "firefox"),
        help="Browser for UI tests: chrome or firefox",
    )


@pytest.fixture
def main_page(request):
    browser = request.config.getoption("--browser")
    driver = make_driver(browser)
    driver.get("http://localhost:1743")
    driver.execute_script("window.sessionStorage.clear();")
    driver.refresh()
    yield MainePage(driver)
    driver.quit()


def make_driver(browser, headless= True):
    if browser == "chrome":
        options = ChromeOptions()
        if headless:
            options.add_argument("--headless=new")
        options.add_argument("--disable-gpu")
        driver = webdriver.Chrome(options=options)
    else:
        options = FirefoxOptions()
        if headless:
            options.add_argument("-headless")
        driver = webdriver.Firefox(options=options)

    driver.set_window_size(1920, 1080)
    driver.set_page_load_timeout(30)
    return driver
