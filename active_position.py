import requests
import json
from alice_blue import AliceBlue

USER_ID = "912455"
API_KEY = "rX93TMOmB0odBssCrYmUOvtQ2rTTlR7ryivOgpTCUlD3RfmI3OWXRaQxKrLXOthgIY4gtENtNfoRfhmKqUQ1AVgu9K1WZZGly5BGopBSxEHMmCCJPRkqTzjtfJPFLJSx"
TOKEN_FILE = r"D:\Desktop\ismail_muthu\access_token_912455.txt"

# NEW BASE URL
BASE_URL = "https://ant.aliceblueonline.com/rest/AliceBlueAPIService/api/portfolio"


def read_access_token():
    with open(TOKEN_FILE, "r") as f:
        return f.read().strip()


def get_positions(access_token):
    url = f"{BASE_URL}/position"

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
        "user-id": USER_ID,
        "api-key": API_KEY,
    }

    payload = {"ret": "NET"}

    response = requests.post(url, headers=headers, json=payload)

    print("STATUS:", response.status_code)
    print("RAW:", response.text)

    return response.json() if response.status_code == 200 else None


if __name__ == "__main__":
    token = read_access_token()
    # print("Access Token:", token)
    alice = AliceBlue(username=USER_ID, session_id=token)
    positions = alice.get_netwise_positions()
    print(positions)


