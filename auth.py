import requests

SWIGGY_URL = "https://www.swiggy.com"
SEND_OTP_URL = SWIGGY_URL + "/dapi/auth/sms-otp"
VERIFY_OTP_URL = SWIGGY_URL + "/dapi/auth/otp-verify"


def _make_session():
    s = requests.Session()
    s.headers.update({
        "user-agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36"
        )
    })
    return s


def _fetch_csrf_and_sw(session):
    """GET Swiggy homepage; returns (csrf_token, sw_cookie)."""
    resp = session.get(SWIGGY_URL)
    resp.raise_for_status()
    csrf = resp.text.split("csrfToken")[1].split("=")[1].split(";")[0][2:-1]
    sw = resp.cookies.get("__SW", "")
    return csrf, sw


def request_otp(phone_number):
    """
    Opens a session, sends OTP to phone_number.
    Returns the session to be passed into verify_otp().
    """
    session = _make_session()
    csrf, sw = _fetch_csrf_and_sw(session)

    session.post(
        SEND_OTP_URL,
        json={"mobile": phone_number, "_csrf": csrf},
        headers={
            "content-type": "application/json",
            "Cookie": f"__SW={sw}",  # required — Swiggy rejects OTP sends without this
        },
    )
    print(f"OTP sent to {phone_number}")
    return session


def verify_otp(session, otp):
    """
    Verifies OTP using a fresh CSRF token (Swiggy rotates it after OTP send).
    Returns the same session, now carrying authenticated cookies.
    """
    csrf, _ = _fetch_csrf_and_sw(session)

    resp = session.post(
        VERIFY_OTP_URL,
        json={"otp": otp, "_csrf": csrf},
        headers={"content-type": "application/json"},
    )
    if resp.status_code != 200:
        raise RuntimeError(f"OTP verification failed ({resp.status_code}): {resp.text}")

    print("Login successful.")
    return session
